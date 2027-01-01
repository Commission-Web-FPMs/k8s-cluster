"""Synthetic identities in the disposable Compose test only. No external requests."""
import json
import os
import secrets
from base64 import b32decode
from io import StringIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core.management import call_command
from django.test import Client
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fido2 import webauthn as wa
from fido2.cose import ES256
from fido2.utils import sha256, websafe_decode

from authentik.core.models import Group, User
from authentik.flows.models import Flow
from authentik.stages.authenticator.oath import TOTP
from authentik.stages.authenticator_totp.models import TOTPDevice
from authentik.stages.authenticator_webauthn.models import WebAuthnDevice


if (os.environ.get("FPMS_DISPOSABLE_LOGIN_LAB") != "isolated"
        or settings.DATABASES["default"]["HOST"] != "database"
        or not Path("/tests/login.py").is_file()):
    raise RuntimeError("Only the ephemeral Compose database is supported")

HOST = "authentik.test"
API = "/api/v3/flows/executor/default-authentication-flow/"
SETUP = "/api/v3/flows/executor/fpms-passkey-setup/"
DIRECT = "/api/v3/flows/executor/fpms-passkey-login/"
TITLE = "Connexion à la Fédé"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def send(client, *, api=API, **data):
    if not data:
        reply = client.get(api, secure=True)
    else:
        reply = client.post(api, data=json.dumps(data), content_type="application/json", secure=True)
    # The executor advances by redirecting to its own path for the next stage.
    for _ in range(8):
        if reply.status_code != 302:
            break
        check(reply.get("Location") == api, "Unexpected redirect outside the current flow")
        reply = client.get(api, secure=True)
    check(reply.status_code == 200, f"Unexpected flow response HTTP {reply.status_code}")
    return reply.json()


def step(document, name):
    component = document.get("component")
    check(component == name, f"Expected {name}, got {component}")


def logged_in(client):
    response = client.get("/api/v3/core/users/me/", secure=True)
    return response.status_code == 200 and response.wsgi_request.user.is_authenticated


def start(person, password):
    client = Client(HTTP_HOST=HOST)
    first = send(client)
    step(first, "ak-stage-identification")
    check(first.get("passkey_challenge"), "No conditional passkey option")
    check(urlsplit(first.get("passwordless_url", "")).path == "/if/flow/fpms-passkey-login/",
          "No native passkey button")
    check(set(first["user_fields"]) == {"username", "email"}, "Changed identifiers")
    pwd = send(client, component=first["component"], uid_field=person.username)
    step(pwd, "ak-stage-password")
    return client, send(client, component=pwd["component"], password=password)


def fixture():
    password = secrets.token_urlsafe(34)
    person = User.objects.create_user(username="fixture-" + secrets.token_hex(8), password=password)
    return person, password


def register_key(person, session):
    """A fresh in-process FIDO2 client only for the fixed, non-routable test host."""
    enrollment = send(session, api=SETUP)
    step(enrollment, "ak-stage-authenticator-webauthn")
    options = enrollment["registration"]
    selection = options["authenticatorSelection"]
    check(selection["residentKey"] == "required" and selection["userVerification"] == "required",
          "Missing discoverability or user verification in passkey enrollment")
    check(options["rp"]["id"] == HOST, "Unexpected registration domain")
    key = ec.generate_private_key(ec.SECP256R1())
    identifier = secrets.token_bytes(32)
    flags = wa.AuthenticatorData.FLAG
    rp_hash = sha256(HOST.encode())
    credential = wa.AttestedCredentialData.create(
        bytes(16), identifier, ES256.from_cryptography_key(key.public_key()))
    attested = wa.AuthenticatorData.create(rp_hash, flags.UP | flags.UV | flags.AT, 0, credential)
    registration = wa.RegistrationResponse(
        raw_id=identifier, response=wa.AuthenticatorAttestationResponse(
            client_data=wa.CollectedClientData.create(
                wa.CollectedClientData.TYPE.CREATE, options["challenge"], "https://" + HOST),
            attestation_object=wa.AttestationObject.create("none", attested, {})))
    send(session, api=SETUP, component=enrollment["component"], response=dict(registration))
    check(WebAuthnDevice.objects.filter(user=person, rp_id=HOST, confirmed=True).count() == 1,
          "Native WebAuthn registration failed")

    def sign_in(api, counter, after_password=None):
        if after_password:
            client, first = after_password
            check(not logged_in(client), "Password granted access before WebAuthn")
        else:
            client = Client(HTTP_HOST=HOST)
            first = send(client, api=api)
        if api == DIRECT or after_password:
            step(first, "ak-stage-authenticator-validate")
            choices = first["device_challenges"]
            check(len(choices) == 1 and choices[0]["device_class"] == "webauthn",
                  "Passkey button must require WebAuthn")
            request = choices[0]["challenge"]
            field = "webauthn"
        else:
            step(first, "ak-stage-identification")
            request = first["passkey_challenge"]
            field = "passkey"
        check(request.get("rpId") == HOST, "Unexpected authentication domain")
        if after_password:
            check(len(request.get("allowCredentials", [])) == 1, "Missing existing second factor")
        else:
            check(request["userVerification"] == "required", "Missing user verification")
        data = wa.CollectedClientData.create(
            wa.CollectedClientData.TYPE.GET, request["challenge"], "https://" + HOST)
        auth = wa.AuthenticatorData.create(rp_hash, flags.UP | flags.UV, counter)
        use = wa.AuthenticationResponse(
            raw_id=identifier, response=wa.AuthenticatorAssertionResponse(
                client_data=data, authenticator_data=auth,
                signature=key.sign(auth + data.hash, ec.ECDSA(hashes.SHA256())),
                user_handle=websafe_decode(options["user"]["id"])))
        result = send(client, api=api, component=first["component"], **{field: dict(use)})
        check(WebAuthnDevice.objects.filter(user=person, sign_count=counter).exists(),
              "Authenticator did not validate the assertion")
        return client, result

    return sign_in


