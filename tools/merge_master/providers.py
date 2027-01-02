"""provider 层：把「机构动作」抽象成协议，实现与判据/引擎解耦。

设计约束（任务书「假设明天没有人类来」）：
  * 引擎只依赖协议，provider 可替换（pytest 用 fake，线上用 HTTP）；
  * 所有外部调用都带超时 + 失败返回结构体，不抛裸异常穿透到引擎；
  * 任何凭据只从环境/凭据文件读，**不进审计、不进报告**。

协议族：
  Queue          —— 本轮要清算的 PR 清单（来源=GitHub open PR 或平台队列）
  MissionLedger  —— 任务系统验收记录（读）+ PR 合并回写（写）
  CheckRuns      —— 当前提交检查结果 + main 基线失败集（仅诊断）
  DiffSource     —— PR 净变更（喂边界扫描门）
  Merger         —— 真正执行合并的动作面
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from urllib.parse import quote
from typing import Any, Dict, List, Optional, Protocol, Sequence

from .model import MissionRecord, PullRequest, github_mergeable_state
from .commit_binding import declared_sha
from .workflow_manifest import missing_workflows
from .ledger_coverage import scan_coverage, require_complete_for_absence
from .queue_identity import canonical_queue_inputs
from .state_json import decode_json


class Queue(Protocol):
    def list_awaiting(self) -> List[PullRequest]: ...


class MissionLedger(Protocol):
    def find(self, repo: str, pr: int) -> Optional[MissionRecord]: ...
    def writeback(self, mission_id: int, state: str, repo: str, pr: int,
                  sha: Optional[str], note: str) -> Dict[str, Any]: ...


class CheckRuns(Protocol):
    def for_sha(self, repo: str, sha: str) -> List[Dict[str, Any]]: ...
    def main_failing(self, repo: str) -> List[str]: ...


class DiffSource(Protocol):
    def diff(self, repo: str, pr: int) -> Optional[str]: ...
    def diff_for_pr(self, pr: PullRequest) -> Optional[str]: ...


class Merger(Protocol):
    def merge_checked(self, pr: PullRequest,
                      method: str = "merge") -> Dict[str, Any]: ...


# --------------------------------------------------------------------------- #
# HTTP 底层
# --------------------------------------------------------------------------- #
class Http:
    def __init__(self, timeout: int = 60):
        self.timeout = timeout

    def request(self, url: str, *, method: str = "GET",
                headers: Optional[Dict[str, str]] = None,
                body: Any = None, accept: str = "application/json",
                raw: bool = False):
        hdrs = {"Accept": accept, "User-Agent": "tp-merge-master/1.0"}
        hdrs.update(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(url, data=data, headers=hdrs,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                payload = r.read()
                if raw:
                    return {"status": r.status, "text": payload.decode(
                        "utf-8", "replace")}
                return {"status": r.status,
                        "json": decode_json(payload or b"{}")}
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:400].decode("utf-8", "replace")
            return {"status": exc.code, "error": detail}
        except Exception as exc:  # 网络层故障也算「动作失败」，不抛穿
            return {"status": 0, "error": repr(exc)[:200]}


def _github_token() -> str:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if tok:
        return tok
    for path in ("/root/.git-credentials", os.path.expanduser("~/.git-credentials")):
        try:
            m = re.search(r"//[^:@\s]+:([^@\s]+)@github\.com",
                          open(path, "r", encoding="utf-8").read())
            if m:
                return m.group(1)
        except OSError:
            continue
    return ""


class GitHub:
    API = "https://api.github.com"
    OWNER = os.environ.get("TP_GH_OWNER", "cxs503")

    def __init__(self, http: Optional[Http] = None, token: Optional[str] = None):
        self.http = http or Http()
        self.token = token if token is not None else _github_token()

    @property
    def headers(self) -> Dict[str, str]:
        h = {"Accept": "application/vnd.github+json"}
        if self.token:
            h["Authorization"] = "Bearer " + self.token
        return h

    # -- 读 ---------------------------------------------------------------
    def get_pr(self, repo: str, pr: int,
               retries: int = 2) -> Dict[str, Any]:
        """取 PR 详情；``mergeable`` 由 GitHub 异步计算，未定时重取一次。"""
        url = "%s/repos/%s/%s/pulls/%d" % (self.API, self.OWNER, repo, pr)
        r = self.http.request(url, headers=self.headers)
        for _ in range(max(0, retries)):
            body = r.get("json") or {}
            if body.get("mergeable") is not None or r.get("status") != 200:
                break
            time.sleep(1.2)
            r = self.http.request(url, headers=self.headers)
        return r

    def open_prs(self, repo: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Read every page, or report a failed repository snapshot."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("invalid PR page size")
        result, seen = [], set()
        for page in range(1, 101):
            r = self.http.request(
                "%s/repos/%s/%s/pulls?state=open&sort=created&direction=asc&per_page=%d&page=%d"
                % (self.API, self.OWNER, repo, limit, page), headers=self.headers)
            if r.get("status") != 200:
                raise RuntimeError("open_prs_http_status:%s:page=%d" % (r.get("status"), page))
            batch = r.get("json")
            if (not isinstance(batch, list) or len(batch) > limit or
                    any(not isinstance(d, dict) or type(d.get("number")) is not int
                        or d["number"] <= 0 for d in batch)):
                raise RuntimeError("invalid_open_prs_page:%d" % page)
            numbers = [d["number"] for d in batch]
            if len(set(numbers)) != len(numbers) or seen.intersection(numbers):
                raise RuntimeError("duplicate_open_prs_page:%d" % page)
            seen.update(numbers)
            result.extend(batch)
            if len(batch) < limit:
                return result
        raise RuntimeError("open_prs_page_limit")

    def check_runs(self, repo: str, sha: str) -> List[Dict[str, Any]]:
        """Read all latest runs; a partial/error response must never look green."""
        def unavailable(error: str) -> List[Dict[str, Any]]:
            # Keep the provider protocol list-shaped without returning a partial
            # green prefix. Do not copy HTTP bodies (potential secrets) to audit.
            return [{"name": "check-runs-fetch", "head_sha": sha,
                     "status": "completed", "conclusion": "failure",
                     "error": error}]

        checks: List[Dict[str, Any]] = []
        seen = set()
        total = None
        for page in range(1, 101):
            r = self.http.request(
                "%s/repos/%s/%s/commits/%s/check-runs?filter=latest&per_page=100&page=%d"
                % (self.API, self.OWNER, repo, sha, page), headers=self.headers)
            if r.get("status") != 200:
                return unavailable("http_status=%s,page=%d" % (r.get("status"), page))
            body = r.get("json")
            if not isinstance(body, dict):
                return unavailable("invalid_response")
            count, batch = body.get("total_count"), body.get("check_runs")
            if (type(count) is not int or count < 0 or not isinstance(batch, list)
                    or len(batch) > 100
                    or any(not isinstance(c, dict) or type(c.get("id")) is not int
                           or c["id"] <= 0 or c.get("head_sha") != sha
                           for c in batch)):
                return unavailable("invalid_check_runs")
            if total is not None and total != count:
                return unavailable("check_runs_changed_during_pagination")
            total = count
            ids = [c["id"] for c in batch]
            if len(set(ids)) != len(ids) or seen.intersection(ids):
                return unavailable("duplicate_check_runs")
            seen.update(ids)
            checks.extend(batch)
            if len(checks) == total:
                return checks
            if len(checks) > total or len(batch) < 100:
                return unavailable("incomplete_check_runs")
        return unavailable("check_runs_page_limit")

    def pr_workflow_blockers(self, repo: str, sha: str,
                             required_workflow_ids: Sequence[int] = ()) -> List[Dict[str, Any]]:
        """A queued workflow may not have published any job check runs yet.

        Return blocking evidence only; workflow success cannot substitute for
        a successful job or satisfy a named required check. Refuse incomplete
        snapshots rather than accepting the first page of a large response.
        """
        def block(error: str) -> List[Dict[str, Any]]:
            return [{"name": "workflow-run-evidence", "head_sha": sha,
                     "status": "completed", "conclusion": "failure",
                     "error": error}]

        # GitHub's filtered workflow search is capped at 1,000 results.
        # Only use a complete, consistent snapshot strictly below that cap.
        runs = []
        total = None
        for page in range(1, 11):
            r = self.http.request(
                "%s/repos/%s/%s/actions/runs?event=pull_request&head_sha=%s&per_page=100&page=%d"
                % (self.API, self.OWNER, repo, sha, page), headers=self.headers)
            if r.get("status") != 200:
                return block("workflow_runs_unavailable")
            body = r.get("json")
            if not isinstance(body, dict):
                return block("invalid_workflow_response")
            batch, count = body.get("workflow_runs"), body.get("total_count")
            if (type(count) is not int or not 0 < count < 1000
                    or not isinstance(batch, list) or not batch or len(batch) > 100):
                return block("missing_or_incomplete_workflow_runs")
            if total is not None and total != count:
                return block("workflow_runs_changed_during_pagination")
            total = count
            if len(batch) != min(100, total - len(runs)):
                return block("missing_or_incomplete_workflow_runs")
            runs.extend(batch)
            if len(runs) == total:
                break
        else:
            return block("missing_or_incomplete_workflow_runs")
        seen = set()
        blockers = []
        for run in runs:
            if (not isinstance(run, dict) or type(run.get("id")) is not int
                    or run["id"] <= 0 or run["id"] in seen or run.get("head_sha") != sha
                    or run.get("event") != "pull_request"):
                return block("invalid_workflow_identity")
            source = run.get("repository")
            expected = "%s/%s" % (self.OWNER, repo)
            if (not isinstance(source, dict)
                    or not isinstance(source.get("full_name"), str)
                    or source["full_name"].casefold() != expected.casefold()):
                return block("invalid_workflow_repository")
            seen.add(run["id"])
            if run.get("status") != "completed" or run.get("conclusion") != "success":
                # Keep the synthetic failure (the merge gate stays closed), but
                # retain the observed lifecycle to distinguish retryable waits
                # from terminal failures. Do not stop at the first blocker.
                status = run.get("status")
                conclusion = run.get("conclusion")
                if status not in ("queued", "requested", "waiting", "pending",
                                   "in_progress", "completed"):
                    status = "unknown"
                if conclusion not in (None, "success", "failure", "cancelled",
                                       "skipped", "neutral", "timed_out",
                                       "action_required", "stale", "startup_failure"):
                    conclusion = "unknown"
                blockers.extend(block("workflow_not_successful:%d:status=%s:conclusion=%s"
                                      % (run["id"], status, conclusion or "none")))
        if required_workflow_ids:
            try:
                missing = missing_workflows(runs, required_workflow_ids)
            except ValueError:
                return block("invalid_required_workflow_identity")
            if missing:
                blockers.extend(block("missing_required_workflows:" + ",".join(map(str, missing))))
        return blockers

    def legacy_status_blockers(self, repo: str, sha: str) -> List[Dict[str, Any]]:
        """Check legacy commit status contexts independently of Checks/Actions."""
        from .legacy_status import legacy_status_blockers

        def pages():
            for page in range(1, 101):
                yield self.http.request(
                    "%s/repos/%s/%s/commits/%s/status?per_page=100&page=%d"
                    % (self.API, self.OWNER, repo, sha, page), headers=self.headers)

        return legacy_status_blockers(pages(), sha)

    def main_sha(self, repo: str) -> Optional[str]:
        """Return the current default-branch tip (legacy method name)."""
        root = "%s/repos/%s/%s" % (self.API, self.OWNER, repo)
        r = self.http.request(root, headers=self.headers)
        data = r.get("json")
        expected = "%s/%s" % (self.OWNER, repo)
        if (r.get("status") != 200 or not isinstance(data, dict)
                or not isinstance(data.get("full_name"), str)
                or data["full_name"].casefold() != expected.casefold()):
            return None
        branch = data.get("default_branch")
        if not isinstance(branch, str) or not branch.strip():
            return None
        r = self.http.request(root + "/branches/" + quote(branch, safe=""),
                              headers=self.headers)
        data = r.get("json")
        if (r.get("status") != 200 or not isinstance(data, dict)
                or data.get("name") != branch):
            return None
        commit = data.get("commit")
        sha = commit.get("sha") if isinstance(commit, dict) else None
        if (not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha)
                or sha == "0" * 40):
            return None
        return sha

    def pr_diff(self, repo: str, pr: int) -> Optional[str]:
        r = self.http.request(
            "%s/repos/%s/%s/pulls/%d" % (self.API, self.OWNER, repo, pr),
            headers=dict(self.headers, Accept="application/vnd.github.v3.diff"),
            raw=True)
        return r.get("text") if r.get("status") == 200 else None

    def compare_diff(self, repo: str, base_sha: str, head_sha: str) -> Optional[str]:
        """Fetch a merge-base diff using immutable commit identifiers, not a PR number."""
        if not all(isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{40}", sha)
                   for sha in (base_sha, head_sha)):
            return None
        r = self.http.request(
            "%s/repos/%s/%s/compare/%s...%s" %
            (self.API, self.OWNER, repo, base_sha, head_sha),
            headers=dict(self.headers, Accept="application/vnd.github.v3.diff"),
            raw=True)
        txt = r.get("text")
        return txt if r.get("status") == 200 and isinstance(txt, str) else None

    def rate_left(self) -> int:
        r = self.http.request(self.API + "/rate_limit", headers=self.headers)
        core = ((r.get("json") or {}).get("resources") or {}).get("core") or {}
        return int(core.get("remaining", 0))

    # -- 写 ---------------------------------------------------------------
    def merge(self, repo: str, pr: int, sha: str,
              method: str = "merge") -> Dict[str, Any]:
        r = self.http.request(
            "%s/repos/%s/%s/pulls/%d/merge" % (self.API, self.OWNER, repo, pr),
            method="PUT", headers=self.headers,
            body={"sha": sha, "merge_method": method})
        return r


class GitHubQueue:
    """队列来源：GitHub open PR（ground truth）+ 平台 awaiting 任务补集。"""

    def __init__(self, gh: GitHub, repos: Sequence[str],
                 extra_prs: Optional[Sequence[Sequence[Any]]] = None):
        self.gh = gh
        self.repos, self.extra = canonical_queue_inputs(repos, extra_prs)
        self.discovery_errors: Dict[str, str] = {}

    def _mk(self, repo: str, d: Dict[str, Any]) -> PullRequest:
        return PullRequest(
            repo=repo, number=int(d["number"]),
            head_sha=((d.get("head") or {}).get("sha") or ""),
            branch=((d.get("head") or {}).get("ref") or ""),
            state=str(d.get("state") or ""),
            merged=bool(d.get("merged") or d.get("merged_at")),
            mergeable=d.get("mergeable"),
            mergeable_state=github_mergeable_state(d),
            base_ref=((d.get("base") or {}).get("ref") or "main"),
            base_sha=((d.get("base") or {}).get("sha") or ""),
            title=str(d.get("title") or "")[:120],
            merge_commit_sha=(d.get("merge_commit_sha") or "")
            if bool(d.get("merged") or d.get("merged_at")) else "")

    def list_awaiting(self) -> List[PullRequest]:
        out: List[PullRequest] = []
        self.discovery_errors = {}
        failed_repos = set()
        seen = set()

        def add(repo: str, num: int) -> None:
            key = "%s#%d" % (repo, num)
            if key in seen or repo in failed_repos:
                return
            seen.add(key)
            try:
                full = self.gh.get_pr(repo, num)
                body = full.get("json")
                if (full.get("status") != 200 or not isinstance(body, dict)
                        or body.get("number") != num):
                    self.discovery_errors[key] = "pr_detail_unavailable_or_wrong_identity"
                    return
                out.append(self._mk(repo, body))
            except Exception:
                self.discovery_errors[key] = "pr_detail_exception"

        for repo in dict.fromkeys(self.repos):
            try:
                entries = self.gh.open_prs(repo)
            except Exception:
                # Do not expose external exception bodies or admit partial lists.
                self.discovery_errors[repo] = "open_pr_snapshot_unavailable"
                failed_repos.add(repo)
                continue
            for d in entries:
                add(repo, int(d["number"]))
        for repo, num in self.extra:
            add(repo, num)
        return out


class GitHubChecks:
    def __init__(self, gh: GitHub, required_workflows=None):
        self.gh = gh
        self._required_workflows = required_workflows
        self._base: Dict[str, List[str]] = {}

    def for_sha(self, repo: str, sha: str) -> List[Dict[str, Any]]:
        checks = self.gh.check_runs(repo, sha) + self.gh.legacy_status_blockers(repo, sha)
        if self._required_workflows is None:
            return checks + self.gh.pr_workflow_blockers(repo, sha)
        ids = self._required_workflows.get(repo)
        if not ids:
            return checks + [{"name": "workflow-run-evidence", "head_sha": sha,
                              "status": "completed", "conclusion": "failure",
                              "error": "missing_repository_workflow_manifest"}]
        return checks + self.gh.pr_workflow_blockers(repo, sha, ids)

    def main_failing(self, repo: str) -> List[str]:
        if repo in self._base:
            return self._base[repo]
        from .gates import failing_names
        sha = self.gh.main_sha(repo)
        names = failing_names(self.gh.check_runs(repo, sha)) if sha else []
        self._base[repo] = names
        return names


class GitHubDiffs:
    def __init__(self, gh: GitHub):
        self.gh = gh

    def diff(self, repo: str, pr: int) -> Optional[str]:
        # A PR number is mutable across cycles: head and base can change.
        # Do not reuse a previous scan input or cache a transient failure.
        return self.gh.pr_diff(repo, pr)

    def diff_for_pr(self, pr: PullRequest) -> Optional[str]:
        return self.gh.compare_diff(pr.repo, pr.base_sha, pr.head_sha)


class GitHubMerger:
    def __init__(self, gh: GitHub, method: str = "merge"):
        self.gh = gh
        self.method = method

    def merge_checked(self, pr: PullRequest,
                      method: str = "") -> Dict[str, Any]:
        """Re-read the evaluated PR and default branch immediately before PUT.

        GitHub's merge API atomically checks only the head SHA, not the base.
        This preflight narrows (but cannot eliminate) a concurrent base race.
        """
        def refused(reason: str) -> Dict[str, Any]:
            return {"ok": False, "status": 409, "merge_commit": None,
                    "message": "merge preflight: " + reason}

        if not all(isinstance(s, str) and re.fullmatch(r"[0-9a-f]{40}", s)
                   and s != "0" * 40 for s in (pr.base_sha, pr.head_sha)):
            return refused("missing immutable evaluated SHA")
        root = "%s/repos/%s/%s" % (self.gh.API, self.gh.OWNER, pr.repo)
        meta = self.gh.http.request(root, headers=self.gh.headers)
        data = meta.get("json")
        expected_repo = "%s/%s" % (self.gh.OWNER, pr.repo)
        if (meta.get("status") != 200 or not isinstance(data, dict)
                or str(data.get("full_name") or "").lower() != expected_repo.lower()
                or not pr.base_ref or data.get("default_branch") != pr.base_ref):
            return refused("default branch identity unavailable or changed")
        latest = self.gh.get_pr(pr.repo, pr.number, retries=0)
        item = latest.get("json")
        if latest.get("status") != 200 or not isinstance(item, dict):
            return refused("PR unavailable")
        base = item.get("base")
        head = item.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            return refused("PR refs unavailable")
        base_repo = base.get("repo")
        if (item.get("number") != pr.number or item.get("state") != "open"
                or item.get("draft") is not False or item.get("merged") is not False
                or item.get("mergeable") is not True or item.get("mergeable_state") != "clean"
                or head.get("sha") != pr.head_sha or base.get("sha") != pr.base_sha
                or base.get("ref") != pr.base_ref or not isinstance(base_repo, dict)
                or str(base_repo.get("full_name") or "").lower() != expected_repo.lower()):
            return refused("PR eligibility or evaluated identity changed")
        # Distinct commits can carry the exact same tree (e.g. a prior
        # squash merge of the same task). An ancestry comparison alone
        # does not detect this case. Do not execute a zero-content merge.
        trees = []
        for sha in (pr.base_sha, pr.head_sha):
            obj = self.gh.http.request(root + "/git/commits/" + sha,
                                       headers=self.gh.headers)
            payload = obj.get("json")
            tree = payload.get("tree") if isinstance(payload, dict) else None
            tree_sha = tree.get("sha") if isinstance(tree, dict) else None
            if (obj.get("status") != 200 or not isinstance(payload, dict)
                    or payload.get("sha") != sha or not isinstance(tree_sha, str)
                    or not re.fullmatch(r"[0-9a-f]{40}", tree_sha)
                    or tree_sha == "0" * 40):
                return refused("commit tree identity unavailable")
            trees.append(tree_sha)
        if trees[0] == trees[1]:
            return refused("identical base/head trees; no new content")
        branch = self.gh.http.request(
            root + "/branches/" + quote(pr.base_ref, safe=""), headers=self.gh.headers)
        data = branch.get("json")
        commit = data.get("commit") if isinstance(data, dict) else None
        if (branch.get("status") != 200 or not isinstance(data, dict)
                or data.get("name") != pr.base_ref or not isinstance(commit, dict)
                or commit.get("sha") != pr.base_sha):
            return refused("default branch tip changed or unavailable")
        return self.merge(pr.repo, pr.number, pr.head_sha, method)

    def merge(self, repo: str, pr: int, sha: str,
              method: str = "") -> Dict[str, Any]:
        r = self.gh.merge(repo, pr, sha, method or self.method)
        body = r.get("json")
        body = body if isinstance(body, dict) else {}
        commit = body.get("sha")
        # A success flag without an actual Git object cannot certify execution.
        # The remote may already have merged; leave it for normal reconciliation.
        valid_commit = (isinstance(commit, str)
                        and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit)
                        and any(ch != "0" for ch in commit))
        ok = r.get("status") == 200 and body.get("merged") is True and bool(valid_commit)
        if r.get("status") == 200 and not ok:
            message = "merge outcome unconfirmed: missing or invalid execution receipt"
        else:
            message = str(body.get("message") or r.get("error") or "")[:300]
        return {"ok": ok, "status": r.get("status"),
                "merge_commit": commit if ok else None, "message": message}


# --------------------------------------------------------------------------- #
# 平台任务系统（验收记录 + 回写）
# --------------------------------------------------------------------------- #
class _LedgerSnapshotChanged(RuntimeError):
    """Offset pagination no longer describes one coherent ledger view."""


class PlatformLedger:
    """任务系统账本：读验收记录，写 pr-gate 状态（合并回写）。

    验收记录字段映射（平台 result JSON）：accepted / decided_by / checks /
    evidence / pr_gate。缺失即「验收记录不在案」。
    """

    def __init__(self, base: str, user: str, password: str,
                 http: Optional[Http] = None, page: int = 200,
                 max_pages: int = 8):
        self.base = base.rstrip("/")
        self.user, self.password = user, password
        self.http = http or Http()
        # /tensor/missions clamps limit to 200. Match the server before
        # calculating offsets or interpreting a short page as exhaustion.
        if type(page) is not int or page <= 0:
            raise ValueError("invalid mission page size")
        self.page = min(page, 200)
        self.max_pages = max_pages
        self._token = ""
        self._index: Optional[Dict[str, Any]] = None

    # -- auth -------------------------------------------------------------
    def token(self) -> str:
        if self._token:
            return self._token
        r = self.http.request(self.base + "/auth/login", method="POST",
                              body={"username": self.user,
                                    "password": self.password})
        tok = (r.get("json") or {}).get("access_token") or ""
        if not tok:
            raise RuntimeError("task-system login failed (status=%s)"
                               % r.get("status"))
        self._token = tok
        return tok

    def _h(self) -> Dict[str, str]:
        return {"Authorization": "Bearer " + self.token()}

    def get(self, path: str) -> Dict[str, Any]:
        r = self.http.request(self.base + path, headers=self._h())
        if r.get("status") != 200 or not isinstance(r.get("json"), dict):
            raise RuntimeError("task-system read failed (status=%s)" % r.get("status"))
        return r["json"]

    def post(self, path: str, body: Dict[str, Any]) -> Dict[str, Any]:
        return self.http.request(self.base + path, method="POST",
                                 headers=self._h(), body=body)

    # -- 索引 -------------------------------------------------------------
    @staticmethod
    def _linked_repo(row: Dict[str, Any], gate: Dict[str, Any]) -> str:
        """Resolve one repository identity for indexing and acceptance.

        Conflicting identities could otherwise hide a newer revocation
        from the index of the repository named in the mission row.
        """
        primary, linked = row.get("repo"), gate.get("repo")
        for name in (primary, linked):
            if name is not None and name != "" and (
                    not isinstance(name, str) or not name.strip()):
                raise RuntimeError("invalid linked repository identity")
        # A padded identity is not a GitHub repository name. Do not silently
        # index it under an unreachable key or infer the intended repository.
        # The scan's unresolved-identity quarantine scopes this to the PR.
        if any(isinstance(name, str) and name != name.strip()
               for name in (primary, linked)):
            return ""
        if primary and linked and primary.casefold() != linked.casefold():
            raise RuntimeError("conflicting linked repository identities")
        return primary or linked or ""

    @staticmethod
    def _unique_json_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate mission JSON key")
            result[key] = value
        return result

    @staticmethod
    def _result_and_gate(row: Dict[str, Any]):
        """Decode acceptance evidence without hiding a newer unreadable record."""
        res = row.get("result")
        if res is None or res == "":
            res = {}
        if isinstance(res, str):
            try:
                res = json.loads(res, object_pairs_hook=PlatformLedger._unique_json_object)
            except ValueError:
                raise RuntimeError("invalid mission result JSON") from None
        if not isinstance(res, dict):
            raise RuntimeError("invalid mission result object")
        gate = res.get("pr_gate")
        if gate is None or gate == "":
            gate = {}
        if not isinstance(gate, dict):
            raise RuntimeError("invalid mission pr_gate object")
        return res, gate

    @staticmethod
    def _record(row: Dict[str, Any]) -> MissionRecord:
        res, gate = PlatformLedger._result_and_gate(row)
        ev = res.get("evidence") or {}
        if isinstance(ev, str):
            ev = {}
        report_id = None
        for src in (res, ev):
            for key in ("report_id", "report", "paper_report_id"):
                if isinstance(src, dict) and src.get(key):
                    report_id = src.get(key)
                    break
            if report_id:
                break
        return MissionRecord(
            mission_id=int(row["id"]) if row.get("id") is not None else None,
            status=str(row.get("status") or ""),
            # The approval API writes a JSON boolean. Text that looks true
            # is not an authoritative approval and must not bypass G1.
            accepted=res.get("accepted") is True,
            # Preserve the type boundary: stringifying arbitrary JSON turns
            # true, numbers, arrays and objects into apparent approvers.
            decided_by=(res["decided_by"] if isinstance(res.get("decided_by"), str)
                        else ""),
            checks_text=str(res.get("checks") or ""),
            report_id=report_id if isinstance(report_id, int) else None,
            pr_number=(int(gate["pr"]) if gate.get("pr") else None),
            repo=PlatformLedger._linked_repo(row, gate),
            # Preserve the approval marker before bounding the diagnostic note.
            # Leading whitespace must not hide a policy from G1 classification.
            notes=str(res.get("decision_note") or "").lstrip()[:200],
            # Bind the full raw note, including its type and presence, before
            # truncating the display value. Do not export the note itself.
            decision_note_sha256=hashlib.sha256(json.dumps(
                {"present": "decision_note" in res, "value": res.get("decision_note")},
                sort_keys=True, separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")).hexdigest(),
            evidence_head_commit=declared_sha(ev.get("head_commit")) if isinstance(ev, dict) else None,
            evidence_base_commit=declared_sha(ev.get("base_commit")) if isinstance(ev, dict) else None,
            # The refresh check compares MissionRecord snapshots. Bind the
            # actual evidence, not just its report ID or human-readable checks.
            # Keep raw evidence out of the audit snapshot.
            evidence_sha256=hashlib.sha256(json.dumps(
                {"present": "evidence" in res, "value": res.get("evidence")},
                sort_keys=True, separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")).hexdigest())

    def _build_index(self) -> Dict[str, Any]:
        # A concurrent insert/delete shifts OFFSET pages. Retry a detected
        # inconsistent read once; never cache or act on the mixed snapshot.
        for attempt in range(2):
            try:
                return self._scan_index()
            except _LedgerSnapshotChanged:
                if attempt:
                    raise
        raise AssertionError("unreachable ledger retry")

    def _scan_index(self) -> Dict[str, Any]:
        idx: Dict[str, Any] = {}
        latest_running: Dict[tuple, int] = {}
        unresolved_repo_prs: Dict[int, int] = {}
        snapshot_total = None
        scanned = 0
        previous_id = None
        for p in range(self.max_pages):
            d = self.get("/tensor/missions?limit=%d&offset=%d"
                         % (self.page, p * self.page))
            items = d.get("items")
            if not isinstance(items, list) or len(items) > self.page:
                raise RuntimeError("invalid mission ledger page")
            total = d.get("total")
            if type(total) is not int or total < 0:
                raise RuntimeError("invalid mission ledger total")
            if snapshot_total is None:
                snapshot_total = total
            if (total != snapshot_total or
                    len(items) != min(self.page, max(0, total - p * self.page))):
                raise _LedgerSnapshotChanged("mission ledger pagination changed")
            scanned += len(items)
            if not items:
                break
            for row in items:
                if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] <= 0:
                    raise RuntimeError("invalid mission ledger row identity")
                if previous_id is not None and row["id"] >= previous_id:
                    raise _LedgerSnapshotChanged("mission ledger pagination changed")
                previous_id = row["id"]
                res, gate = self._result_and_gate(row)
                pr = gate.get("pr")
                # Only explicit legacy absence is unlinked; malformed falsey
                # values must not silently expose an older acceptance.
                if pr is None or (isinstance(pr, str) and pr == ""):
                    continue
                repo = self._linked_repo(row, gate)
                # GitHub repository names are case-insensitive; decimal PR
                # strings and integer PR numbers identify the same PR. Index
                # both consistently so a newer denial cannot be hidden by an alias.
                if (not isinstance(repo, str) or
                        not (type(pr) is int or
                             isinstance(pr, str) and re.fullmatch(r"[0-9]+", pr)) or
                        int(pr) <= 0):
                    raise RuntimeError("invalid linked PR identity")
                if not repo:
                    # A linked PR without a repository may be a newer denial.
                    # Do not guess the repo or discard it. Quarantine only the
                    # matching PR number, until a newer known record supersedes it.
                    unresolved_repo_prs[int(pr)] = max(
                        row["id"], unresolved_repo_prs.get(int(pr), 0))
                    continue
                key = "%s#%d" % (repo.lower(), int(pr))
                rec = self._record(row)
                # API orders by id DESC. Never let an older accepted task
                # overwrite a newer rejected/reopened task for the same PR.
                if rec.mission_id is None:
                    raise RuntimeError("linked mission missing id")
                prev = idx.get(key)
                if prev is None or rec.mission_id > prev.mission_id:
                    idx[key] = rec
                if rec.status == "running":
                    running_key = (repo, int(pr))
                    latest_running[running_key] = max(
                        rec.mission_id, latest_running.get(running_key, 0))
            if len(items) < self.page:
                break
        idx["__running__"] = latest_running
        idx["__unresolved_repo_prs__"] = unresolved_repo_prs
        idx["__scan_coverage__"] = scan_coverage(snapshot_total, scanned)
        return idx

    def index(self) -> Dict[str, Any]:
        if self._index is None:
            self._index = self._build_index()
        return self._index

    def find(self, repo: str, pr: int) -> Optional[MissionRecord]:
        idx = self.index()
        rec = idx.get("%s#%d" % (repo.lower(), int(pr)))
        unresolved = idx["__unresolved_repo_prs__"].get(int(pr), 0)
        if unresolved and (rec is None or unresolved >= rec.mission_id):
            raise RuntimeError("unresolved linked repository identity")
        # A valid descending prefix establishes the latest record when found,
        # but cannot establish that an unseen linked mission does not exist.
        if rec is None:
            require_complete_for_absence(idx.get("__scan_coverage__"))
        return rec

    def find_fresh(self, repo: str, pr: int) -> Optional[MissionRecord]:
        """Rebuild the authoritative index before an irreversible action."""
        self._index = None
        return self.find(repo, pr)

    # -- 回写 -------------------------------------------------------------
    def writeback(self, mission_id: int, state: str, repo: str, pr: int,
                  sha: Optional[str], note: str) -> Dict[str, Any]:
        r = self.post("/tensor/missions/%d/pr-gate" % int(mission_id),
                      {"state": state, "repo": repo, "pr": int(pr),
                       "sha": (sha or None), "note": note[:480]})
        from .writeback_receipt import confirmed_writeback

        ok = confirmed_writeback(r, mission_id=int(mission_id), state=state,
                                 repo=repo, pr=int(pr), sha=(sha or None))
        # An HTTP acknowledgement alone is not proof that the requested
        # mission/PR/commit was recorded. Preserve retry evidence on ambiguity.
        return {"ok": ok, "status": r.get("status") if isinstance(r, dict) else None,
                "mission_status": (r["json"]["status"] if ok else None),
                "error": "" if ok else "writeback_receipt_unconfirmed"}


def platform_from_env(**kw: Any) -> PlatformLedger:
    """从 agent.env 读平台凭据（值绝不写日志/审计）。"""
    env = dict(os.environ)
    for path in ("/srv/tensor/agent/agent.env",
                 os.path.join(os.path.dirname(__file__), "..", "..", ".env")):
        try:
            for line in open(path, "r", encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip(), v.strip())
        except OSError:
            continue
    base = env.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
    user = env.get("TENSOR_AGENT_USER") or env.get("ECO_ADMIN_USER") or ""
    pwd = env.get("TENSOR_AGENT_PASS") or env.get("ECO_ADMIN_PASS") or ""
    for path in ("/srv/tensor/agent/eco_admin.env",):
        if user and pwd:
            break
        try:
            for line in open(path, "r", encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip(), v.strip())
        except OSError:
            continue
    user = user or env.get("ECO_ADMIN_USER", "")
    pwd = pwd or env.get("ECO_ADMIN_PASS", "")
    return PlatformLedger(base, user, pwd, **kw)
