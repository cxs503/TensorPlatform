"""Standard library tests plus opt-in PyTorch and measured-receipt tests."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

import audit_archive
from validate_matched import SIZES, check, verify


class Archive(unittest.TestCase):
    def test_size_count(self):
        self.assertEqual(sum(len(sizes) for sizes in SIZES.values()), 18)

    def test_mutation(self):
        p = Path(__file__)
        with self.assertRaisesRegex(ValueError, "changed git blob"):
            audit_archive.load_file(p, "0"*40)

    def test_pinned_archive(self):
        root = Path(os.getenv("ADNUM_ARCHIVE", Path(__file__).resolve().parents[2]))
        report = audit_archive.audit(root)
        self.assertEqual(report["files"], 40)
        self.assertEqual(report["raw_rows"], 17882)
        self.assertEqual(report["rtx3090"]["gaps"], [])
        self.assertEqual(len(report["a100"]["gaps"]), 11)
        self.assertEqual(sum("storage" in x["max_size_errors"]
                             for x in report["a100"]["reports"] if not x["paired"]), 10)
        c03 = report["a100"]["reports"][2]
        failures = [x["rel_err"] for x in c03["accuracy_failures"] if x["method"] == "A3-orig"]
        self.assertEqual(list(map(float, failures)), [1., 1.])

    def test_empty_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"C08.jsonl").touch()
            with self.assertRaisesRegex(ValueError, "coverage"):
                verify(Path(d), "cpu")


@unittest.skipUnless(importlib.util.find_spec("torch"), "requires CPU PyTorch")
class Dispatch(unittest.TestCase):
    def test_reference(self):
        import torch
        import matched_paths
        x = torch.ones(3, dtype=torch.float64)
        self.assertEqual(matched_paths.check(x, x, 1e-9), 0.)
        for bad in (x[:2], x*float("nan"), x*1.01, (), (x, x)):
            with self.assertRaises(ArithmeticError):
                matched_paths.check(bad, x, 1e-9)

    def test_stale_fem(self):
        from fem_device_check import resolve
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "commit mismatch"):
                resolve("C04", Path(d))

    def test_real_dispatch(self):
        from dispatch_check import diagnose
        diagnose("cpu", {"checks": {}})

    def test_no_grad(self):
        import torch
        from dispatch_check import diagnose
        with torch.no_grad(), self.assertRaises(RuntimeError):
            diagnose("cpu", {"checks": {}})


@unittest.skipUnless(os.environ.get("ADNUM_RESULTS"), "requires raw CPU benchmark receipts")
class Raw(unittest.TestCase):
    def test_fresh(self):
        self.assertEqual(len(verify(Path(os.environ["ADNUM_RESULTS"]), "cpu")), 18)

    def test_tampering(self):
        s = (Path(os.environ["ADNUM_RESULTS"])/"C13.jsonl").read_text().splitlines()[0]
        for mutate in (
            lambda r: r.update(source="bad"),
            lambda r: r.update(loaded_sha256={}),
            lambda r: r["methods"].pop("A1-opt-c"),
            lambda r: r["methods"]["A5"].update(graphs=0),
            lambda r: r["methods"]["A4"]["samples_ms"].pop(),
            lambda r: r["methods"]["A5"]["errors"].__setitem__(0, 1.),
            lambda r: r["physics"].update(ibb_error=float("nan")),
            lambda r: r["analytic_over_ad"].update(compiled=100.),
        ):
            r = json.loads(s)
            mutate(r)
            with self.assertRaises(ValueError):
                check(r, "cpu")
