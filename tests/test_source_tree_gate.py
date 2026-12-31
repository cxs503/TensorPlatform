"""Real temporary Git commits: positive, negative, deletion and fail-closed controls."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/audit/source_tree_gate.py"
BODY = "def calculate(x):\n    return x + 1\n" + "# evidence\n" * 12


class SourceTreeGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.out = Path(self.tmp.name) / "result.json"
        self.git("init", "-q")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "test@example.invalid")
        self.write("src/p/solver.py", BODY)
        self.write(".stage_old/src/p/solver.py", BODY)
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def write(self, path, text):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def invoke(self, *args):
        p = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(self.repo),
                            "--json", str(self.out), *args], capture_output=True, text=True)
        return p.returncode, json.loads(self.out.read_text())

    def check(self):
        return self.invoke("check", "--base", self.base, "--head", "HEAD")

    def test_historical_debt_and_clean_addition_pass(self):
        self.write("tests/test_solver.py", BODY)
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 0)
        self.assertEqual(result["head"]["duplicate_python_excess"], 2)
        self.assertEqual(result["head"]["finding_counts"]["TRACKED_WORKSPACE"], 1)

    def test_new_nested_core_copy_fails(self):
        self.write("backup/src/p/solver.py", BODY)
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 1)
        self.assertEqual(result["violations"][0]["rule"], "EXACT_SOURCE_MIRROR")

    def test_nested_copy_inside_core_also_fails(self):
        self.write("src/archive/src/p/solver.py", BODY)
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 1)
        self.assertEqual(result["violations"][0]["path"], "src/archive/src/p/solver.py")

    def test_complete_external_tree_reproduces_git_inventory(self):
        tree = self.git("ls-tree", "-r", "-l", "HEAD")
        rows = []
        for line in tree.splitlines():
            meta, path = line.split("\t", 1)
            mode, kind, oid, size = meta.split()
            rows.append(dict(path=path, type=kind, mode=mode, sha=oid, size=int(size)))
        path = self.repo / "tree.json"
        path.write_text(json.dumps({"sha": self.base, "truncated": False, "tree": rows}))
        _, local = self.invoke("scan")
        rc, remote = self.invoke("scan", "--tree-json", str(path))
        self.assertEqual(rc, 0)
        self.assertEqual(local["inventory"], remote["inventory"])

    def test_workspace_growth_and_modified_workspace_fail(self):
        self.write(".stage_old/src/p/solver.py", BODY + "# changed\n")
        self.write("cj314/repo/output.json", "{}")
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 1)
        self.assertEqual({v["path"] for v in result["violations"]},
                         {".stage_old/src/p/solver.py", "cj314/repo/output.json"})

    def test_deleting_existing_copy_passes(self):
        self.git("rm", "-q", ".stage_old/src/p/solver.py")
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 0)
        self.assertEqual(result["head"]["duplicate_python_excess"], 0)
        self.assertEqual(result["head"]["findings"], [])

    def test_move_debt_to_another_path_cannot_hide_growth(self):
        self.git("mv", ".stage_old", ".stage_new")
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 1)
        self.assertEqual(result["violations"][0]["path"], ".stage_new/src/p/solver.py")

    def test_scan_is_distinct_from_gate(self):
        rc, result = self.invoke("scan")
        self.assertEqual(rc, 0)
        self.assertEqual(result["verdict"], "INVENTORY_ONLY")
        self.assertEqual(result["inventory"]["duplicate_python_excess"], 1)

    def test_missing_ref_fails_closed_and_overwrites_report(self):
        self.invoke("scan")
        rc, result = self.invoke("check", "--base", "not-a-real-ref")
        self.assertEqual(rc, 2)
        self.assertEqual(result["verdict"], "WITHHELD")

    def test_truncated_external_tree_fails_closed(self):
        path = self.repo / "tree.json"
        path.write_text(json.dumps({"sha": "a" * 40, "truncated": True, "tree": []}))
        rc, result = self.invoke("scan", "--tree-json", str(path))
        self.assertEqual(rc, 2)
        self.assertEqual(result["verdict"], "WITHHELD")

    def test_nontrivial_source_mirror_only_for_exact_bytes(self):
        self.write("research/src/p/solver.py", BODY + "# new research\n")
        self.commit()
        rc, result = self.check()
        self.assertEqual(rc, 0)
        self.assertFalse(result["violations"])

    def test_untracked_workspaces_do_not_affect_gate(self):
        self.write(".stage_local/junk.py", BODY)
        rc, result = self.check()
        self.assertEqual(rc, 0)
        self.assertEqual(result["head"]["tracked_blobs"], 2)

    def test_custom_package_root(self):
        self.write("p/kernel.py", BODY + "# different\n")
        self.write("copy/p/kernel.py", BODY + "# different\n")
        self.commit()
        rc, result = self.invoke("--canonical-root", "p", "check", "--base", self.base)
        self.assertEqual(rc, 1)
        self.assertEqual(result["violations"][0]["path"], "copy/p/kernel.py")


if __name__ == "__main__":
    unittest.main()
