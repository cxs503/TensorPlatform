"""merge_master 判据机测试（零真实网络：全部 provider 用假件）。

覆盖任务书四条判据 + 机制约束：
  * 清算 N 张 awaiting PR：合并或留因，且「留因必有理由码」
  * 边界门负例：构造越界 PR MUST 拒并（词条从词表运行时读取，源码零域词）
  * 合并后任务状态回写正确（merged → 任务 succeeded）
  * 预算闸门、幂等（同 SHA 不重复合并）、崩溃恢复（回写失败重试）
  * 审计链可校验 + 篡改必被发现；回滚规格可执行
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.merge_master import gates as G  # noqa: E402
from tools.merge_master import rollback as RB  # noqa: E402
from tools.merge_master.audit import AuditLog, verify  # noqa: E402
from tools.merge_master.engine import Budget, Reconciler  # noqa: E402
from tools.merge_master.cycle_window import select_window  # noqa: E402
from tools.merge_master.model import (ACTION_LEAVE, ACTION_MERGE,  # noqa: E402
                                      ACTION_SKIP, MissionRecord, PullRequest,
                                      Reason)

REPO = "TensorPlatform"
LEXICON = REPO_ROOT / "data" / "boundary" / "pr_boundary_lexicon.json"


# --------------------------------------------------------------------------- #
# 假 provider
# --------------------------------------------------------------------------- #
class FakeLedger:
    def __init__(self, missions=None, writeback_ok=True):
        self.missions = dict(missions or {})
        self.writeback_ok = writeback_ok
        self.writes = []

    def find(self, repo, pr):
        return self.missions.get("%s#%d" % (repo, int(pr)))

    def writeback(self, mission_id, state, repo, pr, sha, note):
        self.writes.append({"mission_id": mission_id, "state": state,
                            "repo": repo, "pr": pr, "sha": sha, "note": note})
        if not self.writeback_ok:
            return {"ok": False, "status": 500, "error": "boom"}
        m = self.missions.get("%s#%d" % (repo, int(pr)))
        if m is not None and m.status != "succeeded":
            m.status = "succeeded" if state == "merged" else m.status
        return {"ok": True, "status": 200,
                "mission_status": m.status if m else "succeeded"}


class FakeChecks:
    def __init__(self, by_sha=None, baseline=None):
        self.by_sha = dict(by_sha or {})
        self.baseline = dict(baseline or {})

    def for_sha(self, repo, sha):
        return list(self.by_sha.get((repo, sha), []))

    def main_failing(self, repo):
        return list(self.baseline.get(repo, []))


class FakeDiffs:
    def __init__(self, diffs=None):
        self.diffs = dict(diffs or {})

    def diff(self, repo, pr):
        return self.diffs.get((repo, int(pr)))

    def diff_for_pr(self, pr):
        return self.diff(pr.repo, pr.number)


class FakeMerger:
    def __init__(self, ok=True, commit="deadbeef"):
        self.ok, self.commit, self.calls = ok, commit, []

    def merge_checked(self, pr, method=""):
        return self.merge(pr.repo, pr.number, pr.head_sha, method)

    def merge(self, repo, pr, sha, method=""):
        self.calls.append({"repo": repo, "pr": pr, "sha": sha,
                           "method": method})
        if not self.ok:
            return {"ok": False, "status": 405, "message": "not mergeable"}
        return {"ok": True, "status": 200, "merge_commit": self.commit + str(pr)}


class FakeQueue:
    def __init__(self, prs):
        self.prs = list(prs)

    def list_awaiting(self):
        return list(self.prs)


# --------------------------------------------------------------------------- #
# 构造件
# --------------------------------------------------------------------------- #
CLEAN_DIFF = """diff --git a/tools/merge_master/engine.py b/tools/merge_master/engine.py
--- a/tools/merge_master/engine.py
+++ b/tools/merge_master/engine.py
@@ -1,1 +1,2 @@
 import json
