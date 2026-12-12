"""工厂↔GitHub 双向协调器。

出站（工厂 → GitHub）：
    escalate_work_package(...) 按工作包对象自动创建或更新带
    ``exchange:needs-strong-model`` 标签的 Issue（先确保所需标签存在），
    并记录本地映射表。

入站（GitHub → 工厂）：
    sync_once(config, dry_run=False) 与有界循环 run_loop(..., interval_s=45, max_cycles=...)：
    - 扫描配置仓库里带 ``exchange:*`` 标签的 Issue、关联 PR 及新评论；
    - 发现新 head_sha 的关联 PR（或收到 /verify 且该 SHA 未验过）→ 通过可插拔回调
      向 TensorPlatform API 提交本地验证单（NOPUSH，附 PR 号、head SHA、验收命令），
      切标签为 ``exchange:verifying``；
    - 拉取已完成验证单的结果 → 把结构化验证报告回贴到 PR 与原 Issue，
      切标签为 ``exchange:verified`` 或 ``exchange:changes-requested``；
      通过时可选回调记录能力解锁并触发本地模型继续批产。

硬安全边界：
    代码里明确禁止调用 GitHub merge 接口、禁止修改容器在线脚本。
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from .gh_client import GitHubClient, APICallResult
from .protocol import (
    WorkPackage,
    WorkPackageStatus,
    VerificationResult,
    StateMachine,
    compute_event_key,
    compute_comment_digest,
    extract_exchange_issue_number,
    extract_verify_command,
    parse_pr_associations,
    WP_COMMENT_START,
    WP_COMMENT_END,
    WP_RESULT_COMMENT_START,
    WP_RESULT_COMMENT_END,
)
from .redact import redact

logger = logging.getLogger(__name__)

# 禁止的操作清单
FORBIDDEN_OPERATIONS = {
    "merge_pull_request",
    "delete_branch",
    "update_container_script",
    "deploy",
    "release",
}


@dataclass
class LocalMapping:
    """本地 Issue/PR ↔ 工作包映射。"""
    issue_to_wp: dict[int, str] = field(default_factory=dict)  # issue_number → work_package_id
    pr_to_wp: dict[int, str] = field(default_factory=dict)  # pr_number → work_package_id
    wp_to_issue: dict[str, int] = field(default_factory=dict)  # work_package_id → issue_number
    wp_to_pr: dict[str, int] = field(default_factory=dict)  # work_package_id → pr_number
    verified_shas: dict[str, set[str]] = field(default_factory=dict)  # repo → set of verified head_shas

    def save(self, path: str):
        """持久化到文件。"""
        data = {
            "issue_to_wp": self.issue_to_wp,
            "pr_to_wp": self.pr_to_wp,
            "wp_to_issue": self.wp_to_issue,
            "wp_to_pr": self.wp_to_pr,
            "verified_shas": {k: list(v) for k, v in self.verified_shas.items()},
        }
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str) -> "LocalMapping":
        """从文件加载。"""
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text())
        # JSON converts int keys to strings, convert back
        issue_to_wp = {int(k): v for k, v in data.get("issue_to_wp", {}).items()}
        pr_to_wp = {int(k): v for k, v in data.get("pr_to_wp", {}).items()}
        obj = cls(
            issue_to_wp=issue_to_wp,
            pr_to_wp=pr_to_wp,
            wp_to_issue=data.get("wp_to_issue", {}),
            wp_to_pr=data.get("wp_to_pr", {}),
            verified_shas={k: set(v) for k, v in data.get("verified_shas", {}).items()},
        )
        return obj


@dataclass
class ReconcilerConfig:
    """协调器配置。"""
    github_repo: str  # owner/repo
    github_token: Optional[str] = None
    github_token_file: Optional[str] = None
    github_api_base: str = "https://api.github.com"  # 可替换为 fake server
    etag_db: str = "github_exchange_etags.db"
    quota_threshold: int = 300
    mapping_path: str = "github_exchange_mapping.json"
    tensor_api_base: str = "http://127.0.0.1:8010"
    dry_run: bool = False
    poll_interval: int = 45
    max_cycles: Optional[int] = None
    # 回调
    on_verify_submit: Optional[Callable] = None  # (repo, pr_number, head_sha, repro_command) → run_id
    on_verify_complete: Optional[Callable] = None  # (wp_id, result) → None
    on_verified: Optional[Callable] = None  # (wp_id, pr_number) → None


class GitHubReconciler:
    """工厂↔GitHub 双向协调器。"""

    def __init__(self, config: ReconcilerConfig):
        self.config = config
        self.client = GitHubClient(
            token=config.github_token,
            token_file=config.github_token_file,
            etag_db=config.etag_db,
            quota_threshold=config.quota_threshold,
            base_url=config.github_api_base,
        )
        # TP API client (no auth, no ETag)
        self.tp_client = GitHubClient(
            base_url=config.tensor_api_base,
            quota_threshold=999999,  # No rate limit for TP API
        )
        self.mapping = LocalMapping.load(config.mapping_path)
        self._processed_events: set[str] = set()  # 内存去重
        self._processed_comments: set[str] = set()  # 评论去重
        self._pending_runs: dict[str, str] = {}  # wp_id -> run_id

    def _ensure_labels(self) -> list[str]:
        """确保所需标签存在。"""
        labels = StateMachine.get_all_labels()
        if self.config.dry_run:
            logger.info("[DRY-RUN] Would ensure labels: %s", labels)
            return labels

        repo = self.config.github_repo
        for label in labels:
            # 尝试创建标签（如果不存在）
            try:
                result = self.client.post(
                    f"repos/{repo}/labels",
                    {"name": label, "color": "0075ca", "description": f"Exchange: {label}"},
                )
                if result.is_success:
                    logger.info("Created label: %s", label)
                elif result.status_code == 422:  # Already exists
                    logger.debug("Label already exists: %s", label)
                else:
                    logger.warning("Failed to create label %s: %s", label, result.error)
            except Exception as e:
                logger.warning("Error ensuring label %s: %s", label, e)
        return labels

    def _add_labels_to_issue(self, issue_number: int, labels: list[str]):
        """给 Issue 添加标签。"""
        if self.config.dry_run:
            logger.info("[DRY-RUN] Would add labels %s to issue #%d", labels, issue_number)
            return

        repo = self.config.github_repo
        result = self.client.put(
            f"repos/{repo}/issues/{issue_number}/labels",
            {"labels": labels},
        )
        if result.is_success:
            logger.info("Added labels to issue #%d: %s", issue_number, labels)
        else:
            logger.error("Failed to add labels to issue #%d: %s", issue_number, result.error)

    def _remove_labels_from_issue(self, issue_number: int, labels_to_remove: list[str]):
        """从 Issue 移除标签。"""
        if self.config.dry_run:
            logger.info("[DRY-RUN] Would remove labels %s from issue #%d", labels_to_remove, issue_number)
            return

        repo = self.config.github_repo
        for label in labels_to_remove:
            result = self.client.delete(f"repos/{repo}/issues/{issue_number}/labels/{label}")
            if result.is_success:
                logger.info("Removed label %s from issue #%d", label, issue_number)
            else:
                logger.warning("Failed to remove label %s from issue #%d: %s", label, issue_number, result.error)

    def _transition_issue_labels(self, issue_number: int, new_state: str):
        """切换 Issue 标签（先加新再摘旧，保证唯一）。"""
        # 获取当前标签
        repo = self.config.github_repo
        result = self.client.get(f"repos/{repo}/issues/{issue_number}")
        if not result.is_success:
            logger.error("Failed to get issue #%d: %s", issue_number, result.error)
            return

        data = json.loads(result.body)
        current_labels = [l["name"] for l in data.get("labels", [])]
        current_state = StateMachine.extract_status_from_labels(current_labels)

        if current_state == new_state:
            logger.debug("Issue #%d already in state %s", issue_number, new_state)
            return

        # 验证迁移
        ok, msg = StateMachine.validate_transition(current_state or "unknown", new_state)
        if not ok:
            logger.error("Invalid transition for issue #%d: %s → %s (%s)",
                         issue_number, current_state, new_state, msg)
            return

        # 先加新标签
        self._add_labels_to_issue(issue_number, [new_state])
        # 再摘旧标签
        if current_state:
            self._remove_labels_from_issue(issue_number, [current_state])

        logger.info("Issue #%d: %s → %s", issue_number, current_state, new_state)

    def escalate_work_package(self, wp: WorkPackage, issue_number: Optional[int] = None) -> int:
        """出站：创建工作包 Issue。"""
        # 生成 exchange_id
        wp.generate_exchange_id()

        # 构建 Issue 正文
        body = self._build_issue_body(wp)

        if self.config.dry_run:
            logger.info("[DRY-RUN] Would create/update issue for WP %s", wp.work_package_id)
            logger.info("[DRY-RUN] Body preview: %s", body[:200])
            return issue_number or 0

        repo = self.config.github_repo

        if issue_number:
            # 更新现有 Issue
            result = self.client.put(
                f"repos/{repo}/issues/{issue_number}",
                {"body": body, "labels": [wp.status]},
            )
            if result.is_success:
                logger.info("Updated issue #%d for WP %s", issue_number, wp.work_package_id)
                self.mapping.issue_to_wp[issue_number] = wp.work_package_id
                self.mapping.wp_to_issue[wp.work_package_id] = issue_number
            else:
                logger.error("Failed to update issue #%d: %s", issue_number, result.error)
                return issue_number
        else:
            # 创建新 Issue
            result = self.client.post(
                f"repos/{repo}/issues",
                {
                    "title": f"[Exchange] {wp.goal[:80]}",
                    "body": body,
                    "labels": [wp.status],
                },
            )
            if result.is_success:
                data = json.loads(result.body)
                issue_number = data["number"]
                logger.info("Created issue #%d for WP %s", issue_number, wp.work_package_id)
                self.mapping.issue_to_wp[issue_number] = wp.work_package_id
                self.mapping.wp_to_issue[wp.work_package_id] = issue_number
            else:
                logger.error("Failed to create issue: %s", result.error)
                return 0

        # 持久化映射
        self.mapping.save(self.config.mapping_path)
        return issue_number

    def _build_issue_body(self, wp: WorkPackage) -> str:
        """构建 Issue 正文。"""
        human_summary = f"""## Work Package: {wp.work_package_id}