def confirm_enrollment(client, person, enroll, api=API):
    step(enroll, "ak-stage-authenticator-totp")
    check(not logged_in(client), "First factor alone allowed elevated access")
    enrollment = urlsplit(enroll["config_url"])
    check((enrollment.scheme, enrollment.netloc) == ("otpauth", "totp"), "Unexpected enrollment protocol")
    options = parse_qs(enrollment.query)
    code = TOTP(b32decode(options["secret"][0]), step=int(options["period"][0]),
                digits=int(options["digits"][0]))
    send(client, api=api, component=enroll["component"], code=str(code.token()).zfill(code.digits))
    check(logged_in(client), "Failed to confirm the new TOTP device")
    check(TOTPDevice.objects.filter(user=person, confirmed=True).count() == 1, "Missing enrolled device")


def exercise_recovery(person):
    # Keep the one-time URL inside this process. No real account or outgoing request.
    output = StringIO()
    call_command("create_recovery_key", "5", person.username, stdout=output)
    path = output.getvalue().strip().splitlines()[-1]
    check(path.startswith("/") and not urlsplit(path).netloc and "/use-token/" in path,
          "Unexpected recovery link")
    client = Client(HTTP_HOST=HOST)
    check(client.get(path, secure=True).status_code == 302 and logged_in(client),
          "Emergency recovery failed")
    check(client.get("/api/v3/core/users/me/", secure=True).wsgi_request.user.pk == person.pk,
          "Wrong user after recovery")
    check(TOTPDevice.objects.filter(user=person, confirmed=True).exists(),
          "Recovery removed a registered device")
    print("Isolated emergency recovery OK")


check(Flow.objects.get(slug="default-authentication-flow").title == TITLE, "Title changed after initial bootstrap")
scope = {}
exec(compile(Path("/tests/login.py").read_text(), "login.py", "exec"), scope)
print("Reconciliation across processes OK")
member, password = fixture()
anonymous = Client(HTTP_HOST=HOST)
check(send(anonymous, api=SETUP).get("component") != "ak-stage-authenticator-webauthn"
      and not logged_in(anonymous), "Anonymous registration allowed")
browser, _ = start(member, password)
check(logged_in(browser), "Ordinary user cannot log in")
use_key = register_key(member, browser)
for counter, api in enumerate((API, DIRECT), start=1):
    passwordless, _ = use_key(api, counter)
    check(logged_in(passwordless), "Member passkey sign-in failed")
    check(passwordless.get("/api/v3/core/users/me/", secure=True).wsgi_request.user.pk == member.pk,
          "Passkey opened the wrong session")
print("Optional member sign-in by password and by verified passkey OK")
member.is_active = False
member.save(update_fields=["is_active"])
for counter, api in enumerate((API, DIRECT), start=3):
    disabled, _ = use_key(api, counter)
    check(not logged_in(disabled), "Inactive account was admitted")
print("Inactive member denied on both passkey paths OK")
admin, password = fixture()
group = Group.objects.create(name="lab-elevated", is_superuser=True)
admin.groups.add(group)
browser, enroll = start(admin, password)
confirm_enrollment(browser, admin, enroll)
browser, prompt = start(admin, password)
step(prompt, "ak-stage-authenticator-validate")
check(not logged_in(browser), "Missing challenge for a returning administrator")
incomplete = send(browser, component=prompt["component"])
step(incomplete, "ak-stage-authenticator-validate")
check(not logged_in(browser), "Empty second factor granted access")
device = TOTPDevice.objects.get(user=admin, confirmed=True)
code = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
# Use the next accepted time step of the disposable fixture, never reuse a code.
if code.t() <= device.last_t:
    code.time += device.step
send(browser, component=prompt["component"], code=str(code.token()).zfill(device.digits))
check(logged_in(browser), "Returning administrator was not admitted after two factors")
print("Mandatory enrollment and verified first and returning administrator sign-in OK")
use_key = register_key(admin, browser)
for counter, api in enumerate((API, DIRECT), start=1):
    passwordless, extra = use_key(api, counter)
    step(extra, "ak-stage-authenticator-validate")
    check(not logged_in(passwordless), "Passkey alone granted administrator access")
    check({option["device_class"] for option in extra["device_challenges"]} == {"totp"},
          "Passkey login must request an independent TOTP device")
print("Administrator passkey requires a separate TOTP OK")
exercise_recovery(admin)
role_holder, password = fixture()
role_holder.groups.add(Group.objects.create(name="admin"))
browser, enroll = start(role_holder, password)
step(enroll, "ak-stage-authenticator-totp")
check(not logged_in(browser), "Missing local administrator group enforcement")
print("Administrator group challenge OK")
child = Group.objects.create(name="lab-nested")
child.parents.add(group)
for api in (API, DIRECT):
    promoted, password = fixture()
    session, _ = start(promoted, password)
    use_key = register_key(promoted, session)
    promoted.groups.add(child)
    check(User.objects.get(pk=promoted.pk).is_superuser, "Expected inherited administrator")
    with_key, _ = use_key(API, 1, after_password=start(promoted, password))
    check(logged_in(with_key), "Password and registered security key must remain usable")
    locked, prompt = use_key(api, 2)
    confirm_enrollment(locked, promoted, prompt, api)
    check(locked.get("/api/v3/core/users/me/", secure=True).wsgi_request.user.pk == promoted.pk,
          "Wrong administrator session")
print("Inherited administrator passkey and mandatory TOTP enrollment OK")