+PLACEHOLDER = 1
"""


def blocking_term() -> str:
    """从词表运行时取一个阻断词条（源码里不留任何域词字面量）。"""
    data = json.loads(LEXICON.read_text(encoding="utf-8"))
    for term in data["terms"]:
        for val in term["values"]:
            if term["kind"] == "word" and val.isascii() and " " not in val:
                return val
    raise AssertionError("no blocking term available")


def bad_diff() -> str:
    t = blocking_term()
    return ("diff --git a/backend/api/sneaky.py b/backend/api/sneaky.py\n"
            "--- a/backend/api/sneaky.py\n"
            "+++ b/backend/api/sneaky.py\n"
            "@@ -1,1 +1,2 @@\n"
            " x = 1\n"
            "+VALUE = \"%s_payload\"\n" % t)


# Fixed synthetic commit identities for software regression only. Never derive
# production approval pins from a live PR. Historical tests opt out explicitly.
FIXTURE_BASE = "f" * 40


def fixture_head(num):
    return format(num, "040x")


def mission(pid, *, accepted=True, status="awaiting_pr_merge",
            checks="pytest tests/test_x.py -q => 12 passed", pr=1,
            decided_by="eco_admin", approved_head=None, historical=False):
    return MissionRecord(mission_id=pid, status=status, accepted=accepted,
                         decided_by=decided_by, checks_text=checks,
                         pr_number=pr, repo=REPO,
                         evidence_head_commit=None if historical else (approved_head or fixture_head(pr)),
                         evidence_base_commit=None if historical else FIXTURE_BASE)


def green_checks(sha=fixture_head(1)):
    return [{"name": "backend suite", "status": "completed",
             "conclusion": "success", "head_sha": sha},
            {"name": "pytest main", "status": "completed",
             "conclusion": "success", "head_sha": sha}]


def mk_pr(num, *, sha=None, mergeable=True, state="open", merged=False):
    return PullRequest(repo=REPO, number=num, head_sha=sha or fixture_head(num),
                       base_sha=FIXTURE_BASE,
                       branch="agent/m%d" % num, state=state, merged=merged,
                       mergeable=mergeable, mergeable_state="clean")


def make(path, prs, missions, *, checks=None, diffs=None, merger=None,
         ledger=None, dry_run=False, budget=None):
    audit = AuditLog(str(Path(path) / "audit.jsonl"))
    ledger = ledger or FakeLedger(missions)
    by_sha = checks if checks is not None else {
        (REPO, pr.head_sha): green_checks(pr.head_sha) for pr in prs}
    d = diffs if diffs is not None else {(REPO, pr.number): CLEAN_DIFF
                                         for pr in prs}
    rec = Reconciler(queue=FakeQueue(prs), ledger=ledger,
                     checks=FakeChecks(by_sha), diffs=FakeDiffs(d),
                     merger=merger or FakeMerger(), audit=audit,
                     state_path=str(Path(path) / "state.json"),
                     budget=budget or Budget(), dry_run=dry_run)
    return rec, ledger, audit


# --------------------------------------------------------------------------- #
# 1. 判据全绿 → 合并 + 回写 + 回滚规格
# --------------------------------------------------------------------------- #
def test_green_pr_merges_writes_back_and_records_rollback(tmp_path):
    pr = mk_pr(101)
    rec, ledger, audit = make(tmp_path, [pr], {"%s#101" % REPO: mission(9001, pr=101)})
    rep = rec.run_cycle()
    assert rep.counts() == {"total": 1, "merged": 1, "left": 0, "skipped": 0, "planned": 0}
    d = rep.decisions[0]
    assert d.action == ACTION_MERGE and d.merge_commit == "deadbeef101"
    assert ledger.writes and ledger.writes[0]["state"] == "merged"
    assert ledger.writes[0]["mission_id"] == 9001
    assert d.mission_status == "succeeded"
    assert d.rollback["kind"] == "revert_merge"
    assert any("revert -m 1" in s for s in d.rollback["steps"])
    assert [g.gate for g in d.gates] == [G.G1, G.G2, G.G3, G.G4, G.G5]
    assert verify(str(tmp_path / "audit.jsonl"))["ok"] is True


# --------------------------------------------------------------------------- #
# 2. 十二张 awaiting PR 一轮清跑：合并或留因（留因必带理由码）
# --------------------------------------------------------------------------- #
def test_twelve_awaiting_prs_all_cleared_with_action_or_reason(tmp_path):
    prs, missions, by_sha, diffs = [], {}, {}, {}
    # 3 张应当合并（不同 SHA，避开幂等/预算）
    for n in (201, 202, 203):
        pr = mk_pr(n)
        prs.append(pr)
        missions["%s#%d" % (REPO, n)] = mission(9100 + n, pr=n)
        by_sha[(REPO, pr.head_sha)] = green_checks(pr.head_sha)
        diffs[(REPO, n)] = CLEAN_DIFF
    # 9 张各类留因
    bad_cases = {
        204: ("no_mission", None, green_checks(), CLEAN_DIFF),
        205: ("acceptance", mission(9205, accepted=False), green_checks(),
              CLEAN_DIFF),
        206: ("quality", mission(9206, pr=206),
              [{"name": "backend suite", "status": "completed",
                "conclusion": "failure"}], CLEAN_DIFF),
        207: ("tests", mission(9207, pr=207, checks=""),
              [{"name": "lint", "status": "completed",
                "conclusion": "success"}], CLEAN_DIFF),
        208: ("conflict", mission(9208, pr=208), green_checks(), CLEAN_DIFF),
        209: ("boundary", mission(9209, pr=209), green_checks(), bad_diff()),
        210: ("no_mission", None, green_checks(), CLEAN_DIFF),
        211: ("quality", mission(9211, pr=211),
              [{"name": "frontend", "status": "completed",
                "conclusion": "cancelled"}], CLEAN_DIFF),
        212: ("boundary", mission(9212, pr=212), green_checks(), bad_diff()),
    }
    for n, (_kind, m, chk, df) in bad_cases.items():
        pr = mk_pr(n, mergeable=False if n == 208 else True)
        prs.append(pr)
        if m is not None:
            missions["%s#%d" % (REPO, n)] = m
        by_sha[(REPO, pr.head_sha)] = [dict(c, head_sha=pr.head_sha) for c in chk]
        diffs[(REPO, n)] = df
    rec, _ledger, _audit = make(tmp_path, prs, missions, checks=by_sha,
                                diffs=diffs, budget=Budget(max_merges=5,
                                                           max_mutations=20))
    rep = rec.run_cycle()
    c = rep.counts()
    assert c["total"] == 12
    assert c["merged"] == 3 and c["left"] == 9
    for d in rep.leaves():
        assert d.reasons, "留因的 PR 必须带理由码: %s" % d.pr.key
    leaves = {d.pr.number: d.reasons for d in rep.leaves()}
    assert Reason.NO_MISSION in leaves[204]
    assert Reason.ACCEPTANCE_MISSING in leaves[205]
    assert Reason.QUALITY_RED in leaves[206]
    assert Reason.TESTS_MISSING in leaves[207]
    assert Reason.CONFLICT in leaves[208]
    assert Reason.BOUNDARY_FAIL in leaves[209]
    assert Reason.BOUNDARY_FAIL in leaves[212]
    assert verify(str(tmp_path / "audit.jsonl"))["ok"] is True


# --------------------------------------------------------------------------- #
# 3. 边界门负例：越界 PR MUST 拒并（且根本不触发 merge 动作）
# --------------------------------------------------------------------------- #
def test_boundary_negative_pr_is_rejected_and_never_merged(tmp_path):
    pr = mk_pr(301)
    merger = FakeMerger()
    rec, ledger, _ = make(tmp_path, [pr],
                          {"%s#301" % REPO: mission(9301, pr=301)},
                          diffs={(REPO, 301): bad_diff()}, merger=merger)
    rep = rec.run_cycle()
    d = rep.decisions[0]
    assert d.action == ACTION_LEAVE
    assert Reason.BOUNDARY_FAIL in d.reasons
    assert merger.calls == [] and ledger.writes == []
    g5 = [g for g in d.gates if g.gate == G.G5][0]
    assert g5.ok is False and g5.evidence["counts"]["violations"] >= 1
    assert g5.evidence["lexicon"]["sha256"]


def test_boundary_whitelisted_path_still_judged_as_code(tmp_path):
    """白名单目录里塞可执行脚本仍按代码扫描（不得成为越界后门）。"""
    t = blocking_term()
    diff = ("diff --git a/docs/reports/x.py b/docs/reports/x.py\n"
            "--- a/docs/reports/x.py\n"
            "+++ b/docs/reports/x.py\n"
            "@@ -1,1 +1,2 @@\n"
            " pass\n"
            "+PAYLOAD = \"%s_box\"\n" % t)
    out = G.gate_boundary(diff)
    assert out.ok is False
    assert out.evidence["counts"]["violations"] >= 1


def test_boundary_gate_fails_closed_when_diff_unavailable():
    out = G.gate_boundary(None)
    assert out.ok is False
    assert out.evidence["reason"] == Reason.BOUNDARY_ERROR


# --------------------------------------------------------------------------- #
# 4. 基线只作诊断：同名检查失败不能证明没有新增缺陷
# --------------------------------------------------------------------------- #
def test_baseline_red_and_new_red_both_block_merge():
    checks = [{"name": "contract tests", "status": "completed",
               "conclusion": "failure", "head_sha": "sha1"}]
    known = G.gate_quality(checks, ["contract tests"], head_sha="sha1")
    assert known.ok is False and known.evidence["new_red"] == []
    assert known.evidence["failed"] == ["contract tests"]
    bad = G.gate_quality(checks + [{"name": "backend suite",
                                    "status": "completed",
                                    "conclusion": "failure", "head_sha": "sha1"}],
                         ["contract tests"], head_sha="sha1")
    assert bad.ok is False and bad.evidence["new_red"] == ["backend suite"]


def test_pending_check_blocks_merge(tmp_path):
    pr = mk_pr(401)
    checks = {(REPO, pr.head_sha): [{"name": "backend suite",
                                     "head_sha": pr.head_sha,
                                     "status": "in_progress",
                                     "conclusion": None}]}
    rec, _l, _a = make(tmp_path, [pr], {"%s#401" % REPO: mission(9401, pr=401)},
                       checks=checks,
                       diffs={(REPO, 401): CLEAN_DIFF})
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_LEAVE and Reason.QUALITY_RED in d.reasons


# --------------------------------------------------------------------------- #
# 5. 预算闸门：超限的 PR 留在队列并附 budget_exhausted
# --------------------------------------------------------------------------- #
def test_budget_caps_merges_and_requeues_rest(tmp_path):
    prs = [mk_pr(500 + i) for i in range(5)]
    missions = {"%s#%d" % (REPO, p.number): mission(9500 + p.number,
                                                    pr=p.number) for p in prs}
    rec, _l, _a = make(tmp_path, prs, missions,
                       budget=Budget(max_merges=2, max_mutations=8))
    rep = rec.run_cycle()
    assert rep.counts()["merged"] == 2
    left = rep.leaves()
    assert len(left) == 3
    assert all(Reason.BUDGET in d.reasons for d in left)
    assert rec.state["queue"], "预算挡下的 PR 必须进队列（不丢）"


# --------------------------------------------------------------------------- #
# 6. plan 模式：判据全绿也不动远端
# --------------------------------------------------------------------------- #
def test_dry_run_never_merges_or_writes_back(tmp_path):
    pr = mk_pr(601)
    merger = FakeMerger()
    rec, ledger, _ = make(tmp_path, [pr], {"%s#601" % REPO: mission(9601, pr=601)},
                          merger=merger, dry_run=True)
    rep = rec.run_cycle()
    d = rep.decisions[0]
    assert d.action == ACTION_MERGE and Reason.DRY_RUN in d.reasons
    assert merger.calls == [] and ledger.writes == []
    assert rep.counts() == {"total": 1, "merged": 0, "left": 0,
                            "skipped": 0, "planned": 1}
    assert rep.to_json()["counts"]["merged"] == 0
    assert rep.to_json()["counts"]["planned"] == 1
    assert rec.state["last_cycle"] == rep.counts()
    assert rep.merges() == []
    assert rep.plans() == [d]


# --------------------------------------------------------------------------- #
# 7. 幂等：同 head SHA 第二轮不重复合并
# --------------------------------------------------------------------------- #
def test_second_cycle_is_idempotent(tmp_path):
    # This legacy unit test must supply valid Git object identities: the
    # execution receipt verifier deliberately rejects short placeholders.
    pr = mk_pr(701, sha="a" * 40)
    merger = FakeMerger(commit="b" * 37)
    rec, ledger, _ = make(tmp_path, [pr], {"%s#701" % REPO: mission(9701, pr=701, approved_head="a" * 40)},
                          merger=merger)
    rec.run_cycle()
    rec2, _l2, _a2 = make(tmp_path, [pr],
                          {"%s#701" % REPO: mission(9701, pr=701, approved_head="a" * 40)},
                          merger=merger)
    rep2 = rec2.run_cycle()
    assert rep2.decisions[0].action == ACTION_SKIP
    assert Reason.ALREADY_DECIDED in rep2.decisions[0].reasons
    assert len(merger.calls) == 1 and len(ledger.writes) == 1


# --------------------------------------------------------------------------- #
# 8. 崩溃恢复：回写失败 → 落 writeback_pending；下一轮按 merged 事实补写
# --------------------------------------------------------------------------- #
def test_writeback_failure_is_retried_on_next_cycle(tmp_path):
    pr = mk_pr(801, sha="a" * 40)
    missions = {"%s#801" % REPO: mission(9801, pr=801, approved_head="a" * 40)}
    ledger = FakeLedger(missions, writeback_ok=False)
    rec, _l, _a = make(tmp_path, [pr], missions, ledger=ledger,
                       merger=FakeMerger(commit="b" * 37))
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_MERGE
    assert Reason.WRITEBACK_FAILED in d.reasons
    assert "%s#801" % REPO in rec.state["writeback_pending"]

    ledger.writeback_ok = True
    merged = mk_pr(801, sha=pr.head_sha, state="closed", merged=True)
    merged.merge_commit_sha = d.merge_commit
    rec2, _l2, _a2 = make(tmp_path, [merged], missions, ledger=ledger)
    d2 = rec2.run_cycle().decisions[0]
    assert d2.action == ACTION_SKIP and Reason.ALREADY_MERGED in d2.reasons
    assert ledger.writes[-1]["state"] == "merged"
    assert d2.merge_commit == d.merge_commit
    assert rec2.run_cycle().decisions[0].merge_commit == d.merge_commit
    assert len(ledger.writes) == 2


@pytest.mark.parametrize("failure", ["exception", "invalid_response", "false_string"])
def test_writeback_transport_failure_preserves_actual_merge(tmp_path, failure):
    class FaultLedger(FakeLedger):
        def writeback(self, *args, **kwargs):
            if not self.writeback_ok:
                if failure == "exception":
                    raise OSError("private transport detail")
                if failure == "invalid_response":
                    return ["invalid"]
                return {"ok": "false", "status": 200}
            return super().writeback(*args, **kwargs)

    pr = mk_pr(802, sha="a" * 40)
    missions = {pr.key: mission(9802, pr=802, approved_head="a" * 40)}
    ledger = FaultLedger(missions, writeback_ok=False)
    merger = FakeMerger(commit="b" * 37)
    rec, _, _ = make(tmp_path, [pr], missions, ledger=ledger, merger=merger)
    report = rec.run_cycle()
    d = report.decisions[0]
    assert d.action == ACTION_MERGE
    assert report.counts()["merged"] == 1
    assert Reason.WRITEBACK_FAILED in d.reasons
    persisted = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    receipt = persisted["writeback_pending"][pr.key]
    assert receipt["merge_commit"] == d.merge_commit
    assert receipt["sha"] == pr.head_sha and receipt["mission_id"] == 9802
    assert "private transport detail" not in json.dumps(persisted)
    assert len(merger.calls) == 1 and not ledger.writes

    ledger.writeback_ok = True
    merged = mk_pr(802, sha=pr.head_sha, state="closed", merged=True)
    merged.merge_commit_sha = d.merge_commit
    restarted, _, _ = make(tmp_path, [merged], missions, ledger=ledger, merger=merger)
    recovered = restarted.run_cycle().decisions[0]
    assert recovered.action == ACTION_SKIP and recovered.merge_commit == d.merge_commit
    assert Reason.WRITEBACK_FAILED not in recovered.reasons
    assert len(merger.calls) == len(ledger.writes) == 1
    assert pr.key not in restarted.state["writeback_pending"]


def test_merge_api_failure_leaves_pr_in_queue(tmp_path):
    pr = mk_pr(811)
    merger = FakeMerger(ok=False)
    rec, ledger, _ = make(tmp_path, [pr],
                          {"%s#811" % REPO: mission(9811, pr=811)},
                          merger=merger)
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_LEAVE and Reason.MERGE_FAILED in d.reasons
    assert ledger.writes == [] and rec.state["queue"]


def test_engine_survives_provider_exception(tmp_path):
    class Boom:
        def find(self, repo, pr):
            raise RuntimeError("ledger down")

        def writeback(self, *a, **k):
            raise RuntimeError("down")

    pr = mk_pr(821)
    rec, _l, _a = make(tmp_path, [pr], {})
    rec.ledger = Boom()
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_LEAVE and d.reasons


# --------------------------------------------------------------------------- #
# 9. 审计链：可校验 + 篡改必被发现
# --------------------------------------------------------------------------- #
def test_audit_chain_detects_tampering(tmp_path):
    pr = mk_pr(901)
    rec, _l, _a = make(tmp_path, [pr], {"%s#901" % REPO: mission(9901, pr=901)})
    rec.run_cycle()
    path = str(tmp_path / "audit.jsonl")
    ok = verify(path)
    assert ok["ok"] is True and ok["records"] >= 4
    lines = open(path, encoding="utf-8").read().splitlines()
    rec0 = json.loads(lines[2])
    rec0["payload"]["action"] = "SKIP"
    lines[2] = json.dumps(rec0, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    bad = verify(path)
    assert bad["ok"] is False and bad["first_bad"]["line"] == 3


# --------------------------------------------------------------------------- #
# 10. 回滚路径：规格可解析可执行计划
# --------------------------------------------------------------------------- #
def test_rollback_spec_plan_and_validation(tmp_path):
    pr = mk_pr(1001)
    rec, _l, _a = make(tmp_path, [pr],
                       {"%s#1001" % REPO: mission(10001, pr=1001)})
    d = rec.run_cycle().decisions[0]
    spec_path = tmp_path / "rollback.json"
    spec_path.write_text(json.dumps(d.rollback, ensure_ascii=False),
                         encoding="utf-8")
    spec = RB.load(str(spec_path))
    steps = RB.plan(spec)
    assert steps and all(isinstance(s, str) for s in steps)
    assert any(spec["merge_commit"] in s for s in steps)
    broken = dict(spec)
    broken.pop("merge_commit")
    with pytest.raises(ValueError):
        bad = tmp_path / "broken.json"
        bad.write_text(json.dumps(broken), encoding="utf-8")
        RB.load(str(bad))


@pytest.mark.parametrize("decider", ["", " ", "\t\n", None])
def test_acceptance_gate_rejects_report_only_record(decider):
    m = MissionRecord(mission_id=1, status="succeeded", accepted=True,
                      decided_by=decider, report_id=4242)
    assert not G.gate_acceptance(m).ok
    assert G.gate_acceptance(m).evidence["reason"] == Reason.ACCEPTANCE_MISSING
    m2 = MissionRecord(mission_id=2, status="succeeded", accepted=False,
                       decided_by="")
    assert G.gate_acceptance(m2).ok is False



def test_acceptance_gate_matches_mission_status_contract():
    contract = json.loads((REPO_ROOT / "backend" / "contracts" /
                           "mission_status_vocab.v1.json").read_text(encoding="utf-8"))
    for status in contract["statuses"]:
        record = MissionRecord(mission_id=42, status=status, accepted=True,
                               decided_by="reviewer", report_id=4242)
        expected = status in {"awaiting_pr_merge", "succeeded"}
        assert G.gate_acceptance(record).ok is expected, status


@pytest.mark.parametrize("status", ["", "unknown", "SUCCEEDED", "cancelled",
                                    "rejected", "blocked"])
def test_acceptance_gate_rejects_unknown_or_noncanonical_status(status):
    record = MissionRecord(mission_id=42, status=status, accepted=True,
                           decided_by="reviewer", report_id=4242)
    assert not G.gate_acceptance(record).ok


@pytest.mark.parametrize("status", ["reopened", "revoked", "suspended",
                                    "claimed", "awaiting_acceptance", "orphan",
                                    "stopped"])
def test_invalidated_mission_never_reaches_merge(tmp_path, status):
    pr = mk_pr(1101)
    rec, ledger, _a = make(tmp_path, [pr],
                           {f"{REPO}#1101": mission(11001, pr=1101, status=status)})
    decision = rec.run_cycle().decisions[0]
    assert decision.action == ACTION_LEAVE
    assert Reason.ACCEPTANCE_MISSING in decision.reasons
    assert not rec.merger.calls
    assert not ledger.writes


def test_cycle_report_json_is_serializable(tmp_path):
    pr = mk_pr(1101)
    rec, _l, _a = make(tmp_path, [pr],
                       {"%s#1101" % REPO: mission(11001, pr=1101)})
    rep = rec.run_cycle()
    blob = json.dumps(rep.to_json(), ensure_ascii=False)
    assert "tp.merge_master.cycle/v1" in blob
    assert json.loads(blob)["counts"]["merged"] == 1


@pytest.mark.parametrize("oracle_state", [
    "blocked", "draft", "behind", "unknown", "unstable", "has_hooks", "", "future_state",
])
def test_nonclean_mergeability_blocks_even_green_head(tmp_path, oracle_state):
    pr = mk_pr(901)
    pr.mergeable_state = oracle_state
    merger = FakeMerger()
    rec, ledger, _ = make(tmp_path, [pr], {"%s#901" % REPO: mission(9901, pr=901)},
                          merger=merger)
    result = rec.run_cycle().decisions[0]
    assert result.action == ACTION_LEAVE
    assert Reason.CONFLICT in result.reasons
    assert merger.calls == []
    assert ledger.writes == []


def test_clean_mergeability_oracle_positive_control():
    assert G.gate_conflict(mk_pr(902)).ok


def test_plan_does_not_count_as_executed_merge(tmp_path):
    pr = mk_pr(1201)
    missions = {pr.key: mission(11201, pr=pr.number)}
    merger = FakeMerger()
    plan, ledger, _ = make(tmp_path, [pr], missions, merger=merger,
                           dry_run=True)
    assert Reason.DRY_RUN in plan.run_cycle().decisions[0].reasons
    assert not merger.calls and not ledger.writes
    live, live_ledger, _ = make(tmp_path, [pr], missions, merger=merger)
    decision = live.run_cycle().decisions[0]
    assert decision.action == ACTION_MERGE
    assert decision.merge_commit
    assert len(merger.calls) == len(live_ledger.writes) == 1


def test_plan_does_not_hide_new_ci_failure(tmp_path):
    pr = mk_pr(1202)
    missions = {pr.key: mission(11202, pr=pr.number)}
    merger = FakeMerger()
    plan, _, _ = make(tmp_path, [pr], missions, merger=merger, dry_run=True)
    assert Reason.DRY_RUN in plan.run_cycle().decisions[0].reasons
    live, ledger, _ = make(tmp_path, [pr], missions, merger=merger,
                           checks={(REPO, pr.head_sha): [
                               {"name": "pytest", "head_sha": pr.head_sha,
                                "status": "completed", "conclusion": "failure"}
                           ]})
    decision = live.run_cycle().decisions[0]
    assert decision.action == ACTION_LEAVE
    assert Reason.QUALITY_RED in decision.reasons
    assert not merger.calls and not ledger.writes


@pytest.mark.parametrize("disabled", [G.G1, G.G2, G.G3, G.G4, G.G5])
def test_live_engine_refuses_disabled_gate(tmp_path, disabled):
    pr = mk_pr(1203)
    merger = FakeMerger()
    rec, ledger, _ = make(tmp_path, [pr],
                          {pr.key: mission(11203, pr=pr.number)}, merger=merger)
    rec.gates.disabled.add(disabled)
    decision = rec.run_cycle().decisions[0]
    assert decision.action == ACTION_LEAVE
    assert Reason.QUALITY_MISSING in decision.reasons
    assert disabled in decision.detail
    assert not merger.calls and not ledger.writes


def test_plan_can_still_ablate_without_mutating_remote(tmp_path):
    pr = mk_pr(1204)
    merger = FakeMerger()
    rec, ledger, _ = make(tmp_path, [pr],
                          {pr.key: mission(11204, pr=pr.number)}, merger=merger,
                          dry_run=True)
    rec.gates.disabled.add(G.G5)
    decision = rec.run_cycle().decisions[0]
    assert Reason.DRY_RUN in decision.reasons
    assert not merger.calls and not ledger.writes


def test_live_queue_bounded_scan_rotates_across_restarts(tmp_path):
    prs = [mk_pr(n) for n in (103, 101, 105, 102, 104)]
    budget = Budget(max_prs=2)
    rec, _, _ = make(tmp_path, prs, {}, budget=budget)
    first = rec.run_cycle()
    assert [d.pr.number for d in first.decisions] == [101, 102]
    # The next process sees a reordered snapshot and a removed cursor key.
    remaining = [pr for pr in reversed(prs) if pr.number != 102]
    rec2, _, _ = make(tmp_path, remaining, {}, budget=budget)
    second = rec2.run_cycle()
    third = rec2.run_cycle()
    assert [d.pr.number for d in second.decisions] == [103, 104]
    assert [d.pr.number for d in third.decisions] == [105, 101]
    assert all(d.action == ACTION_LEAVE for r in (first, second, third)
               for d in r.decisions)


def test_live_queue_plan_and_explicit_snapshot_do_not_move_execute_cursor(tmp_path):
    prs = [mk_pr(n) for n in (101, 102, 103)]
    budget = Budget(max_prs=1)
    rec, _, _ = make(tmp_path, prs, {}, budget=budget)
    assert rec.run_cycle().decisions[0].pr.number == 101
    assert rec.run_cycle(prs=[prs[2], prs[0]]).decisions[0].pr.number == 103
    assert rec.state["live_window_cursor_execute"] == prs[0].key
    plan, _, _ = make(tmp_path, prs, {}, budget=budget, dry_run=True)
    assert plan.run_cycle().decisions[0].pr.number == 101
    assert plan.state["live_window_cursor_execute"] == prs[0].key
    rec2, _, _ = make(tmp_path, prs, {}, budget=budget)
    assert rec2.run_cycle().decisions[0].pr.number == 102


def test_live_window_eventually_visits_every_key():
    items = [SimpleNamespace(key=k) for k in ('C#1', 'A#2', 'A#1', 'B#1', 'C#2')]
    cursor = None
    seen = []
    for _ in range(3):
        window, cursor = select_window(items, 2, cursor)
        assert len(window) == 2
        seen.extend(p.key for p in window)
        items.reverse()
    assert seen == ['A#1', 'A#2', 'B#1', 'C#1', 'C#2', 'A#1']


def test_live_window_resumes_after_removed_key():
    items = [SimpleNamespace(key=k) for k in ('C#1', 'A#1', 'B#1')]
    window, cursor = select_window(items, 2, 'A#2')
    assert [p.key for p in window] == ['B#1', 'C#1']
    assert cursor == 'C#1'
    window, cursor = select_window(items, 8, cursor)
    assert [p.key for p in window] == ['A#1', 'B#1', 'C#1']
    assert cursor == 'C#1'


def test_live_window_empty_keeps_cursor():
    assert select_window([], 2, 'A#1') == ([], 'A#1')
    assert select_window([SimpleNamespace(key='B#1')], 0, 'A#1') == ([], 'A#1')


# Real observed public GitHub object identities, 2026-12-20 UTC.
# Local state inputs are negative/positive test cases, not production receipts.
def test_observed_external_merge_does_not_promote_task(tmp_path):
    head = "b2b08ca288c0c7439d676ddea260db2bb97a145d"
    merged_sha = "6f568c95f45aa96042837c326c0fe962d8ad5e09"
    pr = mk_pr(685, sha=head, state="closed", merged=True)
    pr.merge_commit_sha = merged_sha
    missions = {"%s#685" % REPO: mission(1, pr=685, historical=True)}
    rec, ledger, _ = make(tmp_path, [pr], missions)
    d = rec.run_cycle().decisions[0]
    assert d.merge_commit == merged_sha and d.merge_commit != head
    assert Reason.MERGE_EVIDENCE_MISSING in d.reasons
    assert not ledger.writes and not rec.merger.calls
    assert not ledger.missions[pr.key].status == "succeeded"
    assert rec.state["decided"][pr.key]["merge_commit"] == merged_sha
    pr.merge_commit_sha = ""
    d2 = rec.run_cycle().decisions[0]
    assert d2.merge_commit is None
    assert rec.state["decided"][pr.key]["merge_commit"] is None
    assert not ledger.writes


def test_merge_receipt_exact_public_object_identity():
    from tools.merge_master.merge_receipt import matching_receipt, prior_execution_matches
    head = "b2b08ca288c0c7439d676ddea260db2bb97a145d"
    merged_sha = "6f568c95f45aa96042837c326c0fe962d8ad5e09"
    other = "9a605119b8090b86671902330461c64ec7865899"
    ident = dict(head_sha=head, merge_sha=merged_sha, mission_id=1)
    receipt = dict(sha=head, merge_commit=merged_sha, mission_id=1)
    assert matching_receipt(receipt, **ident)
    for wrong in (head, other, ""):
        assert not matching_receipt(dict(receipt, merge_commit=wrong), **ident)
    assert not matching_receipt(dict(receipt, mission_id=2), **ident)
    assert not matching_receipt(dict(receipt, mission_id=True), **ident)
    assert not matching_receipt({}, **ident)
    assert not prior_execution_matches(dict(receipt, action="MERGE", reasons=["dry_run_eligible"]), **ident)
    assert not prior_execution_matches(dict(receipt, action="SKIP"), **ident)
    assert prior_execution_matches(dict(receipt, action="MERGE", reasons=[]), **ident)


@pytest.mark.parametrize("payload,expected", [
    ({"merged": True, "sha": "6f568c95f45aa96042837c326c0fe962d8ad5e09"}, True),
    ({"merged": True}, False),
    ({"merged": True, "sha": "deadbeef"}, False),
    ({"merged": True, "sha": "0" * 40}, False),
    ({"merged": "false", "sha": "6f568c95f45aa96042837c326c0fe962d8ad5e09"}, False),
    ({"merged": False, "sha": "6f568c95f45aa96042837c326c0fe962d8ad5e09"}, False),
    (["unexpected response"], False),
])
def test_live_http_merge_adapter_requires_execution_receipt(payload, expected):
    """Real loopback HTTP transport; no live GitHub mutation."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread
    from tools.merge_master.providers import GitHub, GitHubMerger

    requests = []
    head = "b2b08ca288c0c7439d676ddea260db2bb97a145d"

    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self):
            requests.append((self.path, json.loads(self.rfile.read(
                int(self.headers["Content-Length"])))))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode("utf-8"))

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            gh = GitHub(token="")
            gh.API = "http://127.0.0.1:%d" % server.server_port
            result = GitHubMerger(gh).merge("TensorPhysics", 685, head)
        finally:
            server.shutdown()
            thread.join(timeout=5)
    assert requests == [("/repos/%s/TensorPhysics/pulls/685/merge" % gh.OWNER,
                         {"sha": head, "merge_method": "merge"})]
    assert result["ok"] is expected
    assert result["merge_commit"] == (payload["sha"] if expected else None)
    if not expected:
        assert "unconfirmed" in result["message"]