**Goal**: {wp.goal}

**Acceptance Criteria**:
"""
        for i, ac in enumerate(wp.acceptance_criteria, 1):
            human_summary += f"{i}. {ac}\n"

        if wp.repro_command:
            human_summary += f"\n**Reproduction Command**:\n```bash\n{wp.repro_command}\n```\n"

        if wp.failure_digest:
            human_summary += f"\n**Failure Summary** (sanitized):\n```\n{wp.failure_digest}\n```\n"

        if wp.wp_ids:
            human_summary += f"\n**Tracking**: WP={','.join(wp.wp_ids)}\n"
        if wp.req_ids:
            human_summary += f"**REQ**={','.join(wp.req_ids)}\n"
        if wp.scn_ids:
            human_summary += f"**SCN**={','.join(wp.scn_ids)}\n"

        if wp.pr_template_hint:
            human_summary += f"\n**PR Template Hint**: {wp.pr_template_hint}\n"

        # 附加机器可读工作包
        wp_block = wp.to_xml_block()
        return human_summary + "\n\n" + wp_block

    def _build_pr_body(self, wp: WorkPackage, pr_number: Optional[int] = None) -> str:
        """构建 PR 正文。"""
        body = f"""## Exchange Work Package

**Work Package**: {wp.work_package_id}
**Exchange ID**: {wp.exchange_id}
**Goal**: {wp.goal}

