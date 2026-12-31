"""Synthetic identity-review tests. No credentials, real records or network."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from uuid import UUID

import review


def key(n):
    return str(UUID(int=n))


def account(source, number, role, active=True):
    return {
        "source": source, "legacy_key": str(number) if source == "actif" else key(number),
        "role": role, "active": active, "historical_references": [], "same_email_review_only": [],
        "decision": "manual_review_no_changes",
    }


def peer(row):
    return {k: row[k] for k in ("source", "legacy_key")}


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.member = account("carte", 3, "MEMBER")
        self.member["historical_references"] = [key(1)]
        self.cap = account("cap", 4, "ADMIN")
        self.actif = account("actif", 5, "user")
        self.cap["same_email_review_only"] = [peer(self.actif)]
        self.actif["same_email_review_only"] = [peer(self.cap)]
        self.binding = {
            "source": "carte-dev", "decision": "dev_only_no_production_use",
            "legacy_key": key(3), "role": "MEMBER", "state": "approved",
            "subject": key(1), "issuer": review.DEV_ISSUER, "request_id": key(6),
            "auth_uuid": key(1), "verified_active_binding": True,
        }
        self.rows = [account("auth", 1, "internal"), account("auth", 2, "internal"),
                     self.member, self.cap, self.actif, self.binding]
        counts = review.Counter(r["source"] for r in self.rows)
        self.enterContext(patch.dict(review.EXPECTED, counts, clear=True))

    def build(self):
        return review.build(b"\n".join(review.canonical(r) for r in self.rows))

    def test_primary_links_are_never_inferred(self):
        batch = self.build()
        self.assertEqual(batch["counts"]["queues"], {"privileged": 1, "ambiguous": 1, "history_to_check": 1})
        self.assertTrue(all(c["production_binding"] is None for c in batch["cases"]))
        self.assertEqual(review.check(batch, self.build()), {"pending": 3})

    def test_missing_extra_or_asymmetric_evidence(self):
        with self.assertRaises(review.ReviewError):
            review.build(b"")
        with self.assertRaises(review.ReviewError):
            json.loads('{"key":1,"key":2}', object_pairs_hook=review.object_only)
        self.cap["same_email_review_only"] = []
        with self.assertRaises(review.ReviewError):
            self.build()
        self.actif["same_email_review_only"] = []
        self.cap["unexpected"] = True
        with self.assertRaises(review.ReviewError):
            self.build()

    def test_conflict_is_preserved_and_blocked(self):
        self.member["historical_references"] = [key(2)]
        batch = self.build()
        self.assertEqual(batch["counts"]["conflicting_records"], 1)
        case = next(c for c in batch["cases"] if c["queue"] == "conflict")
        self.assertIsNone(case["historical_auth_candidate_only"])

    def test_protected_or_disabled_subject(self):
        self.rows[0]["active"] = False
        with self.assertRaises(review.ReviewError):
            self.build()
        self.rows[0]["active"] = True
        self.rows[0]["role"] = "auth-superuser"
        with self.assertRaises(review.ReviewError):
            self.build()

    def test_untrusted_or_repeated_subject(self):
        self.binding["issuer"] = "https://example.invalid/"
        with self.assertRaises(review.ReviewError):
            self.build()
        self.binding["issuer"] = review.DEV_ISSUER
        self.rows.append({**self.binding, "request_id": key(7)})
        review.EXPECTED["carte-dev"] += 1
        with self.assertRaises(review.ReviewError):
            self.build()

    def test_annotations_have_no_authority(self):
        batch = self.build()
        for case in batch["cases"]:
            item = {"case_number": case["case_number"], "outcome": "history_checked", "ticket": "REV-1"}
            if case["queue"] == "history_to_check":
                other = deepcopy(batch)
                decisions = review.annotate(batch, other, [item])
                self.assertEqual(decisions["history_checked"], 1)
                self.assertTrue(all(c["production_binding"] is None for c in other["cases"]))
                with self.assertRaises(review.ReviewError):
                    review.annotate(batch, other, [item])
            else:
                with self.assertRaises(review.ReviewError):
                    review.annotate(batch, deepcopy(batch), [item])
            for bad in ({"outcome": "apply"}, {"ticket": None}, {"case_number": 0}):
                with self.assertRaises(review.ReviewError):
                    review.annotate(batch, deepcopy(batch), [{**item, **bad}])

    def test_detects_altered_evidence(self):
        batch = self.build()
        edited = deepcopy(batch)
        edited["cases"][0]["original"]["active"] = False
        with self.assertRaises(review.ReviewError):
            review.check(batch, edited)
        edited = deepcopy(batch)
        edited["cases"][0]["production_binding"] = "unknown"
        with self.assertRaises(review.ReviewError):
            review.check(batch, edited)


if __name__ == "__main__":
    unittest.main()
