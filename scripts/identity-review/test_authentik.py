import io
import json
import unittest

from authentik import FIELDS, read_tables, report


def fixture():
    rows = {
        "authentik_core_user": [
            ("1", "private-operator", "t", "internal"),
            ("2", "svc-carte-fede-main", "t", "service_account"),
            ("3", "carte-fede-dev-identity-service", "t", "service_account"),
            ("4", "private-inactive", "f", "internal"),
        ],
        "authentik_core_group": [("admin", "t"), ("ordinary", "f")],
        "authentik_core_user_groups": [("1", "admin"), ("4", "admin"), ("3", "ordinary")],
        "authentik_core_group_roles": [("ordinary", "dev")],
        "authentik_core_user_roles": [("2", "main")],
        "authentik_core_token": [("2", "api", "f"), ("3", "api", "t")],
        "auth_permission": [("20", "change_user"), ("30", "private-unknown-permission")],
        "guardian_rolemodelpermission": [("main", "20"), ("main", "30")],
        "guardian_roleobjectpermission": [("dev", "20")],
        "authentik_flows_flow": [("default-authentication-flow", "flow", "binding")],
        "authentik_flows_flowstagebinding": [("flow", "login"), ("flow", "mfa")],
        "authentik_stages_identification_identificationstage": [("login", "device", r"\N")],
        "authentik_stages_authenticator_validate_authenticatorvalida499c": [("mfa", "skip")],
        "authentik_stages_authenticator_webauthn_webauthndevice": [("1", "t"), ("4", "t")],
        "authentik_stages_authenticator_totp_totpdevice": [("1", "f")],
        "authentik_stages_email_emailstage": [("t", "f", "f")],
    }
    parts = []
    for name, fields in FIELDS.items():
        parts.append(f"COPY public.{name} ({', '.join(fields.split())}, ignored) FROM stdin;")
        for row in rows[name]:
            parts.append("\t".join((*row, "private-value")))
        parts.append(r"\.")
    return "\n".join(parts) + "\n"


class AuditTest(unittest.TestCase):
    def test_scopes_and_no_personal_output(self):
        data = read_tables(io.StringIO(fixture()))
        audit = report(data)
        self.assertNotIn("private-", json.dumps(audit))
        self.assertNotIn("private-operator", json.dumps(data))
        self.assertNotIn("private-value", json.dumps(data))
        main = audit["direct_and_group_roles"]["svc-carte-fede-main"]
        dev = audit["direct_and_group_roles"]["carte-fede-dev-identity-service"]
        self.assertEqual(main["model"], ["change_user", "other"])
        self.assertEqual(main["non_expiring"], 1)
        self.assertEqual(dev["model"], [])
        self.assertEqual(dev["object"], ["change_user"])
        self.assertEqual(dev["non_expiring"], 0)
        self.assertFalse(dev["superuser_group"])

    def test_confirmed_devices_for_active_accounts(self):
        data = read_tables(io.StringIO(fixture()))
        audit = report(data)
        self.assertEqual(audit["active_direct_admin_group_members"], 1)
        self.assertEqual(audit["admin_members_without_confirmed_totp_or_webauthn"], 0)
        self.assertEqual(audit["active_with_confirmed_device"], {"webauthn": 1, "totp": 0})
        self.assertTrue(audit["default_login"]["webauthn"])
        self.assertFalse(audit["default_login"]["passwordless_flow"])
        self.assertTrue(audit["default_login"]["skip_without_device"])
        self.assertEqual(audit["email_auto_activation"], 0)
        data["authentik_stages_authenticator_webauthn_webauthndevice"].clear()
        self.assertEqual(report(data)["admin_members_without_confirmed_totp_or_webauthn"], 1)

    def test_incomplete_or_duplicate_input_is_rejected(self):
        original = fixture()
        for invalid in ("", original[:-4], original + original,
                        original.replace("stage_ptr_id", "changed_field")):
            with self.assertRaises(ValueError):
                read_tables(io.StringIO(invalid))


if __name__ == "__main__":
    unittest.main()
