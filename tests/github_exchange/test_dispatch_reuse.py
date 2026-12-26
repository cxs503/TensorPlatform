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

    def test_goal_preserves_raw_command_and_all_checks(self):
        from services.criteria_computability import check_computability, check_exchange_binding
        self.data["request"]["goal"] = "Verify the reference. Keep resistance > 1 in the narrative."
        command = self.data["request"]["repro_command"]
        body = build_mission(**self.data)
        result = check_computability(body["goal"])
        self.assertTrue(result["is_computable"])
        self.assertEqual(result["tuple"], {
            "measured_variable": "abs(draft_relative_error - (0))",
            "threshold": "0.05", "comparison_direction": "<=",
            "verification_command": command,
        })
        check_exchange_binding(body["goal"], body["task_key"], body["acceptance_criteria"])
        for bad in ("task", "metric", "target", "tolerance", "command", "missing", "required"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sample = deepcopy(body)
                last = sample["acceptance_criteria"][-1]
                if bad == "task":
                    sample["task_key"] += "-changed"
                elif bad == "command":
                    sample["goal"] = sample["goal"].replace(command, "other")
                elif bad == "missing":
                    sample["acceptance_criteria"].pop()
                else:
                    last[bad] = {"metric": "other", "target": 1, "tolerance": .1, "required": False}[bad]
                check_exchange_binding(sample["goal"], sample["task_key"], sample["acceptance_criteria"])

    def test_goal_exact_integer_and_invalid_inputs(self):
        from services.criteria_computability import check_computability, gate_reject_mission
        self.data["admission"]["metrics"] = [dict(metric="compiled", target=1, tolerance=0)]
        self.data["request"]["goal"] = "Verify the Git object and check ice <= 5 using pytest tests."
        self.data["request"]["repro_command"] = command = "git show HEAD:README.md | wc -l"
        goal = build_mission(**self.data)["goal"]
        self.assertEqual(check_computability(goal)["tuple"], {
            "measured_variable": "compiled", "threshold": "1",
            "comparison_direction": "==", "verification_command": command,
        })
        for damaged in (goal + "\n" + goal, goal.replace(command, " "),
                        goal.replace("criteria:v1", "criteria:v2"), goal.replace('"checks"', '"bad"'),
                        goal.replace('"target":1', '"target":true'),
                        goal.replace('"tolerance":0', '"tolerance":-1'),
                        goal.replace('"comparison_direction":"=="', '"comparison_direction":"<"')):
            with self.subTest(damaged=damaged):
                self.assertIsNotNone(gate_reject_mission(damaged))
        self.data["request"]["goal"] += "\ntensor-exchange-criteria:v1 {}"
        with self.assertRaises(ValueError):
            build_mission(**self.data)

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
