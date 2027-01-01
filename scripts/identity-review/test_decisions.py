"""Synthetic fixtures only. No account data or existing signing keys."""

from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import decisions
import review
import test_review


class DecisionTest(unittest.TestCase):
    def setUp(self):
        fixture = test_review.ReviewTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.raw = b"\n".join(review.canonical(row) for row in fixture.rows)
        self.batch = fixture.build()
        self.checked = deepcopy(self.batch)
        self.note = {"ticket": "REV-1", "outcome": "history_checked"}
        self.member = next(c for c in self.checked["cases"] if c["queue"] == "history_to_check")
        self.member["review"] = self.note

    def test_only_eligible_history(self):
        self.assertEqual(len(decisions.evidence(self.batch, self.checked)), 1)
        with self.assertRaises(review.ReviewError):
            decisions.evidence(self.batch, self.batch)
        for group in ("ambiguous", "privileged"):
            modified = deepcopy(self.batch)
            next(c for c in modified["cases"] if c["queue"] == group)["review"] = self.note
            with self.assertRaises(review.ReviewError):
                decisions.evidence(self.batch, modified)

    def test_conflict_or_ticket_reuse_is_blocked(self):
        self.member["conflict"] = True
        with self.assertRaises(review.ReviewError):
            decisions.evidence(self.batch, self.checked)
        self.member["conflict"] = False
        peer = next(c for c in self.checked["cases"] if c["queue"] == "ambiguous")
        peer["review"] = {"outcome": "request_proof", "ticket": "REV-1"}
        with self.assertRaises(review.ReviewError):
            decisions.evidence(self.batch, self.checked)

    @unittest.skipUnless(all(shutil.which(exe) for exe in ("ssh-keygen", "age", "age-keygen"))
                         and Path("/dev/fd").is_dir(), "Optional OpenSSH and age integration")
    def test_encrypted_receipt_replay_and_refusals(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        self.enterContext(patch.dict(os.environ, {"HOME": str(root), "PATH": os.environ["PATH"]}, clear=True))

        def local(cmd, data=b""):
            return subprocess.run(cmd, input=data, capture_output=True, check=True).stdout

        identity, recipients = root / "synthetic.key", root / "synthetic.pub"
        local(["age-keygen", "-o", identity])
        recipients.write_bytes(local(["age-keygen", "-y", identity]))

        def seal(name, data):
            path = root / (name + ".age")
            path.write_bytes(review.age(["-R", recipients], data))
            return path

        encrypted = seal("batch", review.canonical(self.checked))
        for role in decisions.ROLES:
            key = root / role
            local(["ssh-keygen", "-q", "-t", "ed25519", "-f", key, "-C", "fixture", "-N", ""])
            signature = local(["ssh-keygen", "-Y", "sign", "-f", key, "-n", decisions.FORMAT + "." + role],
                              encrypted.read_bytes())
            seal(role, signature)
        args = Namespace(report=seal("source", self.raw), review=encrypted, identity=identity,
                         identity_key=root / "identity.pub", business_key=root / "business.pub",
                         identity_proof=root / "identity.age", business_proof=root / "business.age",
                         create=root / "receipt.age", recipients=recipients, check=None)
        with redirect_stdout(StringIO()) as output:
            decisions.run(args)
            with self.assertRaises(review.ReviewError):
                decisions.run(args)
            for change in ({"business_key": args.identity_key}, {"business_proof": args.identity_proof},
                           {"review": seal("re-encrypted", review.canonical(self.checked))}):
                with self.assertRaises(review.ReviewError):
                    decisions.run(Namespace(**(vars(args) | change | {"create": None, "recipients": None})))
            args.check, args.create, args.recipients = args.create, None, None
            args.identity_proof = args.business_proof = None
            decisions.run(args)
            receipt = json.loads(review.read_private(args.check, identity))
            receipt["history_only"] = []
            args.check = seal("tampered", review.canonical(receipt))
            with self.assertRaises(review.ReviewError):
                decisions.run(args)
        self.assertNotIn("REV-", output.getvalue())


if __name__ == "__main__":
    unittest.main()
