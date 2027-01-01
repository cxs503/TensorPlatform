"""Real Git controls for the cross-repository source inventory."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/audit"))
from cross_repo_source_inventory import census, main, INPUT_SCHEMA


class CensusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.same = "# genuine shared content\n" + "x = 1\n" * 30
        for name, path, unique in (("A", "src/a", "A"), ("B", "pkg/b", "B")):
            r = self.root / name
            r.mkdir()
            self.git(r, "init", "-q")
            self.git(r, "config", "user.name", "fixture")
            self.git(r, "config", "user.email", "fixture@example.invalid")
            for file, data in ((path + "/shared.py", self.same),
                               (path + "/same_name.py", self.same + unique),
                               (path + "/tiny.py", "x=1"),
                               ("tests/ignored.py", self.same)):
                f = r / file
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(data)
            self.git(r, "add", "-A")
            self.git(r, "commit", "-qm", "fixture")
        self.spec = {"schema": INPUT_SCHEMA, "repositories": [
            {"name": "A", "roots": ["src"], "git": {"path": "A", "ref": "HEAD"}},
            {"name": "B", "roots": ["pkg"], "git": {"path": "B", "ref": "HEAD"}}]}

    def git(self, r, *args):
        return subprocess.check_output(["git", "-C", str(r), *args], text=True).strip()

    def test_real_objects_and_false_name_match(self):
        result = census(self.spec, self.root)
        self.assertEqual(result["python_file_count"], 4)
        self.assertEqual(len(result["exact_cross_repository_groups"]), 1)
        group = result["exact_cross_repository_groups"][0]
        self.assertEqual({x["path"] for x in group["entries"]}, {"src/a/shared.py", "pkg/b/shared.py"})
        self.assertEqual({g["basename"] for g in result["same_basename_candidates"]}, {"shared.py", "same_name.py"})
        self.assertEqual(result["verdict"], "INVENTORY_ONLY")

    def offline(self, truncate=False):
        r = self.root / "B"
        sha = self.git(r, "rev-parse", "HEAD")
        oid = self.git(r, "rev-parse", "HEAD:pkg")
        entries = []
        for row in self.git(r, "ls-tree", "-r", "-l", oid).splitlines():
            meta, path = row.split("\t", 1)
            mode, kind, obj, size = meta.split()
            entries.append({"path": path, "mode": mode, "type": kind, "sha": obj, "size": int(size)})
        (self.root / "B-tree.json").write_text(json.dumps({"sha": oid, "truncated": truncate, "tree": entries}))
        self.spec["repositories"][1] = {"name": "B", "roots": ["pkg"], "revision": sha,
                                        "trees": [{"prefix": "pkg", "file": "B-tree.json"}]}

    def test_local_and_pinned_subtree_same_census(self):
        result = census(self.spec, self.root)
        self.offline()
        other = census(self.spec, self.root)
        self.assertEqual(result["exact_cross_repository_groups"], other["exact_cross_repository_groups"])
        self.assertEqual(other["repositories"][1]["commit_tree_association"], "supplied_not_verified_locally")

    def test_truncated_input_withheld(self):
        self.offline(truncate=True)
        config = self.root / "config.json"
        config.write_text(json.dumps(self.spec))
        out = self.root / "result.json"
        out.write_text('{"verdict":"INVENTORY_ONLY"}')
        self.assertEqual(main(["--input", str(config), "--json", str(out)]), 2)
        self.assertEqual(json.loads(out.read_text())["verdict"], "WITHHELD")

    def test_unknown_root_rejected(self):
        self.spec["repositories"][1]["roots"] = ["missing"]
        with self.assertRaises(ValueError):
            census(self.spec, self.root)

    def test_duplicate_names_rejected(self):
        self.spec["repositories"][1]["name"] = "A"
        with self.assertRaises(ValueError):
            census(self.spec, self.root)

    def test_overlapping_roots_rejected(self):
        self.spec["repositories"][0]["roots"] = ["src", "src/a"]
        with self.assertRaises(ValueError):
            census(self.spec, self.root)

    def test_ambiguous_offline_prefix_rejected(self):
        self.offline()
        self.spec["repositories"][1]["trees"][0]["prefix"] = "other"
        with self.assertRaises(ValueError):
            census(self.spec, self.root)


if __name__ == "__main__":
    unittest.main()
