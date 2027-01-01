"""Reconcile native passkey discovery, administrator MFA and the French login page.

Runs in the existing Authentik PostSync Job. No user, membership, device,
credential or session is written by this module.
"""
from django.db import transaction

from authentik.brands.models import Brand
from authentik.flows.models import Flow, FlowStageBinding
from authentik.policies.expression.models import ExpressionPolicy
from authentik.policies.models import PolicyBinding
from authentik.stages.authenticator_totp.models import AuthenticatorTOTPStage
from authentik.stages.authenticator_validate.models import AuthenticatorValidateStage
from authentik.stages.authenticator_webauthn.models import AuthenticatorWebAuthnStage
from authentik.stages.identification.models import IdentificationStage
from authentik.stages.user_login.models import UserLoginStage
from authentik.tenants.models import Tenant


LOGIN = "default-authentication-flow"
TITLE = "Connexion à la Fédé"
HELP = {
    "name": "Besoin d’aide ? Contacter la Commission Web",
    "href": "https://fede.fpms.ac.be/cercles&commissions/commission-web/",
}
BASE_STAGES = [
    (10, "default-authentication-identification"),
    (20, "default-authentication-password"),
    (30, "default-authentication-mfa-validation"),
    (100, "default-authentication-login"),
]
ADMIN_STAGE = "fpms-administrator-second-factor"

# Only the native validation stage puts verified additional devices into
# auth_method_args. A passwordless login's own key never counts twice.
REQUIRE_MFA = """
user = request.context.get("pending_user")
if user is None or not user.is_authenticated:
    return True
if not (user.is_superuser or user.all_groups().filter(name="admin").exists()):
    return False
if request.context.get("auth_method") == "auth_webauthn_pwl":
    return True
return not bool(request.context.get("auth_method_args", {}).get("mfa_devices"))
""".strip()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def configured(model, identity, **fields):
    instance, _ = model.objects.get_or_create(**identity, defaults=fields)
    for key, value in fields.items():
        require(getattr(instance, key) == value, f"Unexpected {model.__name__}.{key} configuration")
    return instance


def steps(flow):
    return list(FlowStageBinding.objects.filter(target=flow).order_by("order")
                .values_list("order", "stage__name"))


def admin_guard(flow):
    totp = AuthenticatorTOTPStage.objects.get(name="default-authenticator-totp-setup", digits=6)
    stage = configured(AuthenticatorValidateStage, {"name": ADMIN_STAGE},
                       device_classes=["totp"], not_configured_action="configure",
                       last_auth_threshold="seconds=0")
    if not stage.configuration_stages.exists():
        stage.configuration_stages.add(totp)
    require(list(stage.configuration_stages.values_list("pk", flat=True)) == [totp.pk],
            "Unexpected MFA enrollment stage")
    policy = configured(ExpressionPolicy, {"name": "fpms-require-administrator-mfa"},
                        expression=REQUIRE_MFA)
    binding = configured(FlowStageBinding, {"target": flow, "order": 40}, stage=stage,
                         evaluate_on_plan=False, re_evaluate_policies=True)
    rule = configured(PolicyBinding, {"target": binding, "order": 0}, policy=policy,
                      enabled=True, negate=False, failure_result=True, expiring=False)
    require(PolicyBinding.objects.filter(target=binding).count() == 1
            and not rule.group_id and not rule.user_id, "Unexpected MFA policy binding")


def unguarded_binding(flow, order, stage):
    """Unconditional native step. Reject any policy which could skip it."""
    binding = configured(FlowStageBinding, {"target": flow, "order": order}, stage=stage)
    require(not PolicyBinding.objects.filter(target=binding).exists(),
            "Review unexpected stage policies")


def passkeys(identify, login):
    setup = configured(Flow, {"slug": "fpms-passkey-setup"},
                       name="FPMs - Clé d’accès", title="Ajouter une clé d’accès",
                       designation="stage_configuration", authentication="require_authenticated")
    create = configured(AuthenticatorWebAuthnStage, {"name": "fpms-passkey-registration"},
                        configure_flow=setup, friendly_name="Clé d’accès",
                        resident_key_requirement="required", user_verification="required")
    unguarded_binding(setup, 0, create)
    require(steps(setup) == [(0, create.name)], "Unexpected passkey enrollment flow")
    verify = configured(AuthenticatorValidateStage, {"name": "fpms-passkey-autofill"},
                        device_classes=["webauthn"], not_configured_action="deny",
                        webauthn_user_verification="required", last_auth_threshold="seconds=0")
    # Native button for devices without conditional autofill. Keep this flow
    # behind the same administrator policy and session stage as the main entry.
    direct = configured(Flow, {"slug": "fpms-passkey-login"},
                        name="FPMs - Connexion par clé", title="Se connecter avec une clé d’accès",
                        designation="authentication", authentication="require_unauthenticated")
    unguarded_binding(direct, 10, verify)
    admin_guard(direct)
    unguarded_binding(direct, 100, login)
    require(steps(direct) == [(10, verify.name), (40, ADMIN_STAGE), (100, login.name)],
            "Unexpected passkey login flow")
    require(identify.webauthn_stage_id in (None, verify.pk)
            and identify.passwordless_flow_id in (None, direct.pk), "Unmanaged passkey option")
    if identify.webauthn_stage_id is None or identify.passwordless_flow_id is None:
        identify.webauthn_stage = verify
        identify.passwordless_flow = direct
        identify.save(update_fields=["webauthn_stage", "passwordless_flow"])


@transaction.atomic
def reconcile():
    flow = Flow.objects.select_for_update().get(slug=LOGIN, designation="authentication")
    tenant = Tenant.objects.select_for_update().get(schema_name="public")
    require(Brand.objects.filter(default=True, domain="authentik-default", flow_authentication=flow).count() == 1,
            "Check the selected login flow")
    require(flow.title in ("Welcome to authentik!", TITLE), "Unmanaged login title")
    require(tenant.footer_links in ([], [HELP]), "Unmanaged footer")
    desired = sorted(BASE_STAGES + [(40, ADMIN_STAGE)])
    require(steps(flow) in (BASE_STAGES, desired), "Review existing login stage order")
    identify = IdentificationStage.objects.select_for_update().get(name=BASE_STAGES[0][1])
    require(set(identify.user_fields) == {"email", "username"}
            and not identify.captcha_stage_id and not identify.password_stage_id
            and not identify.sources.exists(),
            "Review existing identification methods")
    require(not PolicyBinding.objects.filter(target=flow).exists(),
            "Review new flow policies before offering the passkey button")
    login = UserLoginStage.objects.get(name=BASE_STAGES[-1][1])
    admin_guard(flow)
    require(steps(flow) == desired, "Administrator MFA is missing")
    passkeys(identify, login)
    if flow.title != TITLE:
        flow.title = TITLE
        flow.save(update_fields=["title"])
    if not tenant.footer_links:
        tenant.footer_links = [HELP]
        tenant.save(update_fields=["footer_links"])
    print("FPMs login verified: passkey autofill, administrator MFA and presentation")


reconcile()
