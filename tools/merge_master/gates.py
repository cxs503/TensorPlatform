"""四条合并判据（gate）——每条都是纯函数，证据由 provider 注入。

判据（任务书「续航军 R3」）：
  G1 acceptance —— 任务系统验收记录在案（accepted + 决策人 + 报告/PR 关联）
  G2 quality    —— 当前 head 的 CI 无失败、无待完成项，指定的必需检查全部成功
                   （``tools/boundary/pr_gate_scan.py``）判 PASS 作为 pre-merge 阻断门
  G3 tests      —— 当前 head 至少有一个已完成且成功的测试类检查
  G4 conflict   —— 无冲突：GitHub 合并性 oracle（mergeable=True 且非 dirty）

main 的失败名只用于诊断，不能证明 PR 的同名失败没有新增缺陷。
任务报告中的通过数是辅助信息，不能替代绑定当前提交的 CI 证据。
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

from .model import GateOutcome, MissionRecord, PullRequest, Reason
from .report_counts import report_counts
from .commit_binding import binding_status
from .approval_channel import approval_channel

G1 = "G1_acceptance"
G2 = "G2_quality"
G3 = "G3_tests"
G4 = "G4_conflict"
G5 = "G2b_boundary"

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PASSED_RE = re.compile(r"(\d+)\s+passed")
_FAILED_RE = re.compile(r"(\d+)\s+failed")
_ERROR_RE = re.compile(r"\b(\d+)\s+errors?\b", re.I)
# Match test-type tokens, not substrings in names such as "latest" or "inspect".
# Underscores, dashes, spaces and matrix delimiters remain valid separators.
TEST_CHECK_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:pytest|unittests?|tests?|suites?|specs?)(?![A-Za-z0-9])", re.I)


def _int_first(pattern: re.Pattern, text: str) -> Optional[int]:
    m = pattern.search(text or "")
    return int(m.group(1)) if m else None


# --------------------------------------------------------------------------- #
# G1 任务验收记录在案
# --------------------------------------------------------------------------- #
def gate_acceptance(mission: Optional[MissionRecord], *,
                    pr: Optional[PullRequest] = None) -> GateOutcome:
    if mission is None or type(mission.mission_id) is not int or mission.mission_id <= 0:
        return GateOutcome(G1, False,
                           "任务系统里找不到该 PR 的验收记录",
                           {"reason": Reason.NO_MISSION})
    problems = []
    if mission.accepted is not True:
        problems.append("accepted=false")
    # A lookup key alone is not evidence that the returned record belongs to
    # this PR. Check its own identity on both merge and writeback paths.
    if pr is not None:
        if (not isinstance(mission.repo, str) or not isinstance(pr.repo, str)
                or not mission.repo or mission.repo.casefold() != pr.repo.casefold()):
            problems.append("repository_identity_mismatch")
        if (type(mission.pr_number) is not int or type(pr.number) is not int
                or mission.pr_number <= 0 or mission.pr_number != pr.number):
            problems.append("pr_identity_mismatch")
    # Mission evidence may name an earlier commit even when the mission itself
    # has not changed. A new merge requires both immutable commit bindings.
    # Historical merged PRs retain diagnostic/recovery behavior: the current
    # base tip is not evidence of the historical approval base.
    head_binding = binding_status(mission.evidence_head_commit, pr.head_sha) if pr is not None else "not_checked"
    base_binding = binding_status(mission.evidence_base_commit, pr.base_sha) if pr is not None and not pr.merged else (
        "not_checked_after_merge" if pr is not None else "not_checked")
    binding_required = pr is not None and not pr.merged and pr.state == "open"
    for name, status in (("head", head_binding), ("base", base_binding)):
        if status in ("invalid", "mismatch", "current_unavailable") or (
                binding_required and status != "matched"):
            problems.append(name + "_commit_" + status)
    # Only the two post-acceptance states in the mission lifecycle contract
    # are eligible. A reopened/revoked/stopped task can retain old evidence.
    # Unknown or missing state is not proof of current acceptance.
    if mission.status not in ("awaiting_pr_merge", "succeeded"):
        problems.append("status=%s" % mission.status)
    # A report identifies an artifact, not the person who approved it.
    # A report-only or whitespace-only record is not acceptance evidence.
    if not isinstance(mission.decided_by, str) or not mission.decided_by.strip():
        problems.append("no_decider")
    # A service-account username alone does not identify an independent
    # reviewer. The blanket taskplane policy approves every pending delivery
    # without inspecting its contents. Do not treat that known channel as
    # independent merge authorization. Other channels remain unverified.
    channel = approval_channel(mission.notes)
    if channel == "blanket_auto_approval":
        problems.append("blanket_auto_approval_not_independent")
    elif channel == "other_auto_approval_unverified":
        problems.append("auto_approval_channel_unverified")
    ok = not problems
    return GateOutcome(
        G1, ok,
        "验收记录在案" if ok else "验收记录不完整: " + ",".join(problems),
        {"mission_id": mission.mission_id, "status": mission.status,
         "accepted": mission.accepted, "decided_by": mission.decided_by,
         "report_id": mission.report_id,
         "linked_repo": mission.repo, "linked_pr_number": mission.pr_number,
         "head_commit_binding": head_binding, "base_commit_binding": base_binding,
         "commit_binding_verified": head_binding == base_binding == "matched",
         "approval_channel": channel,
         "reason": "" if ok else Reason.ACCEPTANCE_MISSING})


# --------------------------------------------------------------------------- #
# G2 质量门（缺证据即拒绝；基线失败不能豁免）
# --------------------------------------------------------------------------- #
def _conclusion(c: Dict[str, Any]) -> str:
    return str(c.get("conclusion") or "").lower()


def failing_names(checks: Sequence[Dict[str, Any]]) -> List[str]:
    bad = []
    for c in checks or []:
        if str(c.get("status")) == "completed" and _conclusion(c) not in (
                "success", "skipped", "neutral"):
            bad.append(str(c.get("name")))
    return sorted(set(bad))


def gate_quality(checks: Sequence[Dict[str, Any]],
                 baseline_failing: Iterable[str] = (), *,
                 head_sha: str = "",
                 required_checks: Sequence[str] = ()) -> GateOutcome:
    checks = list(checks or [])
    baseline: Set[str] = set(baseline_failing or ())
    if not checks:
        return GateOutcome(G2, False, "缺少当前提交的 CI 检查",
                           {"ci": "absent", "head_sha": head_sha,
                            "required_checks": sorted(set(required_checks)),
                            "baseline_failing": sorted(baseline),
                            "reason": Reason.QUALITY_MISSING})
    # Do not coerce malformed API evidence into a required check name.
    if any(not isinstance(c, dict) or not isinstance(c.get("name"), str)
           or not c["name"].strip() for c in checks):
        return GateOutcome(G2, False, "invalid CI check name",
                           {"ci": "invalid_check_identity", "head_sha": head_sha,
                            "reason": Reason.QUALITY_RED})
    failed = failing_names(checks)
    new_red = [n for n in failed if n not in baseline]
    pending = [str(c.get("name")) for c in checks
               if str(c.get("status")) != "completed"]
    unbound = [str(c.get("name")) for c in checks
               if not head_sha or c.get("head_sha") != head_sha]
    names = {str(c.get("name")) for c in checks}
    missing = sorted(set(required_checks) - names)
    required_not_successful = sorted({str(c.get("name")) for c in checks
        if c.get("name") in required_checks and
        (c.get("status") != "completed" or _conclusion(c) != "success")})
    problems = []
    for label, items in (("失败检查", failed), ("检查未完成", pending),
                         ("检查未绑定当前提交", unbound), ("缺少必需检查", missing),
                         ("必需检查未成功", required_not_successful)):
        if items:
            problems.append(label + ": " + ",".join(items))
    ok = not problems
    detail = "当前提交的质量检查通过" if ok else "; ".join(problems)
    return GateOutcome(G2, ok, detail,
                       {"total": len(checks), "head_sha": head_sha,
                        "checks": [{k: c.get(k) for k in
                                    ("id", "name", "head_sha", "status", "conclusion", "error")}
                                   for c in checks],
                        "failed": failed, "new_red": new_red,
                        "unbound": unbound, "missing_required": missing,
                        "required_checks": sorted(set(required_checks)),
                        "required_not_successful": required_not_successful,
                        "baseline_failing": sorted(baseline),
                        "pending": pending,
                        "reason": "" if ok else Reason.QUALITY_RED})


# --------------------------------------------------------------------------- #
# G2b 边界扫描门（pre-merge 阻断）
# --------------------------------------------------------------------------- #
def _import_scanner():
    root = str(_REPO_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    from tools.boundary import pr_gate_scan  # noqa: WPS433
    return pr_gate_scan


def gate_boundary(diff_text: Optional[str],
                  *, lexicon_path: Optional[str] = None,
                  repo_root: Optional[Path] = None) -> GateOutcome:
    """把 PR 新增行过一遍边界词表；FAIL 即阻断合并（不依赖任何人工 review）。"""
    if diff_text is None:
        return GateOutcome(G5, False, "拿不到 PR diff，保守判拒",
                           {"reason": Reason.BOUNDARY_ERROR,
                            "error": "diff_unavailable"})
    try:
        scanner = _import_scanner()
        lex = scanner.resolve_lexicon(lexicon_path,
                                      repo_root or _REPO_ROOT)
        res = scanner.scan_diff(diff_text, lex, mode="diff")
        rep = res.to_json()
    except Exception as exc:  # 门自身故障 → 保守判拒（不放行未判的 PR）
        return GateOutcome(G5, False, "边界门运行失败，保守判拒: %r" % (exc,),
                           {"reason": Reason.BOUNDARY_ERROR,
                            "error": repr(exc)[:200]})
    ok = rep.get("verdict") == "PASS"
    counts = (rep.get("totals") or rep.get("summary") or {})
    return GateOutcome(
        G5, ok,
        "边界门 PASS" if ok else
        "边界门 FAIL：%s 处越界" % counts.get("violations", 0),
        {"verdict": rep.get("verdict"),
         "violations": (rep.get("violations") or [])[:10],
         "counts": counts,
         "lexicon": rep.get("lexicon"),
         "reason": "" if ok else Reason.BOUNDARY_FAIL})


# --------------------------------------------------------------------------- #
# G3 测试证据
# --------------------------------------------------------------------------- #
def gate_tests(mission: Optional[MissionRecord],
               checks: Sequence[Dict[str, Any]] = (),
               *, min_passed: int = 1, head_sha: str = "") -> GateOutcome:
    text = (mission.checks_text if mission else "") or ""
    # Preserve nonzero vetoes across grouped counts and case variants.
    passed, failed, errors = report_counts(text)
    # G2 rejects malformed check identities, but G3 is evaluated independently.
    # Fail closed while retaining the existing diagnostic evidence schema.
    checks = list(checks or [])
    if any(not isinstance(c, dict) or not isinstance(c.get("name"), str)
           or not c["name"].strip() for c in checks):
        return GateOutcome(G3, False, "invalid CI check identity",
                           {"pytest_passed": passed, "pytest_failed": failed,
                            "pytest_errors": errors, "head_sha": head_sha,
                            "test_checks_green": [], "test_checks_total": 0,
                            "ci": "invalid_check_identity",
                            "reason": Reason.TESTS_MISSING})
    test_checks = [c for c in (checks or [])
                   if isinstance(c.get("name"), str)
                   and TEST_CHECK_RE.search(c["name"])]
    green = [str(c.get("name")) for c in test_checks
             if head_sha and c.get("head_sha") == head_sha
             and c.get("status") == "completed" and _conclusion(c) == "success"]
    evidence = {"pytest_passed": passed, "pytest_failed": failed,
                "pytest_errors": errors,
                "head_sha": head_sha,
                "test_checks_green": green,
                "test_checks_total": len(test_checks)}
    # 文本不能独立放行；存在失败数或低于显式门槛时仍保守拒绝。
    ok = bool(green) and not failed and not errors and (passed is None or passed >= min_passed)
    if ok:
        return GateOutcome(G3, True, "测试证据在案（passed=%s, ci_green=%d）"
                           % (passed, len(green)), evidence)
    return GateOutcome(G3, False,
                       "无可用测试证据（passed=%s failed=%s errors=%s ci_green=%d）"
                       % (passed, failed, errors, len(green)),
                       dict(evidence, reason=Reason.TESTS_MISSING))


# --------------------------------------------------------------------------- #
# G4 冲突 oracle
# --------------------------------------------------------------------------- #
def gate_conflict(pr: PullRequest) -> GateOutcome:
    if pr.merged:
        return GateOutcome(G4, True, "PR 已合并（幂等）",
                           {"mergeable": pr.mergeable,
                            "state": pr.mergeable_state})
    if pr.state == "closed":
        return GateOutcome(G4, False, "PR 已关闭未合并",
                           {"reason": Reason.PR_CLOSED})
    if pr.state != "open":
        return GateOutcome(G4, False, "PR 状态未明确为 open",
                           {"state": pr.state, "reason": Reason.CONFLICT})
    if pr.mergeable is False or (pr.mergeable_state or "") in (
            "dirty", "conflicting"):
        return GateOutcome(G4, False,
                           "GitHub 判不可合并（state=%s）" % pr.mergeable_state,
                           {"mergeable": pr.mergeable,
                            "state": pr.mergeable_state,
                            "reason": Reason.CONFLICT})
    if pr.mergeable is None:
        return GateOutcome(G4, False, "GitHub 合并性未定（稍后重试）",
                           {"mergeable": None,
                            "state": pr.mergeable_state,
                            "reason": Reason.CONFLICT})
    # mergeable only describes the absence of a textual merge conflict.
    # A blocked/draft/behind/unknown state is not authorization to merge.
    # Require an explicit clean oracle; future or missing states fail closed.
    if pr.mergeable is not True or pr.mergeable_state != "clean":
        return GateOutcome(G4, False,
                           "GitHub 未确认可合并（state=%s）" % pr.mergeable_state,
                           {"mergeable": pr.mergeable,
                            "state": pr.mergeable_state,
                            "reason": Reason.CONFLICT})
    return GateOutcome(G4, True, "无冲突（state=%s）" % pr.mergeable_state,
                       {"mergeable": True, "state": pr.mergeable_state})


# --------------------------------------------------------------------------- #
# 组合
# --------------------------------------------------------------------------- #
class GateSuite:
    """把四条判据按固定顺序跑一遍；任一红即不可并。"""

    def __init__(self, *, min_tests_passed: int = 1,
                 lexicon_path: Optional[str] = None,
                 repo_root: Optional[Path] = None,
                 required_checks: Sequence[str] = (),
                 disabled: Sequence[str] = (),
                 required_checks_by_repo: Optional[Dict[str, Sequence[str]]] = None):
        self.min_tests_passed = min_tests_passed
        self.lexicon_path = lexicon_path
        self.repo_root = repo_root
        if isinstance(required_checks, str) or any(
                not isinstance(name, str) or not name.strip() for name in required_checks):
            raise ValueError("required_checks must contain nonempty check names")
        self.required_checks = tuple(required_checks)
        self.required_checks_by_repo = {}
        for repo, names in (required_checks_by_repo or {}).items():
            if isinstance(names, str) or not names or any(
                    not isinstance(name, str) or not name.strip() for name in names):
                raise ValueError("repository required checks must contain nonempty names")
            self.required_checks_by_repo[repo] = tuple(names)
        # 消融实验用：显式关掉某道门（只允许在 plan/排练里用，执行路径不开口子）
        self.disabled = set(disabled or ())

    def required_checks_for(self, repo: str) -> tuple[str, ...]:
        """Combine global and repository-specific requirements consistently."""
        # GitHub owner/repository identity is case-insensitive. Union aliases
        # rather than letting one spelling silently remove another's gates.
        names = list(self.required_checks)
        for registered_repo, required in self.required_checks_by_repo.items():
            if registered_repo.casefold() == repo.casefold():
                names.extend(required)
        return tuple(dict.fromkeys(names))

    def evaluate(self, pr: PullRequest,
                 mission: Optional[MissionRecord],
                 checks: Sequence[Dict[str, Any]] = (),
                 baseline_failing: Iterable[str] = (),
                 diff_text: Optional[str] = None) -> List[GateOutcome]:
        out = [gate_acceptance(mission, pr=pr),
               gate_quality(checks, baseline_failing, head_sha=pr.head_sha,
                            required_checks=self.required_checks_for(pr.repo)),
               gate_tests(mission, checks, min_passed=self.min_tests_passed,
                          head_sha=pr.head_sha),
               gate_conflict(pr)]
        # 已合并 / 已关闭的 PR 不再白跑 diff 扫描（省 API 预算）
        if pr.state == "open" and not pr.merged:
            out.append(gate_boundary(diff_text, lexicon_path=self.lexicon_path,
                                     repo_root=self.repo_root))
        return out

    @staticmethod
    def reasons(outcomes: Sequence[GateOutcome]) -> List[str]:
        rs: List[str] = []
        for g in outcomes:
            r = (g.evidence or {}).get("reason")
            if not g.ok and r and r not in rs:
                rs.append(r)
        return rs


def dump(outcomes: Sequence[GateOutcome]) -> str:
    return json.dumps([g.to_json() for g in outcomes], ensure_ascii=False)


def lexicon_digest(lexicon_path: Optional[str] = None) -> str:
    """审计链里记一句词表指纹：门是「哪版词表」判的要可追溯。"""
    scanner = _import_scanner()
    lex = scanner.resolve_lexicon(lexicon_path, _REPO_ROOT)
    rep = lex.describe() if hasattr(lex, "describe") else {}
    return "%s@%s" % (rep.get("path", "?"), (rep.get("sha256") or "")[:12])