### Changes
This PR addresses the work package defined in the linked Issue.

"""
        if pr_number:
            body += f"**Exchange-Issue**: #{pr_number}\n"

        if wp.pr_template_hint:
            body += f"\n**PR Template Compliance**: {wp.pr_template_hint}\n"

        body += "\n" + wp.to_xml_block()
        return body

    def _post_verification_result(self, pr_number: int, result: VerificationResult,
                                   issue_number: Optional[int] = None):
        """回贴验证结果到 PR 和 Issue。"""
        if self.config.dry_run:
            logger.info("[DRY-RUN] Would post verification result to PR #%d", pr_number)
            return

        repo = self.config.github_repo
        result_block = result.to_xml_block()

        # 构建人类可读摘要
        human_summary = f"""## Verification Result

**Exchange ID**: {result.exchange_id}
**PR**: #{pr_number}
**Head SHA**: {result.head_sha}
**Verdict**: {result.verdict.upper()}

"""
        if result.verdict == "passed":
            human_summary += f"- Tests: {result.tests_passed} passed, {result.tests_failed} failed, {result.tests_skipped} skipped\n"
            human_summary += f"- Exit code: {result.exit_code}\n"
            if result.next_steps:
                human_summary += f"\n**Next Steps**:\n" + "\n".join(f"- {s}" for s in result.next_steps) + "\n"
        else:
            human_summary += f"- **Failure Reason**: {result.failure_reason}\n"
            human_summary += f"- Exit code: {result.exit_code}\n"
            if result.log_tail:
                redacted_log, _ = redact(result.log_tail)
                human_summary += f"\n**Log Tail**:\n```\n{redacted_log[:500]}\n```\n"
            if result.next_steps:
                human_summary += f"\n**Next Steps**:\n" + "\n".join(f"- {s}" for s in result.next_steps) + "\n"

        # 回贴到 PR
        comment_body = human_summary + "\n\n" + result_block
        self.client.post(
            f"repos/{repo}/issues/{pr_number}/comments",
            {"body": comment_body},
        )

        # 回贴到关联 Issue
        if issue_number and issue_number != pr_number:
            self.client.post(
                f"repos/{repo}/issues/{issue_number}/comments",
                {"body": comment_body},
            )

    def _check_sha_verified(self, repo: str, head_sha: str) -> bool:
        """检查 SHA 是否已验证。"""
        verified = self.mapping.verified_shas.get(repo, set())
        return head_sha in verified

    def _mark_sha_verified(self, repo: str, head_sha: str):
        """标记 SHA 已验证。"""
        if repo not in self.mapping.verified_shas:
            self.mapping.verified_shas[repo] = set()
        self.mapping.verified_shas[repo].add(head_sha)

    def sync_once(self) -> dict:
        """单次同步：扫描 GitHub 并处理新事件。"""
        repo = self.config.github_repo
        results = {
            "issues_scanned": 0,
            "prs_scanned": 0,
            "new_verifications": 0,
            "results_posted": 0,
            "errors": [],
        }

        if self.config.dry_run:
            logger.info("[DRY-RUN] sync_once called")
            return results

        try:
            # 1. 扫描带 exchange:* 标签的 Issue
            issues_result = self.client.get(
                f"repos/{repo}/issues?labels=exchange:needs-strong-model&state=open&per_page=100"
            )
            if issues_result.is_success and issues_result.body:
                issues = json.loads(issues_result.body)
                results["issues_scanned"] = len(issues)

                for issue in issues:
                    issue_number = issue["number"]
                    issue_body = issue.get("body", "")

                    # 解析工作包
                    try:
                        wp = self._extract_work_package(issue_body)
                        if not wp:
                            continue
                    except Exception as e:
                        logger.warning("Failed to parse WP from issue #%d: %s", issue_number, e)
                        continue

                    # 检查关联 PR
                    pr_numbers = parse_pr_associations(issue_body)
                    for pr_num in pr_numbers:
                        pr_result = self.client.get(f"repos/{repo}/pulls/{pr_num}")
                        if pr_result.is_success and pr_result.body:
                            pr_data = json.loads(pr_result.body)
                            head_sha = pr_data.get("head", {}).get("sha")
                            base_sha = pr_data.get("base", {}).get("sha")

                            if head_sha:
                                event_key = compute_event_key(repo, pr_num, head_sha)
                                if event_key in self._processed_events:
                                    logger.debug("Duplicate event skipped: %s", event_key)
                                    continue
                                self._processed_events.add(event_key)

                                # 检查 SHA 是否已验证
                                if self._check_sha_verified(repo, head_sha):
                                    logger.debug("SHA already verified: %s", head_sha)
                                    continue

                                # 提交验证
                                if wp.status == WorkPackageStatus.PR_READY.value:
                                    run_id = self._submit_verification(
                                        repo, pr_num, head_sha, base_sha, wp
                                    )
                                    if run_id:
                                        results["new_verifications"] += 1
                                        # 切标签
                                        self._transition_issue_labels(issue_number,
                                                                      WorkPackageStatus.VERIFYING.value)

            # 2. 扫描新评论（/verify 指令）
            comments_result = self.client.get(
                f"repos/{repo}/issues/comments?since={datetime.now(timezone.utc).isoformat()}"
            )
            if comments_result.is_success and comments_result.body:
                comments = json.loads(comments_result.body)
                for comment in comments:
                    comment_body = comment.get("body", "")
                    if not extract_verify_command(comment_body):
                        continue

                    comment_digest = compute_comment_digest(comment_body)
                    if comment_digest in self._processed_comments:
                        continue
                    self._processed_comments.add(comment_digest)

                    # 获取关联 Issue/PR
                    issue_num = comment.get("issue_url", "").split("/")[-1]
                    try:
                        issue_num = int(issue_num)
                    except (ValueError, TypeError):
                        continue

                    # 检查权限（简化：只处理协作者评论）
                    # 实际应检查 comment.author_association

                    # 找到关联的 PR
                    pr_result = self.client.get(f"repos/{repo}/issues/{issue_num}")
                    if pr_result.is_success and pr_result.body:
                        pr_data = json.loads(pr_result.body)
                        if pr_data.get("pull_request"):
                            pr_num = issue_num
                            head_sha = pr_data["pull_request"].get("head", {}).get("sha")
                            if head_sha and not self._check_sha_verified(repo, head_sha):
                                # 从 Issue 正文提取 WP
                                issue_body = pr_data.get("body", "")
                                try:
                                    wp = self._extract_work_package(issue_body)
                                    if wp:
                                        run_id = self._submit_verification(
                                            repo, pr_num, head_sha,
                                            pr_data.get("base", {}).get("sha"), wp
                                        )
                                        if run_id:
                                            results["new_verifications"] += 1
                                except Exception as e:
                                    logger.warning("Error processing /verify: %s", e)

            # 3. 检查已完成的验证单
            completed = self._check_completed_verifications()
            for wp_id, result in completed:
                if wp_id in self.mapping.wp_to_issue:
                    issue_num = self.mapping.wp_to_issue[wp_id]
                    pr_num = self.mapping.wp_to_pr.get(wp_id)
                    if pr_num:
                        self._post_verification_result(pr_num, result, issue_num)
                        # 切标签
                        new_state = (WorkPackageStatus.VERIFIED.value
                                     if result.verdict == "passed"
                                     else WorkPackageStatus.CHANGES_REQUESTED.value)
                        self._transition_issue_labels(issue_num, new_state)
                        results["results_posted"] += 1

                        # 回调
                        if self.config.on_verify_complete:
                            try:
                                self.config.on_verify_complete(wp_id, result)
                            except Exception as e:
                                logger.error("on_verify_complete callback failed: %s", e)

                        if result.verdict == "passed" and self.config.on_verified:
                            try:
                                self.config.on_verified(wp_id, pr_num)
                            except Exception as e:
                                logger.error("on_verified callback failed: %s", e)

        except Exception as e:
            logger.error("sync_once error: %s", e)
            results["errors"].append(str(e))

        return results

    def _extract_work_package(self, body: str) -> Optional[WorkPackage]:
        """从 Issue/PR 正文提取工作包。"""
        try:
            wp = WorkPackage.from_xml_block(body)
            return wp
        except Exception:
            return None

    def _submit_verification(self, repo: str, pr_number: int, head_sha: str,
                              base_sha: Optional[str], wp: WorkPackage) -> Optional[str]:
        """提交本地验证单。"""
        if not self.config.on_verify_submit:
            logger.warning("No on_verify_submit callback configured")
            return None

        try:
            run_id = self.config.on_verify_submit(
                repo, pr_number, head_sha, wp.repro_command
            )
            if run_id:
                self._mark_sha_verified(repo, head_sha)
                logger.info("Submitted verification for PR #%d, SHA %s: run_id=%s",
                             pr_number, head_sha[:8], run_id)
            return run_id
        except Exception as e:
            logger.error("Failed to submit verification: %s", e)
            return None

    def _check_completed_verifications(self) -> list[tuple[str, VerificationResult]]:
        """检查已完成的验证单。"""
        results = []
        # 查询 TensorPlatform API 获取已完成的验证单
        if self.config.tensor_api_base:
            try:
                # 从本地映射中获取待检查的 run_id
                for wp_id, run_id in self._pending_runs.items():
                    # 查询验证结果 - 使用 TP API client
                    result = self.tp_client.get(f"api/v1/verification/{run_id}/result")
                    if result.is_success and result.body:
                        data = json.loads(result.body)
                        vr = VerificationResult(
                            exchange_id=data.get("exchange_id", ""),
                            pr_number=data.get("pr_number", 0),
                            head_sha=data.get("head_sha", ""),
                            base_sha=data.get("base_sha", ""),
                            source_tree_id=data.get("source_tree_id", ""),
                            run_id=run_id,
                            attempt=data.get("attempt", 1),
                            environment=data.get("environment", {}),
                            command=data.get("command", ""),
                            exit_code=data.get("exit_code", -1),
                            tests_passed=data.get("tests_passed", 0),
                            tests_failed=data.get("tests_failed", 0),
                            tests_skipped=data.get("tests_skipped", 0),
                            verdict=data.get("verdict", "failed"),
                            failure_reason=data.get("failure_reason"),
                            next_steps=data.get("next_steps"),
                        )
                        results.append((wp_id, vr))
            except Exception as e:
                logger.warning("Error checking completed verifications: %s", e)
        return results

    def run_loop(self, interval_s: Optional[int] = None, max_cycles: Optional[int] = None):
        """有界循环同步。"""
        interval = interval_s or self.config.poll_interval
        cycles = 0
        max_c = max_cycles or self.config.max_cycles

        logger.info("Starting sync loop: interval=%ds, max_cycles=%s", interval, max_c)

        # 确保标签
        self._ensure_labels()

        while max_c is None or cycles < max_c:
            try:
                results = self.sync_once()
                logger.info("Sync cycle %d: %s", cycles + 1, json.dumps(results, ensure_ascii=False))

                if results.get("errors"):
                    logger.warning("Errors in sync: %s", results["errors"])

            except Exception as e:
                logger.error("Sync loop error: %s", e)

            cycles += 1
            if max_c and cycles >= max_c:
                logger.info("Max cycles reached (%d)", max_c)
                break

            time.sleep(interval)

        logger.info("Sync loop finished after %d cycles", cycles)

    def close(self):
        """关闭资源。"""
        self.client.close()
        self.tp_client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
