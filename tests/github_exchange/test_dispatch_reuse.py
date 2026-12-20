"""Run with PYTHONPATH=backend against the existing public reference."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from github_exchange.dispatch_reuse import build_mission
from services.mission_acceptance import acceptance_criteria_sha256

HERE = Path(__file__).resolve().parent


class DispatchContract(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "reuse_public_reference.json").read_bytes())
        self.data["admission"] = json.loads((HERE / "dispatch_public_admission.json").read_bytes())

    def test_identity_and_freeze_are_separate(self):
        first = build_mission(**self.data)
        self.assertEqual(first["base_ref"], self.data["request"]["base_sha"])
        self.assertEqual(first["task_class"], "research")
        self.assertEqual(first["origin"], "agent")
        self.assertEqual(first["acceptance_criteria"][0]["statement"],
                         self.data["request"]["acceptance_criteria"][0])
        self.data["admission"]["metrics"][0]["tolerance"] = .04
        second = build_mission(**self.data)
        self.assertEqual(first["task_key"], second["task_key"])
        self.assertNotEqual(acceptance_criteria_sha256(first["acceptance_criteria"]),
                            acceptance_criteria_sha256(second["acceptance_criteria"]))

    def test_incomplete_and_ambiguous_requests_block(self):
        for section, delta in (
            ("request", {"depends_on": ["unresolved"]}),
            ("receipt", {"authorization": True}),
            ("heads", {"cxs503/TensorDEM": None}),
            ("admission", {"project": "other"}),
            ("admission", {"target_repo": "other/TensorDEM"}),
            ("admission", {"problem_tree": ["only one"]}),
            ("admission", {"baseline_gap": ""}),
            ("admission", {"metrics": []}),
            ("admission", {"budget": {}}),
        ):
            data = deepcopy(self.data)
            data[section].update(delta)
            with self.subTest(section=section, delta=delta), self.assertRaises(ValueError):
                build_mission(**data)

    def test_admission_rejects_ambiguous_or_unmeasurable_metrics(self):
        original = self.data["admission"]["metrics"][0]
        for delta in (
            {"metric": None, "target": None, "tolerance": None, "statement": "qualitative only"},
            {"metric": "  "}, {"target": None}, {"tolerance": -1}, {"target": True},
            {"tolerance": float("nan")}, {"target": float("inf")}, {"tolerance": "0.05"},
            {"required": False},
        ):
            self.data["admission"]["metrics"] = [{**original, **delta}]
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                build_mission(**self.data)
        self.data["admission"]["metrics"] = [original, {**original, "metric": original["metric"] + " "}]
        with self.assertRaises(ValueError):
            build_mission(**self.data)


if __name__ == "__main__":
    unittest.main()
