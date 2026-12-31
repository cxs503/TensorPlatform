"""Real Git object and ancestry controls; no mocked Git."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/audit"))
from source_snapshot_retirement import manifest, check

class RetirementTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.r=Path(self.tmp.name)
        self.git("init","-q");self.git("config","user.name","test");self.git("config","user.email","test@example.invalid")
        self.write("src/kernel.py","canonical\n")
        self.write(".stage_old/src/kernel.py","canonical\n")
        self.write(".stage_old/evidence.json","divergent historical data\n")
        self.old=self.commit()
        self.m=manifest(self.r,self.old,[".stage_old"])
    def git(self,*args):
        return subprocess.check_output(["git","-C",str(self.r),*args],text=True).strip()
    def write(self,p,s):
        f=self.r/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(s)
    def commit(self):
        self.git("add","-A");self.git("commit","-qm","fixture");return self.git("rev-parse","HEAD")
    def retire(self,remove=True):
        if remove:self.git("rm","-qr",".stage_old")
        self.write("archive.json",json.dumps(self.m))
    def result(self):
        return check(self.r,self.old,self.commit(),"archive.json")
    def test_exact_and_divergent_counts_and_historical_recovery(self):
        self.assertEqual(self.m["roots"][0]["exact_relative_matches"],1)
        self.assertEqual(len(self.m["roots"][0]["divergent"]),1)
        self.retire();r=self.result()
        self.assertEqual(r["verdict"],"PASS")
        self.assertEqual(r["retired_files"],2)
        self.assertEqual(self.git("show",self.old+":.stage_old/evidence.json"),"divergent historical data")
    def test_non_retirement_change_rejected(self):
        self.retire();self.write("src/kernel.py","modified\n")
        self.assertIn("NON_RETIREMENT_CHANGE",self.result()["errors"])
    def test_partial_retirement_rejected(self):
        self.retire(False);self.git("rm",".stage_old/src/kernel.py")
        self.assertIn("RETIRED_ROOT_STILL_PRESENT",self.result()["errors"])
    def test_tampered_manifest_rejected(self):
        self.m["roots"][0]["file_count"]=1;self.retire()
        with self.assertRaises(ValueError):self.result()
    def test_reference_rejects_even_if_unchanged(self):
        self.write("run.py","path = '.stage_old/src/kernel.py'\n");self.old=self.commit()
        self.m=manifest(self.r,self.old,[".stage_old"]);self.retire()
        self.assertIn("SURVIVING_LITERAL_REFERENCE",self.result()["errors"])
    def test_base_changed_snapshot_rejected(self):
        self.write(".stage_old/evidence.json","new\n");base=self.commit()
        self.retire();r=check(self.r,base,self.commit(),"archive.json")
        self.assertIn("SNAPSHOT_OR_CANONICAL_CORRESPONDENCE_CHANGED",r["errors"])
    def test_extra_addition_explicit(self):
        self.retire();self.write("workflow.yml","checks\n")
        h=self.commit();r=check(self.r,self.old,h,"archive.json",["workflow.yml"])
        self.assertEqual(r["verdict"],"PASS")
    def test_arbitrary_source_root_rejected(self):
        with self.assertRaises(ValueError):manifest(self.r,self.old,["src"])

if __name__=="__main__":unittest.main()