def test_plan_observation_preserves_live_merge_receipt_across_restart(tmp_path):
    # Existing public object identities are used only as software test inputs.
    head = "b2b08ca288c0c7439d676ddea260db2bb97a145d"
    merge = "6f568c95f45aa96042837c326c0fe962d8ad5e09"
    pr = mk_pr(685, sha=head, state="closed", merged=True)
    pr.merge_commit_sha = merge
    missions = {pr.key: mission(1, pr=685, historical=True)}
    receipt = {"sha": head, "merge_commit": merge, "mission_id": 1,
               "action": ACTION_MERGE, "reasons": [], "attempts": 1}
    (tmp_path / "state.json").write_text(
        json.dumps({"decided": {pr.key: receipt}}), encoding="utf-8")
    plan, plan_ledger, _ = make(tmp_path, [pr], missions, dry_run=True)
    assert plan.run_cycle().decisions[0].action == ACTION_SKIP
    assert not plan_ledger.writes and not plan.merger.calls
    persisted = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert persisted["decided"][pr.key] == receipt
    assert persisted["planned_decided"][pr.key]["action"] == ACTION_SKIP
    # A new live process can still recover the exact interrupted writeback.
    live, ledger, _ = make(tmp_path, [pr], missions)
    result = live.run_cycle().decisions[0]
    assert Reason.MERGE_EVIDENCE_MISSING not in result.reasons
    assert len(ledger.writes) == 1 and not live.merger.calls
    assert ledger.writes[0]["sha"] == head


