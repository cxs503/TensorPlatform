"""Exercise actual public repository references, and reject manipulated receipts."""
import json
from pathlib import Path
import unittest
from github_exchange.protocol import WorkPackage
from github_exchange.reuse_preflight import prepare_work_package

FIXTURE = Path(__file__).with_name("reuse_public_reference.json")


class ReusePreflightTests(unittest.TestCase):
    def setUp(self):
        data = json.loads(FIXTURE.read_bytes())
        self.request, self.receipt, self.heads = (data[k] for k in ("request","receipt","heads"))

    def test_exchange_protocol_roundtrip(self):
        wp = prepare_work_package(self.request, self.receipt, self.heads)
        self.assertEqual(WorkPackage.from_xml_block(wp.to_xml_block()).to_dict(), wp.to_dict())
        self.assertEqual(wp.status, "exchange:needs-strong-model")
        self.assertIsNone(wp.claimed_by)
        self.assertIsNone(wp.lease_expires_at)
        self.assertEqual(wp.acceptance_criteria, self.request["acceptance_criteria"])
        self.assertEqual(prepare_work_package(self.request,self.receipt,self.heads).exchange_id, wp.exchange_id)

    def test_freshness_checked_again(self):
        self.heads[self.request["repo"]] = None
        with self.assertRaises(ValueError):
            prepare_work_package(self.request,self.receipt,self.heads)

    def test_blocked_receipt(self):
        self.receipt["decision"] = "blocked"
        with self.assertRaises(ValueError):
            prepare_work_package(self.request,self.receipt,self.heads)

    def test_cross_scope_write_rejected(self):
        self.request["allowed_paths"].append("unreviewed.py")
        with self.assertRaises(ValueError):
            prepare_work_package(self.request,self.receipt,self.heads)

    def test_does_not_accept_missing_criteria(self):
        self.request["acceptance_criteria"] = []
        with self.assertRaises(ValueError):
            prepare_work_package(self.request,self.receipt,self.heads)

    def test_bad_branch_dependency_or_delimiter(self):
        for patch in ({"target_branch":"other"},{"depends_on":"oops"},
                      {"goal":"do --> not"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                prepare_work_package({**self.request, **patch}, self.receipt, self.heads)

    def test_auth_claim_rejected(self):
        self.receipt["authorization"] = True
        with self.assertRaises(ValueError):
            prepare_work_package(self.request,self.receipt,self.heads)


if __name__ == "__main__":
    unittest.main()
