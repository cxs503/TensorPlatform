"""对账引擎：把「PR 状态」重新推导成「合并 / 留因」，并落审计 + 回写任务状态。

三条硬约束（任务书基因：owner 渐退令）：
  1. **不依赖任何会话**：状态全在磁盘（决策账本 + 审计链），进程随时可被
     重启/换机；崩溃点在「合并成功、状态未落」时，下轮由 PR 的 ``merged``
     事实走幂等回写，不会重复合并。
  2. **预算内动作**：每轮有合并数与变更调用上限；超限的 PR 不丢，留在队列里
     附「budget_exhausted」，下轮继续——治理动作永不无界。
  3. **可回滚**：每次合并同时写一条 ``rollback`` 规格（revert -m 1 <merge
     commit> + 验证门），人/机制都能照单执行。
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from . import gates as G
from .audit import AuditLog, now_iso
from .acceptance_refresh import refresh_acceptance
from .ledger_coverage import LedgerScanIncomplete
from .state_json import load_state_json
from .cycle_window import select_window
from .merge_receipt import matching_receipt, prior_execution_matches
from .model import (ACTION_LEAVE, ACTION_MERGE, ACTION_SKIP, Decision,
                    MissionRecord, PullRequest, Reason)

DEFAULT_REPOS = ("TensorPlatform",)
SOLVER_REPOS = ("TensorSPH", "TensorDG", "TensorCAD", "TensorFEM",
                "TensorBEM", "TensorFVM", "TensorDEM", "TensorLBM")
ALL_REPOS = DEFAULT_REPOS + SOLVER_REPOS
REASON_ZH = {
    Reason.NO_MISSION: "任务系统无验收记录",
    Reason.ACCEPTANCE_MISSING: "验收未通过/记录不完整",
    Reason.QUALITY_RED: "当前提交质量检查未通过",
    Reason.QUALITY_MISSING: "缺质量证据",
    Reason.BOUNDARY_FAIL: "边界门判越界",
    Reason.BOUNDARY_ERROR: "边界门故障（保守判拒）",
    Reason.TESTS_MISSING: "无测试证据",
    Reason.CONFLICT: "存在冲突/合并性未定",
    Reason.PR_CLOSED: "PR 已关闭未合并",
    Reason.ALREADY_MERGED: "已合并（幂等）",
    Reason.ALREADY_DECIDED: "同 head SHA 已处理",
    Reason.BUDGET: "本轮治理预算用尽",
    Reason.MERGE_FAILED: "合并动作失败",
    Reason.MERGE_EVIDENCE_MISSING: "外部合并缺本地执行凭证，独立复核待完成",
    Reason.WRITEBACK_FAILED: "任务状态回写失败",
    Reason.DRY_RUN: "plan 模式（判据全绿，未执行合并）",
}


@dataclass
class Budget:
    max_merges: int = 3          # 每轮最多合并几个 PR
    max_mutations: int = 8       # 每轮最多多少个变更型外部调用（merge+回写）
    max_prs: int = 60            # 每轮最多清算多少张 PR
    note: str = "治理预算"

    def as_dict(self) -> Dict[str, Any]:
        return {"max_merges": self.max_merges,
                "max_mutations": self.max_mutations,
                "max_prs": self.max_prs}


@dataclass
class CycleReport:
    cycle: int
    generated_at: str
    dry_run: bool
    decisions: List[Decision] = field(default_factory=list)
    budget: Dict[str, Any] = field(default_factory=dict)
    audit: Dict[str, Any] = field(default_factory=dict)
    queue_path: str = ""

    def counts(self) -> Dict[str, int]:
        c = {"total": len(self.decisions), "merged": 0, "left": 0,
             "skipped": 0, "planned": 0}
        for d in self.decisions:
            if d.action == ACTION_MERGE:
                c["planned" if self.dry_run or Reason.DRY_RUN in d.reasons
                  else "merged"] += 1
            elif d.action == ACTION_LEAVE:
                c["left"] += 1
            else:
                c["skipped"] += 1
        return c

    def leaves(self) -> List[Decision]:
        return [d for d in self.decisions if d.action == ACTION_LEAVE]

    def merges(self) -> List[Decision]:
        return [d for d in self.decisions if d.action == ACTION_MERGE
                and not self.dry_run and Reason.DRY_RUN not in d.reasons]

    def plans(self) -> List[Decision]:
        return [d for d in self.decisions if d.action == ACTION_MERGE
                and (self.dry_run or Reason.DRY_RUN in d.reasons)]

    def to_json(self) -> Dict[str, Any]:
        return {
            "schema": "tp.merge_master.cycle/v1",
            "cycle": self.cycle,
            "generated_at": self.generated_at,
            "dry_run": self.dry_run,
            "counts": self.counts(),
            "budget": self.budget,
            "audit": self.audit,
            "queue_path": self.queue_path,
            "decisions": [d.to_json() for d in self.decisions],
        }


def build_rollback(pr: PullRequest, merge_commit: str,
                   owner: str = "cxs503") -> Dict[str, Any]:
    """回滚规格：可被任何执行器照单执行（命令 + 验证门 + 状态修复）。"""
    return {
        "kind": "revert_merge",
        "repo": pr.repo,
        "pr": pr.number,
        "merge_commit": merge_commit,
        "base_ref": pr.base_ref or "main",
        "steps": [
            "git clone https://github.com/%s/%s.git" % (owner, pr.repo),
            "git checkout %s" % (pr.base_ref or "main"),
            "git revert -m 1 %s" % merge_commit,
            "git push origin %s" % (pr.base_ref or "main"),
        ],
        "verify": {
            "pytest": "python3 -m pytest tests/test_merge_master.py -q",
            "mission_state": "pr-gate(open) → awaiting_pr_merge",
        },
        "created_at": now_iso(),
    }


class Reconciler:
    def __init__(self, *, queue, ledger, checks, diffs, merger, audit,
                 state_path: str, gates: Optional[G.GateSuite] = None,
                 budget: Optional[Budget] = None, dry_run: bool = True,
                 method: str = "merge", max_diff_chars: int = 2_000_000):
        self.queue = queue
        self.ledger = ledger
        self.checks = checks
        self.diffs = diffs
        self.merger = merger
        self.audit: AuditLog = audit
        self.state_path = state_path
        self.gates = gates or G.GateSuite()
        self.budget = budget or Budget()
        self.dry_run = dry_run
        self.method = method
        self.max_diff_chars = max_diff_chars
        self.state = self._load_state()

    # ------------------------------------------------------------------ 状态
    def _load_state(self) -> Dict[str, Any]:
        if not self.state_path or not os.path.lexists(self.state_path):
            return {}
        # A damaged durable receipt is not equivalent to a first startup.
        # Refuse before any cycle can replace the original state or merge.
        with open(self.state_path, "r", encoding="utf-8") as fh:
            return load_state_json(fh)

    def _save_state(self) -> None:
        if not self.state_path:
            return
        d = os.path.dirname(self.state_path)
        if d:
            os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d or ".", prefix=".mm-state-")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh, ensure_ascii=False, indent=1,
                      sort_keys=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.state_path)

    # ------------------------------------------------------------------ 单张
    def _diff_text(self, pr: PullRequest) -> Optional[str]:
        txt = self.diffs.diff_for_pr(pr) if self.diffs else None
        # The boundary gate must see the entire diff or reject the PR.
        # A prefix may hide changes beyond the scan budget.
        if txt is None or len(txt) > self.max_diff_chars:
            return None
        return txt

    def evaluate(self, pr: PullRequest,
                 mission: Optional[MissionRecord] = None) -> List[G.GateOutcome]:
        """判据链（懒取 diff：前三条不全绿就不花 API 预算拿 diff）。"""
        mission = mission if mission is not None else \
            self.ledger.find(pr.repo, pr.number)
        checks = self.checks.for_sha(pr.repo, pr.head_sha) \
            if (self.checks and pr.head_sha) else []
        baseline = self.checks.main_failing(pr.repo) if self.checks else []
        outs = [G.gate_acceptance(mission, pr=pr),
                G.gate_quality(checks, baseline, head_sha=pr.head_sha,
                               required_checks=self.gates.required_checks_for(pr.repo)),
                G.gate_tests(mission, checks,
                             min_passed=self.gates.min_tests_passed,
                             head_sha=pr.head_sha),
                G.gate_conflict(pr)]
        if pr.state == "open" and not pr.merged and all(o.ok for o in outs) \
                and G.G5 not in self.gates.disabled:
            outs.append(G.gate_boundary(
                self._diff_text(pr),
                lexicon_path=self.gates.lexicon_path,
                repo_root=self.gates.repo_root))
        if self.gates.disabled:
            outs = [o for o in outs if o.gate not in self.gates.disabled]
        return outs

    def reconcile_pr(self, pr: PullRequest) -> Decision:
        d = Decision(pr=pr, action=ACTION_LEAVE, decided_at=now_iso())
        key = pr.key
        prev = (self.state.get("decided") or {}).get(key) or {}

        mission = self.ledger.find(pr.repo, pr.number) if self.ledger else None
        d.mission_id = mission.mission_id if mission else None
        d.mission_status = mission.status if mission else ""
        acceptance_snapshot = mission.to_json() if mission is not None else None

        # 1) An external merge is a GitHub fact, not an acceptance receipt.
        # Retry only the same locally executed merge; never substitute the PR head
        # for the actual merge object or promote an unknown external merge.
        if pr.merged:
            d.action = ACTION_SKIP
            d.reasons = [Reason.ALREADY_MERGED]
            d.detail = "PR 已合并，无需再并"
            d.merge_commit = pr.merge_commit_sha or None
            ident = {"head_sha": pr.head_sha, "merge_sha": d.merge_commit,
                     "mission_id": d.mission_id}
            pending = (self.state.get("writeback_pending") or {}).get(key)
            observed = (self.state.get("observed_merge_receipts") or {}).get(key)
            retry = (prior_execution_matches(prev, **ident)
                     or matching_receipt(pending, **ident))
            if retry:
                # A merge receipt proves a GitHub action, not continuing authority
                # to mutate a task whose acceptance may have been withdrawn.
                acceptance = G.gate_acceptance(mission, pr=pr)
                if not acceptance.ok:
                    d.gates = [acceptance]
                    d.reasons.append(Reason.ACCEPTANCE_MISSING)
                    d.detail += "；当前验收已失效，保留执行凭证，暂停任务回写"
                    if not self.dry_run and not matching_receipt(pending, **ident):
                        # _remember replaces the prior MERGE decision with SKIP.
                        # Preserve its exact receipt for a later retry.
                        self.state.setdefault("writeback_pending", {})[key] = {
                            "mission_id": d.mission_id, "repo": pr.repo,
                            "pr": pr.number, "sha": pr.head_sha,
                            "merge_commit": d.merge_commit,
                            "at": now_iso(), "error": "acceptance_invalidated",
                        }
                else:
                    self._writeback(d, mission, note="reconcile: local execution receipt; merge_sha="
                                                    + d.merge_commit)
                    if not self.dry_run:
                        self.state.setdefault("observed_merge_receipts", {})[key] = {
                            "sha": pr.head_sha, "merge_commit": d.merge_commit,
                            "mission_id": d.mission_id,
                        }
            elif not matching_receipt(observed, **ident):
                d.reasons.append(Reason.MERGE_EVIDENCE_MISSING)
                d.detail += "；外部合并或历史执行凭证未核实，不回写任务成功"
                # A temporary mission lookup failure or inconsistent merge
                # observation must not erase a valid same-head local receipt.
                # Keep its original mission/merge identity, without treating
                # the current observation as acceptance or writing it back.
                if not self.dry_run and prior_execution_matches(
                        prev, head_sha=pr.head_sha,
                        merge_sha=prev.get("merge_commit"),
                        mission_id=prev.get("mission_id")):
                    self._remember_receipt_retry(d)
                    return self._finish(d)
            self._remember(d, prev)
            return self._finish(d)

        # 2) 幂等：同 head SHA 已判过并执行过 → 不再动远端
        # A plan records MERGE as a recommendation, not as a remote mutation.
        if (prev.get("action") == ACTION_MERGE and prev.get("sha") == pr.head_sha
                and not self.dry_run and prev.get("merge_commit")
                and Reason.DRY_RUN not in (prev.get("reasons") or [])):
            # Keep the original execution record across repeated stale open
            # observations. Replacing MERGE with SKIP would make a third cycle
            # eligible to execute again, and a changed mission cannot inherit it.
            same_identity = prior_execution_matches(
                prev, head_sha=pr.head_sha, merge_sha=prev.get("merge_commit"),
                mission_id=d.mission_id)
            if self.gates.disabled:
                # Refuse execution without replacing the durable receipt.
                d.reasons = [Reason.QUALITY_MISSING]
                d.detail = "execution refused: disabled gates: " + ",".join(sorted(self.gates.disabled))
            elif same_identity:
                d.action = ACTION_SKIP
                d.reasons = [Reason.ALREADY_DECIDED]
                d.detail = "同 head SHA 已执行；等待 GitHub 合并事实"
                d.merge_commit = prev.get("merge_commit")
            else:
                d.reasons = [Reason.MERGE_EVIDENCE_MISSING]
                d.detail = "历史执行凭证与当前任务不一致；等待独立复核"
            self._remember_receipt_retry(d)
            return self._finish(d)

        # Execution cannot inherit ablation settings from a plan or direct caller.
        if not self.dry_run and self.gates.disabled:
            d.reasons = [Reason.QUALITY_MISSING]
            d.detail = "execution refused: disabled gates: " + ",".join(sorted(self.gates.disabled))
            self._remember(d, prev)
            return self._finish(d)

        # 3) 判据
        outcomes = self.evaluate(pr, mission)
        d.gates = outcomes
        reasons = G.GateSuite.reasons(outcomes)
        if reasons:
            d.reasons = reasons
            d.detail = "；".join("%s: %s" % (o.gate, o.detail)
                                for o in outcomes if not o.ok)
            self._remember(d, prev)
            return self._finish(d)

        # 4) 预算闸门
        used = self.state.setdefault("__cycle__", {})
        merges = int(used.get("merges", 0))
        mutations = int(used.get("mutations", 0))
        if merges >= self.budget.max_merges or \
                mutations + 2 > self.budget.max_mutations:
            d.reasons = [Reason.BUDGET]
            d.detail = "本轮预算已用尽（merges=%d mutations=%d）" % (
                merges, mutations)
            self._remember(d, prev)
            return self._finish(d)

        # 5) plan 模式：判据全绿但不执行（治理动作只在 --execute 下发生）
        if self.dry_run:
            d.action = ACTION_MERGE
            d.detail = "判据全绿（plan 模式未执行合并）"
            d.reasons = [Reason.DRY_RUN]
            self._remember(d, prev)
            return self._finish(d)

        # 6) 执行合并
        # A rerun can invalidate green evidence without changing the head SHA.
        # Refresh both CI gates after the boundary scan and before the merge
        # adapter's independent PR/default-branch identity preflight.
        current_checks = self.checks.for_sha(pr.repo, pr.head_sha) \
            if (self.checks and pr.head_sha) else []
        current_quality = G.gate_quality(
            current_checks, self.checks.main_failing(pr.repo) if self.checks else [],
            head_sha=pr.head_sha,
            required_checks=self.gates.required_checks_for(pr.repo))
        current_acceptance, current_mission = refresh_acceptance(
            self.ledger, pr, acceptance_snapshot)
        refreshed = [
            current_acceptance,
            current_quality,
            G.gate_tests(current_mission, current_checks,
                         min_passed=self.gates.min_tests_passed, head_sha=pr.head_sha),
        ]
        by_gate = {o.gate: o for o in refreshed}
        self.audit.append("pre_merge_ci_recheck", {
            "pr": pr.key, "sha": pr.head_sha, "base_sha": pr.base_sha,
            "initial": [o.to_json() for o in outcomes if o.gate in by_gate],
            "current": [o.to_json() for o in refreshed]})
        outcomes = [by_gate.get(o.gate, o) for o in outcomes]
        d.gates = outcomes
        if not all(o.ok for o in refreshed):
            d.reasons = G.GateSuite.reasons(refreshed)
            d.detail = "merge preflight CI: " + "；".join(
                "%s: %s" % (o.gate, o.detail) for o in refreshed if not o.ok)
            self._remember(d, prev)
            return self._finish(d)

        mission = current_mission
        res = self.merger.merge_checked(pr, self.method) or {}
        if not res.get("ok"):
            d.reasons = [Reason.MERGE_FAILED]
            d.detail = "merge API: status=%s %s" % (
                res.get("status"), (res.get("message") or "")[:160])
            used["mutations"] = mutations + 1
            self._remember(d, prev)
            return self._finish(d)
        d.action = ACTION_MERGE
        d.merge_commit = res.get("merge_commit") or ""
        d.detail = "已合并（%s）" % self.method
        d.rollback = build_rollback(pr, d.merge_commit or pr.head_sha)
        used["merges"] = merges + 1
        used["mutations"] = mutations + 2
        self._remember(d, prev)
        self.audit.append("merge", {
            "pr": pr.key, "sha": pr.head_sha,
            "merge_commit": d.merge_commit, "rollback": d.rollback,
            "gates": [o.to_json() for o in outcomes]})
        self._writeback(d, mission, note="auto-merge via merge_master: "
                                        "gates G1-G4+boundary PASS")
        return self._finish(d)

    # ---------------------------------------------------------------- 回写
    def _writeback(self, d: Decision, mission: Optional[MissionRecord],
                   note: str) -> None:
        if not mission or not mission.mission_id:
            d.reasons = list(d.reasons) + [Reason.NO_MISSION]
            d.detail += "；无任务记录无法回写"
            self.audit.append("writeback_skipped",
                              {"pr": d.pr.key, "reason": Reason.NO_MISSION})
            return
        if self.dry_run:
            return
        # The merge already happened. A transport/decoding exception during
        # task writeback must not turn that real merge into a failed merge
        # decision or lose the durable retry receipt.
        # A successful GitHub merge is not continuing authorization to
        # mark a mission succeeded. Re-read acceptance again before the
        # task-system POST, including retries of a durable merge receipt.
        acceptance, current = refresh_acceptance(self.ledger, d.pr, mission.to_json())
        self.audit.append("pre_writeback_acceptance_recheck", {
            "pr": d.pr.key, "sha": d.pr.head_sha, "merge_commit": d.merge_commit,
            "mission_id": mission.mission_id, "gate": acceptance.to_json()})
        if not acceptance.ok:
            if Reason.ACCEPTANCE_MISSING not in d.reasons:
                d.reasons.append(Reason.ACCEPTANCE_MISSING)
            res = {"ok": False, "status": None, "error": "acceptance_invalidated"}
        else:
            try:
                res = self.ledger.writeback(current.mission_id, "merged", d.pr.repo,
                                           d.pr.number, d.pr.head_sha, note)
            except Exception:
                # Do not persist exception text: it may contain credentials.
                res = {"ok": False, "status": None, "error": "writeback_exception"}
        if not isinstance(res, dict):
            res = {"ok": False, "status": None, "error": "invalid_writeback_response"}
        d.mission_status = str(res.get("mission_status") or d.mission_status)
        if res.get("ok") is True:
            self.audit.append("writeback", {
                "pr": d.pr.key, "mission_id": mission.mission_id,
                "state": "merged", "status": d.mission_status})
            self.state.setdefault("writeback_pending", {}).pop(d.pr.key, None)
        else:
            d.reasons = list(d.reasons) + [Reason.WRITEBACK_FAILED]
            d.detail += "；回写失败(status=%s)" % res.get("status")
            self.state.setdefault("writeback_pending", {})[d.pr.key] = {
                "mission_id": mission.mission_id, "repo": d.pr.repo,
                "pr": d.pr.number, "sha": d.pr.head_sha,
                "merge_commit": d.merge_commit,
                "at": now_iso(), "error": str(res.get("error"))[:200]}
            self.audit.append("writeback_failed", {
                "pr": d.pr.key, "mission_id": mission.mission_id,
                "status": res.get("status"),
                "error": str(res.get("error"))[:200]})
            self._save_state()

    # ---------------------------------------------------------------- 记账
    def _remember_receipt_retry(self, d: Decision) -> None:
        """Record a retry without overwriting the local execution receipt."""
        queue = self.state.setdefault("queue", {})
        key = d.pr.key
        previous = queue.get(key) or {}
        queue[key] = {"reasons": d.reasons, "at": d.decided_at,
                      "detail": d.detail[:300], "sha": d.pr.head_sha,
                      "attempts": int(previous.get("attempts", 0)) + 1}
        self._save_state()

    def _remember(self, d: Decision, prev: Dict[str, Any]) -> None:
        # Planning must not replace a durable execution receipt. In particular,
        # observing a merged PR during a plan must not destroy the evidence
        # needed by the next live cycle to recover an interrupted writeback.
        decided = self.state.setdefault(
            "planned_decided" if self.dry_run else "decided", {})
        if self.dry_run:
            prev = decided.get(d.pr.key) or {}
        attempts = int(prev.get("attempts", 0)) + 1
        decided[d.pr.key] = {
            "sha": d.pr.head_sha, "action": d.action, "reasons": d.reasons,
            "at": d.decided_at, "attempts": attempts,
            # Never relabel an old merge object as a receipt for a new
            # head or mission. Durable pending receipts have their own ledger.
            "merge_commit": (d.merge_commit if d.pr.merged else
                             d.merge_commit or (prev.get("merge_commit")
                                 if prev.get("sha") == d.pr.head_sha
                                 and prev.get("mission_id") == d.mission_id else None)),
            "mission_id": d.mission_id,
        }
        q = self.state.setdefault("planned_queue" if self.dry_run else "queue", {})
        if d.action == ACTION_MERGE and not self.dry_run:
            q.pop(d.pr.key, None)
        elif d.action == ACTION_LEAVE or d.reasons:
            q[d.pr.key] = {"reasons": d.reasons, "at": d.decided_at,
                           "detail": d.detail[:300], "sha": d.pr.head_sha,
                           "attempts": attempts}
        self._save_state()

    def _finish(self, d: Decision) -> Decision:
        self.audit.append("decision", d.to_json())
        return d

    # ------------------------------------------------------------------ 轮
    def run_cycle(self, prs: Optional[Sequence[PullRequest]] = None,
                  limit: Optional[int] = None) -> CycleReport:
        self.state["__cycle__"] = {"merges": 0, "mutations": 0}
        cycle = int(self.state.get("cycles", 0)) + 1
        self.state["cycles"] = cycle
        self._save_state()
        self.audit.append("cycle_start", {
            "cycle": cycle, "dry_run": self.dry_run,
            "budget": self.budget.as_dict(),
            "boundary_lexicon": G.lexicon_digest(self.gates.lexicon_path)})

        items = list(prs if prs is not None else self.queue.list_awaiting())
        discovery_errors = (dict(getattr(self.queue, "discovery_errors", {}))
                            if prs is None else {})
        if discovery_errors:
            self.audit.append("queue_discovery_errors", {
                "cycle": cycle, "errors": discovery_errors})
        cap = min(limit or self.budget.max_prs, self.budget.max_prs)
        rep = CycleReport(cycle=cycle, generated_at=now_iso(),
                          dry_run=self.dry_run, budget=self.budget.as_dict())
        # Explicit snapshots retain caller order and cannot move live cursors.
        # Plans and actual execution have independent scheduling state.
        cursor_key = "live_window_cursor_plan" if self.dry_run else "live_window_cursor_execute"
        if prs is None:
            window, next_cursor = select_window(items, cap, self.state.get(cursor_key))
        else:
            window, next_cursor = items[:cap], None
        reconciliation_error_count = 0
        for pr in window:
            try:
                rep.decisions.append(self.reconcile_pr(pr))
            except Exception as exc:  # 单张异常不得中断整轮
                reconciliation_error_count += 1
                # External exception bodies may include credentials or private
                # data. Keep a stable recheck reason, not the raw exception.
                incomplete = isinstance(exc, LedgerScanIncomplete)
                code = "mission_ledger_scan_incomplete" if incomplete else "reconcile_failed"
                d = Decision(pr=pr, action=ACTION_LEAVE,
                             reasons=[Reason.ACCEPTANCE_MISSING if incomplete else Reason.MERGE_FAILED],
                             detail="engine error: " + code,
                             decided_at=now_iso())
                # An exception can occur after a successful remote merge.
                # Never replace decided/writeback_pending execution receipts.
                # Persist only a retry observation before advancing the cursor.
                queue = self.state.setdefault("planned_queue" if self.dry_run else "queue", {})
                previous = queue.get(pr.key) or {}
                queue[pr.key] = {
                    "reasons": d.reasons, "at": d.decided_at,
                    "detail": d.detail, "sha": pr.head_sha,
                    "base_sha": pr.base_sha,
                    "attempts": int(previous.get("attempts", 0)) + 1,
                }
                self._save_state()
                self.audit.append("engine_error",
                                  {"pr": pr.key, "head_sha": pr.head_sha,
                                   "base_sha": pr.base_sha,
                                   "error": code})
                rep.decisions.append(d)
        if prs is None:
            self.state[cursor_key] = next_cursor
        self.state["last_cycle"] = rep.to_json()["counts"]
        self._save_state()
        # Count durable outstanding receipts even when their PRs are outside
        # the current bounded reconciliation window. Plan mode does not write back.
        pending_count = (0 if self.dry_run else
                         len(self.state.get("writeback_pending") or {}))
        self.audit.append("cycle_end", {
            "cycle": cycle, "counts": rep.counts(),
            "reconciliation_error_count": reconciliation_error_count,
            "writeback_pending_count": pending_count,
            "merges": [d.pr.key for d in rep.merges()],
            "planned": [d.pr.key for d in rep.plans()],
            "leaves": {d.pr.key: d.reasons for d in rep.leaves()}})
        # Publish the completed cycle, including its terminal audit record.
        seq, head = self.audit.head
        rep.audit = {"path": self.audit.path, "seq": seq, "head": head}
        if discovery_errors:
            rep.audit["queue_discovery_errors"] = discovery_errors
        if reconciliation_error_count:
            rep.audit["reconciliation_error_count"] = reconciliation_error_count
        if pending_count:
            rep.audit["writeback_pending_count"] = pending_count
        return rep