@pytest.mark.parametrize("change", [
    "none", "draft", "closed", "merged", "blocked", "head", "base",
    "target", "default", "base_repo", "branch_tip", "branch_error",
    "missing_sha", "identical_tree", "tree_error", "wrong_commit", "invalid_tree",
])
def test_checked_live_merge_rereads_pr_and_default_branch(change):
    """Actual loopback HTTP, including zero PUTs for stale evaluation."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread
    from tools.merge_master.model import PullRequest
    from tools.merge_master.providers import GitHub, GitHubMerger

    repo = "TensorPlatform"
    base = "435df9d3e6b9d404ddf71d454b9b3072e4df4695"
    head = "fffd131cc75845a933c7c5192eb78acb941d59a9"
    sha = "b" * 40
    full_name = GitHub.OWNER + "/" + repo
    root = "/repos/" + full_name
    meta = {"full_name": full_name, "default_branch": "main"}
    item = {"number": 1513, "state": "open", "draft": False, "merged": False,
            "mergeable": True, "mergeable_state": "clean",
            "head": {"sha": head}, "base": {"sha": base, "ref": "main",
            "repo": {"full_name": full_name}}}
    tip = {"name": "main", "commit": {"sha": base}}
    # R73 observed two distinct public commits with identical trees:
    # LBM #3635 base ce83f2a... and head cdcc013e..., both a5086a5...
    if change == "identical_tree":
        base = "ce83f2a747e25813f677c6a7e5986f6a84aaed57"
        head = "cdcc013e34bef5e504002f13cac7d4d48e53211c"
        item["base"]["sha"] = base
        item["head"]["sha"] = head
        tip["commit"]["sha"] = base
    base_tree = "a5086a5e6daf1ea4b1bfa167764aefbce8e587c6"
    head_tree = base_tree if change == "identical_tree" else "d" * 40
    if change == "draft":
        item["draft"] = True
    elif change == "closed":
        item["state"] = "closed"
    elif change == "merged":
        item["merged"] = True
    elif change == "blocked":
        item["mergeable_state"] = "blocked"
    elif change == "head":
        item["head"]["sha"] = sha
    elif change == "base":
        item["base"]["sha"] = sha
    elif change == "target":
        item["base"]["ref"] = "other"
    elif change == "default":
        meta["default_branch"] = "other"
    elif change == "base_repo":
        item["base"]["repo"]["full_name"] = "other/repo"
    elif change == "branch_tip":
        tip["commit"]["sha"] = sha
    pr = PullRequest(repo, 1513, head, base_ref="main",
                     base_sha="" if change == "missing_sha" else base)
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def respond(self, data, status=200):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode("utf-8"))

        def do_GET(self):
            requests.append(("GET", self.path))
            if self.path == root:
                self.respond(meta)
            elif self.path == root + "/pulls/1513":
                self.respond(item)
            elif self.path == root + "/git/commits/" + base:
                self.respond({"sha": base, "tree": {"sha": base_tree}})
            elif self.path == root + "/git/commits/" + head:
                self.respond({"sha": base if change == "wrong_commit" else head,
                              "tree": {"sha": "0" * 40 if change == "invalid_tree" else head_tree}},
                             503 if change == "tree_error" else 200)
            elif self.path == root + "/branches/main":
                self.respond(tip, 503 if change == "branch_error" else 200)
            else:
                self.respond({}, 404)

        def do_PUT(self):
            requests.append(("PUT", self.path, json.loads(self.rfile.read(
                int(self.headers["Content-Length"])))))
            self.respond({"merged": True, "sha": sha})

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            gh = GitHub(token="")
            gh.API = "http://127.0.0.1:%d" % server.server_port
            result = GitHubMerger(gh).merge_checked(pr)
        finally:
            server.shutdown()
            thread.join(timeout=5)
    if change == "none":
        assert result["ok"] and result["merge_commit"] == sha
        assert requests == [
            ("GET", root), ("GET", root + "/pulls/1513"),
            ("GET", root + "/git/commits/" + base),
            ("GET", root + "/git/commits/" + head),
            ("GET", root + "/branches/main"),
            ("PUT", root + "/pulls/1513/merge", {"sha": head, "merge_method": "merge"}),
        ]
    else:
        assert not result["ok"] and result["merge_commit"] is None
        assert not any(req[0] == "PUT" for req in requests)
        assert "preflight" in result["message"]


@pytest.mark.parametrize("names,expected_missing", [
    (["pytest main", "common"], ["repo suite"]),
    (["pytest main", "repo suite"], ["common"]),
    (["pytest main", "common", "other suite"], ["repo suite"]),
    (["pytest main", "common", "repo suite"], []),
])
def test_reconciler_enforces_repository_jobs_and_global_jobs(tmp_path, names, expected_missing):
    # Exercise the actual Reconciler, not just GateSuite.evaluate. The plan
    # never calls the remote merge endpoint; checks are isolated test inputs.
    pr = mk_pr(101)
    checks = [{"name": name, "status": "completed", "conclusion": "success",
               "head_sha": pr.head_sha} for name in names]
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: mission(9001, pr=101)},
                          checks={(REPO, pr.head_sha): checks}, dry_run=True)
    rec.gates = G.GateSuite(required_checks=["common"],
                            required_checks_by_repo={REPO: ["repo suite"],
                                                     "OtherRepo": ["other suite"]})
    decision = rec.reconcile_pr(pr)
    quality = next(g for g in decision.gates if g.gate == G.G2)
    assert quality.evidence["missing_required"] == expected_missing
    assert quality.ok == (not expected_missing)
    assert decision.action == (ACTION_LEAVE if expected_missing else ACTION_MERGE)
    assert not ledger.writes


@pytest.mark.parametrize("decider", ["", "  ", None])
def test_report_only_record_never_reaches_merge(tmp_path, decider):
    pr = mk_pr(1102)
    record = mission(11002, pr=1102, decided_by=decider)
    record.report_id = 4242
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: record})
    decision = rec.reconcile_pr(pr)
    assert decision.action == ACTION_LEAVE
    assert Reason.ACCEPTANCE_MISSING in decision.reasons
    assert not rec.merger.calls
    assert not ledger.writes


@pytest.mark.parametrize("status,accepted,decider", [
    ("revoked", True, "eco_admin"),
    ("reopened", True, "eco_admin"),
    ("suspended", True, "eco_admin"),
    ("awaiting_acceptance", True, "eco_admin"),
    ("awaiting_pr_merge", False, "eco_admin"),
    ("awaiting_pr_merge", True, " "),
])
@pytest.mark.parametrize("pending_only", [False, True])
def test_recovery_holds_invalidated_acceptance(tmp_path, status, accepted, decider,
                                               pending_only):
    # A previous local execution receipt does not authorize a withdrawn task.
    pr = mk_pr(890, sha="a" * 40, state="closed", merged=True)
    pr.merge_commit_sha = "b" * 40
    m = mission(9890, pr=890, status=status, accepted=accepted,
                decided_by=decider, historical=True)
    missions = {pr.key: m}
    receipt = {"sha": pr.head_sha, "merge_commit": pr.merge_commit_sha,
               "mission_id": m.mission_id}
    state = ({"writeback_pending": {pr.key: receipt}} if pending_only else
             {"decided": {pr.key: dict(receipt, action=ACTION_MERGE, reasons=[])}})
    (tmp_path / "state.json").write_text(json.dumps(state), encoding="utf-8")
    rec, ledger, _ = make(tmp_path, [pr], missions)
    held = rec.run_cycle().decisions[0]
    assert held.action == ACTION_SKIP and held.merge_commit == pr.merge_commit_sha
    assert Reason.ACCEPTANCE_MISSING in held.reasons
    assert not ledger.writes and not rec.merger.calls
    saved = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    kept = saved["writeback_pending"][pr.key]
    assert all(kept[k] == v for k, v in receipt.items())
    # Another cycle while revoked may not mutate the task either.
    assert Reason.ACCEPTANCE_MISSING in rec.run_cycle().decisions[0].reasons
    assert not ledger.writes
    # This is a software regression input, not a real approval or merge.
    m.status, m.accepted, m.decided_by = "awaiting_pr_merge", True, "eco_admin"
    restarted, _, _ = make(tmp_path, [pr], missions, ledger=ledger)
    recovered = restarted.run_cycle().decisions[0]
    assert recovered.action == ACTION_SKIP
    assert Reason.ACCEPTANCE_MISSING not in recovered.reasons
    assert len(ledger.writes) == 1 and not restarted.merger.calls
    assert pr.key not in restarted.state["writeback_pending"]


@pytest.mark.parametrize("change", ["failure", "queued", "cancelled", "missing",
                                    "required_missing", "wrong_head", "green"])
def test_execute_rechecks_current_head_ci_after_initial_green(tmp_path, change):
    pr = mk_pr(1101)
    rec, ledger, audit = make(tmp_path, [pr], {pr.key: mission(9901, pr=pr.number)})
    rec.gates = G.GateSuite(required_checks=["backend suite", "pytest main"])
    initial = green_checks(pr.head_sha)
    current = [dict(c) for c in initial]
    if change == "failure":
        current[0]["conclusion"] = "failure"
    elif change == "queued":
        current[0].update(status="queued", conclusion=None)
    elif change == "cancelled":
        current[0]["conclusion"] = "cancelled"
    elif change == "missing":
        current = []
    elif change == "required_missing":
        current = current[1:]
    elif change == "wrong_head":
        current[0]["head_sha"] = "another-head"
    reads = []

    def snapshots(repo, sha):
        assert (repo, sha) == (pr.repo, pr.head_sha)
        reads.append(sha)
        return initial if len(reads) == 1 else current

    rec.checks.for_sha = snapshots
    decision = rec.reconcile_pr(pr)
    assert reads == [pr.head_sha, pr.head_sha]
    assert verify(str(tmp_path / "audit.jsonl"))["ok"] is True
    events = [json.loads(line) for line in
              (tmp_path / "audit.jsonl").read_text().splitlines()]
    assert any(e.get("kind") == "pre_merge_ci_recheck" for e in events)
    if change == "green":
        assert decision.action == ACTION_MERGE
        assert len(rec.merger.calls) == len(ledger.writes) == 1
    else:
        assert decision.action == ACTION_LEAVE
        assert not rec.merger.calls and not ledger.writes
        assert any(o.gate == G.G2 and not o.ok for o in decision.gates)


@pytest.mark.parametrize("field,value,expected", [
    ("repo", "TensorPhysics", False),
    ("repo", "", False),
    ("repo", None, False),
    ("pr_number", 43, False),
    ("pr_number", None, False),
    ("pr_number", "42", False),
    ("pr_number", True, False),
    ("accepted", "false", False),
    ("accepted", 1, False),
    ("mission_id", -1, False),
    ("mission_id", True, False),
    ("mission_id", "42", False),
    ("repo", "tensorplatform", True),
    ("repo", "TensorPlatform", True),
    ("accepted", False, False),
    ("status", "revoked", False),
    ("decided_by", " ", False),
])
def test_g1_link_identity(field, value, expected):
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a"*40,
                     base_sha="b"*40)
    record = MissionRecord(mission_id=100, status="awaiting_pr_merge", accepted=True,
                           decided_by="independent-review", repo=pr.repo, pr_number=pr.number,
                           evidence_head_commit="a"*40, evidence_base_commit="b"*40)
    setattr(record, field, value)
    result = G.gate_acceptance(record, pr=pr)
    assert result.ok is expected
    if not expected:
        assert result.evidence["reason"] in (Reason.ACCEPTANCE_MISSING, Reason.NO_MISSION)


@pytest.mark.parametrize("raw", [b'{"writeback_pending":', b'null', b'[]', b'42'])
def test_damaged_durable_state_is_not_fresh_state(tmp_path, raw):
    path = tmp_path / "state.json"
    path.write_bytes(raw)
    rec = Reconciler.__new__(Reconciler)
    rec.state_path = str(path)
    with pytest.raises(ValueError):
        rec._load_state()
    assert path.read_bytes() == raw


def test_missing_state_is_fresh_but_valid_receipt_is_preserved(tmp_path):
    path = tmp_path / "state.json"
    rec = Reconciler.__new__(Reconciler)
    rec.state_path = str(path)
    assert rec._load_state() == {}
    receipt = {"writeback_pending": {"TensorPlatform#1": {"sha": "a" * 40}},
               "live_window_cursor_execute": "TensorPlatform#1"}
    raw = json.dumps(receipt).encode("utf-8")
    path.write_bytes(raw)
    assert rec._load_state() == receipt
    assert path.read_bytes() == raw


@pytest.mark.parametrize("name,required", [(123, ("123",)), (None, ("None",)), (True, ("True",)), ("", ()), ("   ", ()), ([], ()), ({}, ())])
def test_invalid_check_name_is_not_merge_evidence(name, required):
    result = G.gate_quality([{"id": 1, "name": name, "head_sha": "a"*40,
                              "status": "completed", "conclusion": "success"}],
                            head_sha="a"*40, required_checks=required)
    assert not result.ok


@pytest.mark.parametrize("name,required,conclusion,ok", [("123", ("123",), "success", True), ("tests", ("tests",), "success", True), ("tests", ("tests",), "failure", False), ("tests", ("tests",), "skipped", False), ("tests", ("other",), "success", False)])
def test_valid_check_names_preserve_policy(name, required, conclusion, ok):
    result = G.gate_quality([{"id": 1, "name": name, "head_sha": "a"*40,
                              "status": "completed", "conclusion": conclusion}],
                            head_sha="a"*40, required_checks=required)
    assert result.ok is ok


@pytest.mark.parametrize("draft_fields,expected", [
    ({"draft": False}, True),
    ({"draft": True}, False),
    ({}, False),
    ({"draft": None}, False),
    ({"draft": "false"}, False),
    ({"draft": 0}, False),
])
def test_live_queue_draft_evidence_cannot_inherit_clean_oracle(draft_fields, expected):
    from tools.merge_master.providers import GitHubQueue
    from tools.merge_master.model import github_mergeable_state

    data = {"number": 42, "state": "open", "mergeable": True,
            "mergeable_state": "clean", "head": {"sha": "a" * 40},
            "base": {"sha": "b" * 40, "ref": "main"}, **draft_fields}
    # Exercise the actual pure decoder and queue parser, without network mocks.
    pr = GitHubQueue(None, [REPO])._mk(REPO, data)
    assert pr.mergeable_state == github_mergeable_state(data)
    assert G.gate_conflict(pr).ok is expected


@pytest.mark.parametrize("state", ["", "unknown", "pending", "OPEN"])
def test_non_open_pr_state_cannot_inherit_clean_oracle(state):
    pr = mk_pr(42, state=state)
    assert not G.gate_conflict(pr).ok


def test_live_queue_missing_state_is_not_open():
    from tools.merge_master.providers import GitHubQueue
    data = {"number": 42, "draft": False, "mergeable": True,
            "mergeable_state": "clean", "head": {"sha": "a" * 40},
            "base": {"sha": "b" * 40, "ref": "main"}}
    pr = GitHubQueue(None, [REPO])._mk(REPO, data)
    assert not G.gate_conflict(pr).ok


@pytest.mark.parametrize("repo,expected", [
    ("cxs503/TensorPlatform", ("common", "contract", "merge master")),
    ("CXS503/TENSORPLATFORM", ("common", "contract", "merge master")),
    ("cxs503/tensorplatform", ("common", "contract", "merge master")),
    ("cxs503/TensorLBM", ("common", "numerics")),
    ("CXS503/tensorlbm", ("common", "numerics")),
    ("cxs503/TensorFEM", ("common",)),
])
def test_required_checks_repository_case_aliases(repo, expected):
    suite = G.GateSuite(required_checks=["common"], required_checks_by_repo={
        "cxs503/TensorPlatform": ["contract", "common"],
        "CXS503/TENSORPLATFORM": ["merge master"],
        "cxs503/TensorLBM": ["numerics"],
    })
    assert suite.required_checks_for(repo) == expected
    checks = [{"name": "common", "status": "completed",
               "conclusion": "success", "head_sha": "a" * 40}]
    verdict = G.gate_quality(checks, head_sha="a" * 40,
                             required_checks=suite.required_checks_for(repo))
    assert verdict.ok == (expected == ("common",))
