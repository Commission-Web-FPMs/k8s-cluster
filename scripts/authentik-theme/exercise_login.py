"""Synthetic identities in the disposable Compose test only. No external requests."""
import json
import os
import secrets
from pathlib import Path

from django.conf import settings
from django.test import Client

from authentik.core.models import Group, User
from authentik.flows.models import Flow
from authentik.stages.authenticator.oath import TOTP
from authentik.stages.authenticator_totp.models import TOTPDevice


if (os.environ.get("FPMS_DISPOSABLE_LOGIN_LAB") != "isolated"
        or settings.DATABASES["default"]["HOST"] != "database"
        or not Path("/tests/login.py").is_file()):
    raise RuntimeError("Only the ephemeral Compose database is supported")

HOST = "authentik.test"
API = "/api/v3/flows/executor/default-authentication-flow/"
TITLE = "Connexion à la Fédé"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def send(client, **data):
    if not data:
        reply = client.get(API, secure=True)
    else:
        reply = client.post(API, data=json.dumps(data), content_type="application/json", secure=True)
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
    check(set(first["user_fields"]) == {"username", "email"}, "Changed identifiers")
    pwd = send(client, component=first["component"], uid_field=person.username)
    step(pwd, "ak-stage-password")
    return client, send(client, component=pwd["component"], password=password)


def fixture():
    password = secrets.token_urlsafe(34)
    person = User.objects.create_user(username="fixture-" + secrets.token_hex(8), password=password)
    return person, password


check(Flow.objects.get(slug="default-authentication-flow").title == TITLE, "Title changed after initial bootstrap")
scope = {}
exec(compile(Path("/tests/login.py").read_text(), "login.py", "exec"), scope)
print("Reconciliation across processes OK")
member, password = fixture()
browser, _ = start(member, password)
check(logged_in(browser), "Ordinary user cannot log in")
print("Optional member MFA and passkey offer OK")
admin, password = fixture()
group = Group.objects.create(name="lab-elevated", is_superuser=True)
admin.groups.add(group)
browser, enroll = start(admin, password)
step(enroll, "ak-stage-authenticator-totp")
check(not logged_in(browser), "Password alone allowed elevated access")
device = browser.session["totp_device"]
code = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
send(browser, component=enroll["component"], code=str(code.token()).zfill(device.digits))
check(logged_in(browser), "Failed to confirm the new TOTP device")
check(TOTPDevice.objects.filter(user=admin, confirmed=True).count() == 1, "Missing enrolled device")
browser, prompt = start(admin, password)
step(prompt, "ak-stage-authenticator-validate")
check(not logged_in(browser), "Missing challenge for a returning administrator")
print("Mandatory enrollment, verified first sign-in and returning administrator challenge OK")
role_holder, password = fixture()
role_holder.groups.add(Group.objects.create(name="admin"))
browser, enroll = start(role_holder, password)
step(enroll, "ak-stage-authenticator-totp")
check(not logged_in(browser), "Missing local administrator group enforcement")
print("Administrator group challenge OK")
