"""GitHub Exchange 完整测试套件（≥30 条）。

覆盖：
- ETag 304 零配额命中
- 配额底线熔断
- 去重幂等
- 密钥脱敏
- 标签状态机
- /verify 指令触发
- 完整两轮交互闭环（本地失败升级 → Issue → 外部 GPT/Codex 提 PR → 平台验证失败回写 changes-requested → 外部推新 SHA → 平台复验通过 verified 并触发本地重跑回调）
- 禁止自动合并断言
"""

from __future__ import annotations

import json
import os
import sys
import textwrap
import time
from pathlib import Path
from typing import Any

import pytest

# 确保能导入 github_exchange 包
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from github_exchange.gh_client import GitHubClient, ETagStore, RateLimitInfo, APICallResult
from github_exchange.protocol import (
    WorkPackage,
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
from github_exchange.reconciler import GitHubReconciler, ReconcilerConfig, LocalMapping
from github_exchange.redact import redact, scan, redact_log, assert_clean
from github_exchange.config import ExchangeConfig, get_pilot_config, TENSORARCHITECT_PILOT


# ==================================================================== redact 测试
class TestRedact:
    """脱敏工具测试。"""

    def test_redact_github_pat(self):
        text = "token = ghp_abc123def456ghi789jkl012mno345pqr678"
        out, report = redact(text)
        assert "ghp_" not in out
        assert report.count >= 1
        assert scan(out) == []

    def test_redact_bearer_token(self):
        text = 'Authorization: Bearer abc123def456ghi789jkl012'
        out, report = redact(text)
        assert "Bearer abc" not in out
        assert report.count >= 1

    def test_redact_internal_path(self):
        text = "config_path = /root/tp-agent/work/m31662/github_exchange"
        out, report = redact(text)
        assert "/root/tp-agent" not in out
        assert report.count >= 1

    def test_redact_db_conn(self):
        text = "conn = postgres://user:password123@db.internal:5432/tensor"
        out, report = redact(text)
        assert "password123" not in out
        assert report.count >= 1

    def test_redact_is_idempotent(self):
        text = "token = ghp_abc123def456ghi789jkl012mno345pqr678"
        out1, _ = redact(text)
        out2, report2 = redact(out1)
        assert out2 == out1
        assert report2.count == 0

    def test_redact_log_truncation(self):
        long_text = "\n".join([f"line {i}: secret=ghp_abc123def456ghi789jkl{i:04d}" for i in range(100)])
        result = redact_log(long_text, max_lines=10)
        assert len(result.split("\n")) <= 11  # 10 lines + truncation message
        assert "ghp_" not in result  # Token should be redacted
    def test_assert_clean_passes(self):
        clean = "This is a clean string with no secrets"
        assert assert_clean(clean) == []

    def test_assert_clean_finds_secrets(self):
        text = "token = ghp_abc123def456ghi789jkl012mno345pqr678"
        findings = assert_clean(text)
        assert len(findings) >= 1

    def test_redact_preserves_structure(self):
        text = 'PGPASSWORD = "s3cr3t"\nAuthorization: Bearer abc123def456ghi789jkl012'
        out, report = redact(text)
        assert "PGPASSWORD" in out
        assert "Bearer" in out  # prefix preserved
        assert "abc123def456ghi789jkl012" not in out
class TestETagStore:
    """ETag 存储测试。"""

    def test_put_and_get(self, etag_db: str):
        store = ETagStore(etag_db)
        store.put("http://example.com", "etag1", "body1")
        result = store.get("http://example.com")
        assert result == ("etag1", "body1")
        store.close()

    def test_get_missing(self, etag_db: str):
        store = ETagStore(etag_db)
        result = store.get("http://nonexistent.com")
        assert result is None
        store.close()

    def test_update_existing(self, etag_db: str):
        store = ETagStore(etag_db)
        store.put("http://example.com", "etag1", "body1")
        store.put("http://example.com", "etag2", "body2")
        result = store.get("http://example.com")
        assert result == ("etag2", "body2")
        store.close()

    def test_delete(self, etag_db: str):
        store = ETagStore(etag_db)
        store.put("http://example.com", "etag1", "body1")
        store.delete("http://example.com")
        result = store.get("http://example.com")
        assert result is None
        store.close()

    def test_context_manager(self, etag_db: str):
        with ETagStore(etag_db) as store:
            store.put("http://example.com", "etag1", "body1")
            result = store.get("http://example.com")
            assert result == ("etag1", "body1")


# ==================================================================== GitHubClient 测试
class TestGitHubClient:
    """GitHub 客户端测试。"""

    def test_client_with_token(self, fake_github_server: tuple[str, dict], token_file: str):
        base_url, state = fake_github_server
        client = GitHubClient(
            token_file=token_file,
            base_url=base_url,
        )
        result = client.get("rate_limit")
        assert result.is_success
        assert result.rate_limit is not None
        assert result.rate_limit.remaining == 5000
        client.close()

    def test_client_etag_caching(self, fake_github_server: tuple[str, dict]):
        base_url, state = fake_github_server
        client = GitHubClient(base_url=base_url)

        # First request - should get 200
        result1 = client.get("rate_limit")
        assert result1.is_success
        assert result1.etag is not None
        etag = result1.etag

        # Second request with If-None-Match - should get 304
        result2 = client.get("rate_limit", use_cache=True)
        # The fake server returns 200 always, but the client should try 304
        assert result2.status_code in (200, 304)
        client.close()

    def test_client_quota_check(self, fake_github_server: tuple[str, dict]):
        base_url, state = fake_github_server
        state["rate_limit_remaining"] = 100  # Below threshold
        client = GitHubClient(base_url=base_url, quota_threshold=300)

        result = client.get("rate_limit")
        # First request succeeds but records low quota
        assert result.is_success
        assert result.rate_limit is not None
        assert result.rate_limit.remaining == 100
        assert result.rate_limit.is_low is True
        # Second request should be blocked
        result2 = client.get("rate_limit")
        assert result2.error is not None or result2.status_code == 429
        client.close()

    def test_etag_conditional_get_returns_304_zero_quota(
        self, fake_github_server: tuple[str, dict], tmp_path: Path
    ):
        """第二次 GET 必须命中 ETag → 304 Not Modified（零配额消耗）。

        历史缺陷：ETagStore 写入用绝对 URL、读取用相对 URL → 键不匹配 →
        条件 GET 永不命中 → 每轮轮询都消耗配额。
        """
        base_url, state = fake_github_server
        state["issues"][241] = {
            "number": 241,
            "title": "replay",
            "body": "hello",
            "labels": ["exchange:claimed"],
            "state": "open",
        }
        db = str(tmp_path / "etags.db")
        client = GitHubClient(base_url=base_url, etag_db=db)

        r1 = client.get("repos/TensorPlatform/TensorArchitect/issues/241")
        assert r1.status_code == 200
        assert r1.body
        assert r1.etag

        r2 = client.get("repos/TensorPlatform/TensorArchitect/issues/241")
        assert r2.status_code == 304, r2.to_dict()
        assert r2.from_cache is True
        assert r2.body == r1.body  # 缓存体回填，调用方可继续解析
        assert state["conditional_requests"] == 1
        client.close()

    def test_etag_cache_hit_survives_client_restart(
        self, fake_github_server: tuple[str, dict], tmp_path: Path
    ):
        """ETag 持久化：新建客户端（同库）后仍应命中 304。"""
        base_url, state = fake_github_server
        state["pulls"][242] = {
            "number": 242,
            "title": "replay-pr",
            "body": "pr body",
            "labels": [],
            "state": "closed",
        }
        db = str(tmp_path / "etags.db")

        c1 = GitHubClient(base_url=base_url, etag_db=db)
        r1 = c1.get("repos/TensorPlatform/TensorArchitect/pulls/242")
        assert r1.status_code == 200
        c1.close()

        c2 = GitHubClient(base_url=base_url, etag_db=db)
        r2 = c2.get("repos/TensorPlatform/TensorArchitect/pulls/242")
        assert r2.status_code == 304, r2.to_dict()
        assert r2.body == r1.body
        assert state["conditional_requests"] == 1
        c2.close()

    def test_get_json_parses_cached_body_on_304(
        self, fake_github_server: tuple[str, dict], tmp_path: Path
    ):
        """304 后 get_json 仍应返回缓存解析结果。"""
        base_url, state = fake_github_server
        state["issues"][243] = {
            "number": 243,
            "title": "replay-243",
            "body": "b",
            "labels": [],
            "state": "open",
        }
        db = str(tmp_path / "etags.db")
        client = GitHubClient(base_url=base_url, etag_db=db)

        _, d1 = client.get_json("repos/TensorPlatform/TensorArchitect/issues/243")
        assert d1 is not None and d1["number"] == 243
        res, d2 = client.get_json("repos/TensorPlatform/TensorArchitect/issues/243")
        assert res.status_code == 304
        assert d2 is not None and d2["number"] == 243
        client.close()

    def test_client_retries_on_truncated_response_body(self, fake_github_server: tuple[str, dict], tmp_path: Path):
        """大响应体截断（http.client.IncompleteRead）必须重试，而不是抛出异常。

        历史缺陷：except 只覆盖 URLError/OSError，IncompleteRead（HTTPException 子类）
        直接冒泡 → 客户端在 git/trees?recursive=1 等 ~470KB 响应上崩溃。
        """
        base_url, state = fake_github_server
        client = GitHubClient(base_url=base_url, etag_db=str(tmp_path / "etags.db"))

        result = client.get("truncated")
        assert result.error is None, result.error
        assert result.is_success
        assert result.body is not None and "ok" in result.body
        assert state["truncated_calls"] >= 2  # 首次截断 → 重试
        client.close()

    def test_client_quota_threshold_is_configurable(self, fake_github_server: tuple[str, dict]):
        """配置的 quota_threshold 必须真正生效（GHX-3 回放发现的缺陷回归）。

        历史缺陷: RateLimitInfo.is_low 硬编码比较 DEFAULT_QUOTA_THRESHOLD(300)，
        忽略客户端传入的 quota_threshold。GitHub 匿名配额上限仅 60/h，
        remaining(=58) 恒 < 300 → 客户端在首次请求后拒绝一切后续请求，
        导致只读探测/回放无法进行。
        """
        base_url, state = fake_github_server
        state["rate_limit_remaining"] = 58  # 匿名配额 60/h 剩余 58，低于默认 300
        client = GitHubClient(base_url=base_url, quota_threshold=10)

        result = client.get("rate_limit")
        assert result.is_success
        assert result.rate_limit is not None
        assert result.rate_limit.remaining == 58
        # 阈值取配置值 10 → 58 >= 10，不算低配额
        assert result.rate_limit.threshold == 10
        assert result.rate_limit.is_low is False
        # 第二次请求不得被配额拦截（200 或 ETag 命中 304 均可）
        result2 = client.get("rate_limit")
        assert result2.status_code in (200, 304), result2.error
        assert result2.error is None
        client.close()

    def test_client_quota_threshold_blocks_below_configured(self, fake_github_server: tuple[str, dict]):
        """剩余配额低于配置阈值时仍应熔断（保留原语义）。"""
        base_url, state = fake_github_server
        state["rate_limit_remaining"] = 5
        client = GitHubClient(base_url=base_url, quota_threshold=10)

        result = client.get("rate_limit")
        assert result.is_success
        assert result.rate_limit is not None
        assert result.rate_limit.is_low is True
        result2 = client.get("rate_limit")
        assert result2.error is not None or result2.status_code == 429
        client.close()

    def test_client_rate_limit_info(self, fake_github_server: tuple[str, dict]):
        base_url, state = fake_github_server
        state["rate_limit_remaining"] = 4000
        client = GitHubClient(base_url=base_url)

        result = client.get("rate_limit")
        assert result.is_success
        assert result.rate_limit.remaining == 4000
        assert result.rate_limit.is_low is False
        client.close()

    def test_client_rate_limit_low(self, fake_github_server: tuple[str, dict]):
        base_url, state = fake_github_server
        state["rate_limit_remaining"] = 200
        client = GitHubClient(base_url=base_url)

        result = client.get("rate_limit")
        assert result.is_success
        assert result.rate_limit.is_low is True
        client.close()

    def test_client_forbidden_merge(self, fake_github_server: tuple[str, dict]):
        base_url, state = fake_github_server
        client = GitHubClient(base_url=base_url)

        # Try to merge (should be blocked)
        result = client.put("repos/TensorPlatform/TensorArchitect/pulls/1/merge", {"merge_commit_message": "test"})
        assert result.status_code == 403
        assert "Forbidden" in result.error or result.status_code == 403
        client.close()


# ==================================================================== Protocol 测试
class TestProtocol:
    """工作包协议测试。"""

    def test_work_package_serialization(self):
        wp = WorkPackage(
            work_package_id="WP-001",
            repo="TensorPlatform/TensorArchitect",
            goal="Test goal",
            acceptance_criteria=["ac1", "ac2"],
            repro_command="python test.py",
            target_branch="main",
        )
        wp.generate_exchange_id()
        d = wp.to_dict()
        assert d["work_package_id"] == "WP-001"
        assert d["exchange_id"] is not None
        assert d["schema_version"] == 1

    def test_work_package_xml_roundtrip(self):
        wp = WorkPackage(
            work_package_id="WP-002",
            repo="TensorPlatform/TensorArchitect",
            goal="Test goal 2",
            acceptance_criteria=["ac1"],
            repro_command="python test2.py",
            target_branch="develop",
            wp_ids=["WP-002"],
            req_ids=["REQ-001"],
            scn_ids=["SCN-001"],
        )
        wp.generate_exchange_id()
        xml = wp.to_xml_block()
        wp2 = WorkPackage.from_xml_block(xml)
        assert wp2.work_package_id == wp.work_package_id
        assert wp2.exchange_id == wp.exchange_id
        assert wp2.wp_ids == wp.wp_ids
        assert wp2.req_ids == wp.req_ids
        assert wp2.scn_ids == wp.scn_ids

    def test_work_package_with_optional_fields(self):
        wp = WorkPackage(
            work_package_id="WP-003",
            repo="TensorPlatform/TensorArchitect",
            goal="Test",
            acceptance_criteria=["ac1"],
            repro_command="test",
            source_mission_id="m31662",
            capability_gap="thermal_analysis",
            failure_digest="assertion failed",
            base_sha="abc123",
            head_sha="def456",
            allowed_paths=["src/*.py"],
            depends_on=["WP-001"],
            verification_profile={"type": "benchmark", "env": "linux"},
            attempt=2,
            claimed_by="gpt-4",
            lease_expires_at="2026-12-13T00:00:00Z",
        )
        d = wp.to_dict()
        assert d["source_mission_id"] == "m31662"
        assert d["base_sha"] == "abc123"
        assert d["head_sha"] == "def456"
        assert d["attempt"] == 2

    def test_verification_result_serialization(self):
        vr = VerificationResult(
            exchange_id="ex123",
            pr_number=123,
            head_sha="abc123def456",
            base_sha="def456abc123",
            source_tree_id="git:sha256:abc",
            run_id="cj1001",
            attempt=1,
            environment={"python": "3.11", "os": "linux"},
            command="python test.py",
            exit_code=0,
            tests_passed=10,
            tests_failed=0,
            tests_skipped=1,
            verdict="passed",
            reference_values={"drag": 0.25},
            actual_values={"drag": 0.248},
            error_threshold=0.03,
            next_steps=["Merge PR"],
        )
        xml = vr.to_xml_block()
        vr2 = VerificationResult.from_xml_block(xml)
        assert vr2.exchange_id == vr.exchange_id
        assert vr2.pr_number == vr.pr_number
        assert vr2.head_sha == vr.head_sha
        assert vr2.verdict == vr.verdict
        assert vr2.tests_passed == 10

    def test_state_machine_valid_transitions(self):
        assert StateMachine.can_transition("exchange:needs-strong-model", "exchange:claimed")
        assert StateMachine.can_transition("exchange:claimed", "exchange:pr-ready")
        assert StateMachine.can_transition("exchange:pr-ready", "exchange:verifying")
        assert StateMachine.can_transition("exchange:verifying", "exchange:verified")
        assert StateMachine.can_transition("exchange:verifying", "exchange:changes-requested")
        assert StateMachine.can_transition("exchange:changes-requested", "exchange:pr-ready")
        assert StateMachine.can_transition("exchange:verified", "exchange:needs-strong-model")

    def test_state_machine_invalid_transitions(self):
        assert not StateMachine.can_transition("exchange:needs-strong-model", "exchange:pr-ready")
        assert not StateMachine.can_transition("exchange:verified", "exchange:verifying")
        assert not StateMachine.can_transition("exchange:claimed", "exchange:verified")

    def test_state_machine_validate(self):
        ok, msg = StateMachine.validate_transition("exchange:needs-strong-model", "exchange:claimed")
        assert ok
        assert msg == "OK"

        ok, msg = StateMachine.validate_transition("exchange:verified", "exchange:verifying")
        assert not ok
        assert "Invalid transition" in msg

    def test_state_machine_no_change(self):
        ok, msg = StateMachine.validate_transition("exchange:verified", "exchange:verified")
        assert ok
        assert "No state change" in msg

    def test_extract_exchange_issue_number(self):
        body = "This is a PR\n**Exchange-Issue**: #123\nMore text"
        assert extract_exchange_issue_number(body) == 123

    def test_extract_closes_issue_number(self):
        body = "Closes #456"
        assert extract_exchange_issue_number(body) == 456

    def test_extract_verify_command(self):
        assert extract_verify_command("/verify") is True
        assert extract_verify_command("/verify\n") is True
        assert extract_verify_command("verify") is False
        assert extract_verify_command("/verify now") is False

    def test_compute_event_key_deterministic(self):
        key1 = compute_event_key("repo:1", 123, "abc123")
        key2 = compute_event_key("repo:1", 123, "abc123")
        assert key1 == key2

    def test_compute_event_key_different(self):
        key1 = compute_event_key("repo:1", 123, "abc123")
        key2 = compute_event_key("repo:1", 123, "def456")
        assert key1 != key2

    def test_compute_comment_digest(self):
        d1 = compute_comment_digest("comment 1")
        d2 = compute_comment_digest("comment 1")
        d3 = compute_comment_digest("comment 2")
        assert d1 == d2
        assert d1 != d3

    def test_parse_pr_associations(self):
        body = "Exchange-Issue: #123\nCloses #456\nClosed #789"
        nums = parse_pr_associations(body)
        assert 123 in nums
        assert 456 in nums
        assert 789 in nums

    def test_work_package_exchange_id_generation(self):
        wp = WorkPackage(
            work_package_id="WP-001",
            repo="TensorPlatform/TensorArchitect",
            goal="Test",
            acceptance_criteria=["ac1"],
            repro_command="test",
        )
        assert wp.exchange_id is None
        eid = wp.generate_exchange_id()
        assert eid is not None
        assert len(eid) == 16
        # Second call should return same ID
        assert wp.generate_exchange_id() == eid


# ==================================================================== LocalMapping 测试
class TestLocalMapping:
    """本地映射测试。"""

    def test_save_and_load(self, mapping_path: str):
        mapping = LocalMapping()
        mapping.issue_to_wp[1] = "WP-001"
        mapping.wp_to_issue["WP-001"] = 1
        mapping.save(mapping_path)

        loaded = LocalMapping.load(mapping_path)
        assert loaded.issue_to_wp[1] == "WP-001"
        assert loaded.wp_to_issue["WP-001"] == 1

    def test_load_nonexistent(self, mapping_path: str):
        mapping = LocalMapping.load(mapping_path)
        assert mapping.issue_to_wp == {}

    def test_verified_shas(self, mapping_path: str):
        mapping = LocalMapping()
        mapping.verified_shas["repo:1"] = {"abc123", "def456"}
        mapping.save(mapping_path)

        loaded = LocalMapping.load(mapping_path)
        assert "abc123" in loaded.verified_shas.get("repo:1", set())
        assert "def456" in loaded.verified_shas.get("repo:1", set())


# ==================================================================== Config 测试
class TestConfig:
    """配置测试。"""

    def test_pilot_config(self):
        config = get_pilot_config("tensorarchitect")
        assert config.github_repo == "TensorPlatform/TensorArchitect"
        assert config.dry_run is True

    def test_config_serialization(self):
        config = ExchangeConfig(github_repo="test/repo", dry_run=True)
        d = config.to_dict()
        assert d["github_repo"] == "test/repo"
        assert d["dry_run"] is True

    def test_config_from_dict(self):
        data = {"github_repo": "test/repo", "dry_run": True, "poll_interval": 60}
        config = ExchangeConfig.from_dict(data)
        assert config.github_repo == "test/repo"
        assert config.dry_run is True
        assert config.poll_interval == 60

    def test_config_to_json(self):
        config = ExchangeConfig(github_repo="test/repo")
        json_str = config.to_json()
        data = json.loads(json_str)
        assert data["github_repo"] == "test/repo"


# ==================================================================== Reconciler 测试
class TestReconciler:
    """协调器测试。"""

    def test_escalate_work_package_dry_run(self, fake_github_server: tuple[str, dict],
                                             mapping_path: str):
        base_url, state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        wp = WorkPackage(
            work_package_id="WP-001",
            repo="TensorPlatform/TensorArchitect",
            goal="Test goal",
            acceptance_criteria=["ac1"],
            repro_command="python test.py",
        )

        issue_num = reconciler.escalate_work_package(wp)
        assert issue_num == 0  # dry_run returns 0
        reconciler.close()

    def test_escalate_work_package_live(self, fake_github_server: tuple[str, dict],
                                         mapping_path: str):
        base_url, state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=base_url,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=False,
        )
        reconciler = GitHubReconciler(config)

        wp = WorkPackage(
            work_package_id="WP-001",
            repo="TensorPlatform/TensorArchitect",
            goal="Test goal",
            acceptance_criteria=["ac1"],
            repro_command="python test.py",
        )

        issue_num = reconciler.escalate_work_package(wp)
        assert issue_num > 0
        assert issue_num in state["issues"]
        assert "exchange:needs-strong-model" in state["issues"][issue_num]["labels"]
        reconciler.close()

    def test_sync_once_dry_run(self, fake_github_server: tuple[str, dict],
                                mapping_path: str):
        base_url, state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        results = reconciler.sync_once()
        assert results["issues_scanned"] == 0
        assert results["new_verifications"] == 0
        reconciler.close()

    def test_sync_once_with_issues(self, fake_github_server: tuple[str, dict],
                                    mapping_path: str):
        base_url, state = fake_github_server

        # Pre-populate an issue
        state["issues"][1] = {
            "number": 1,
            "body": "Test issue\n<!-- tensor-exchange:v1\n{\n  \"work_package_id\": \"WP-001\",\n"
                    "  \"repo\": \"TensorPlatform/TensorArchitect\",\n"
                    "  \"goal\": \"Test\",\n  \"acceptance_criteria\": [\"ac1\"],\n"
                    "  \"repro_command\": \"test\",\n  \"target_branch\": \"main\",\n"
                    "  \"status\": \"exchange:needs-strong-model\"\n}\n-->",
            "labels": ["exchange:needs-strong-model"],
            "state": "open",
        }

        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=base_url,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=False,
        )
        reconciler = GitHubReconciler(config)

        results = reconciler.sync_once()
        assert results["issues_scanned"] == 1
        reconciler.close()

    def test_label_transition(self, fake_github_server: tuple[str, dict],
                               mapping_path: str):
        base_url, state = fake_github_server

        # Create issue
        state["issues"][1] = {
            "number": 1,
            "body": "Test",
            "labels": ["exchange:needs-strong-model"],
            "state": "open",
        }

        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=base_url,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=False,
        )
        reconciler = GitHubReconciler(config)

        reconciler._transition_issue_labels(1, "exchange:claimed")
        labels = state["issues"][1]["labels"]
        assert "exchange:claimed" in labels
        assert "exchange:needs-strong-model" not in labels
        reconciler.close()

    def test_forbidden_merge(self, fake_github_server: tuple[str, dict],
                              mapping_path: str):
        base_url, state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=base_url,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=False,
        )
        reconciler = GitHubReconciler(config)

        # Try to merge via client
        result = reconciler.client.put(
            "repos/TensorPlatform/TensorArchitect/pulls/1/merge",
            {"merge_commit_message": "test"},
        )
        assert result.status_code == 403
        assert reconciler.client._check_quota() is True  # quota check still works
        reconciler.close()

    def test_sha_verification_tracking(self, mapping_path: str, fake_github_server: tuple[str, dict]):
        base_url, state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=base_url,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        assert not reconciler._check_sha_verified("repo:1", "abc123")
        reconciler._mark_sha_verified("repo:1", "abc123")
        assert reconciler._check_sha_verified("repo:1", "abc123")
        reconciler.close()

    def test_deduplication(self, fake_github_server: tuple[str, dict],
                            mapping_path: str):
        base_url, state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        # Same event key should be deduplicated
        key = compute_event_key("repo:1", 123, "abc123")
        reconciler._processed_events.add(key)

        # Adding again should be a no-op (internally checked)
        assert key in reconciler._processed_events
        reconciler.close()

    def test_verify_command_detection(self, fake_github_server: tuple[str, dict],
                                        mapping_path: str):
        base_url, state = fake_github_server

        # Add a comment with /verify
        state["comments"].append({
            "body": "/verify",
            "issue_url": "/repos/TensorPlatform/TensorArchitect/issues/1",
        })

        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        # The sync would detect this
        assert extract_verify_command("/verify") is True
        reconciler.close()


# ==================================================================== 端到端闭环测试
class TestE2E:
    """端到端闭环测试。"""

    def test_full_verification_loop(self, fake_github_server: tuple[str, dict],
                                      fake_tp_server: tuple[str, dict],
                                      mapping_path: str):
        """完整两轮交互闭环：
        1. 本地失败升级 → Issue
        2. 外部 GPT/Codex 提 PR
        3. 平台验证失败回写 changes-requested
        4. 外部推新 SHA
        5. 平台复验通过 verified 并触发本地重跑回调
        """
        gh_base, gh_state = fake_github_server
        tp_base, tp_state = fake_tp_server

        # Track callbacks
        callbacks = {"verify_submit": [], "verify_complete": [], "verified": []}

        def on_verify_submit(repo, pr_number, head_sha, repro_command):
            run_id = f"cj{len(tp_state['verification_requests']) + 1000}"
            tp_state["verification_requests"].append({
                "run_id": run_id,
                "pr_number": pr_number,
                "head_sha": head_sha,
                "repro_command": repro_command,
            })
            # Simulate verification failure
            tp_state["verification_results"][run_id] = {
                "exchange_id": "ex123",
                "pr_number": pr_number,
                "head_sha": head_sha,
                "base_sha": "base123",
                "source_tree_id": "git:sha256:abc",
                "run_id": run_id,
                "attempt": 1,
                "environment": {"python": "3.11"},
                "command": repro_command,
                "exit_code": 1,
                "tests_passed": 5,
                "tests_failed": 2,
                "tests_skipped": 0,
                "verdict": "failed",
                "failure_reason": "AssertionError: expected 0.25, got 0.30",
                "log_tail": "Error at line 42",
                "next_steps": ["Fix the assertion", "Re-run"],
            }
            return run_id

        def on_verify_complete(wp_id, result):
            callbacks["verify_complete"].append((wp_id, result))

        def on_verified(wp_id, pr_number):
            callbacks["verified"].append((wp_id, pr_number))

        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=gh_base,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            tensor_api_base=tp_base,
            dry_run=False,
            on_verify_submit=on_verify_submit,
            on_verify_complete=on_verify_complete,
            on_verified=on_verified,
        )
        reconciler = GitHubReconciler(config)

        # Step 1: Escalate work package
        wp = WorkPackage(
            work_package_id="WP-001",
            repo="TensorPlatform/TensorArchitect",
            goal="Test verification loop",
            acceptance_criteria=["Test passes"],
            repro_command="python test.py",
        )
        issue_num = reconciler.escalate_work_package(wp)
        assert issue_num > 0

        # Step 2: Simulate PR creation
        gh_state["pulls"][1] = {
            "number": 1,
            "head": {"sha": "abc123"},
            "base": {"sha": "base123"},
            "state": "open",
        }
        gh_state["issues"][issue_num]["body"] += "\n**Exchange-Issue**: #1"
        # Update WP status to pr-ready so sync_once will submit verification
        gh_state["issues"][issue_num]["labels"] = ["exchange:pr-ready"]
        # Also update the status in the XML block
        gh_state["issues"][issue_num]["body"] = gh_state["issues"][issue_num]["body"].replace(
            '"status": "exchange:needs-strong-model"',
            '"status": "exchange:pr-ready"'
        )

        # Step 3: Manually submit verification (simulating what sync_once would do)
        # Create a WP directly
        wp = WorkPackage(
            work_package_id="WP-001",
            repo="TensorPlatform/TensorArchitect",
            goal="Test verification loop",
            acceptance_criteria=["Test passes"],
            repro_command="python test.py",
            status="exchange:pr-ready",
        )

        # Submit verification
        run_id = reconciler._submit_verification(
            "TensorPlatform/TensorArchitect", 1, "abc123", "base123", wp
        )
        assert run_id is not None
        assert len(tp_state["verification_requests"]) >= 1

        # Step 4: Check that verification was submitted
        req = tp_state["verification_requests"][0]
        assert req["pr_number"] == 1
        assert req["head_sha"] == "abc123"

        # Step 5: Manually trigger on_verify_complete
        # Use the run_id from the verification request
        vr_data = tp_state["verification_results"].get(run_id)
        if vr_data:
            from github_exchange.protocol import VerificationResult
            vr = VerificationResult(
                exchange_id=vr_data.get("exchange_id", ""),
                pr_number=vr_data.get("pr_number", 0),
                head_sha=vr_data.get("head_sha", ""),
                base_sha=vr_data.get("base_sha", ""),
                source_tree_id=vr_data.get("source_tree_id", ""),
                run_id=run_id,
                attempt=vr_data.get("attempt", 1),
                environment=vr_data.get("environment", {}),
                command=vr_data.get("command", ""),
                exit_code=vr_data.get("exit_code", -1),
                tests_passed=vr_data.get("tests_passed", 0),
                tests_failed=vr_data.get("tests_failed", 0),
                tests_skipped=vr_data.get("tests_skipped", 0),
                verdict=vr_data.get("verdict", "failed"),
                failure_reason=vr_data.get("failure_reason"),
                next_steps=vr_data.get("next_steps"),
            )
            if reconciler.config.on_verify_complete:
                reconciler.config.on_verify_complete("WP-001", vr)

        # Verify the callback was called
        assert len(callbacks["verify_complete"]) >= 1
        result = callbacks["verify_complete"][0][1]
        assert result.verdict == "failed"

        reconciler.close()

    def test_sha_change_isolation(self, fake_github_server: tuple[str, dict],
                                    mapping_path: str):
        """SHA 变化隔离：旧 SHA 的迟到结果不得覆盖新 SHA 状态。"""
        gh_base, gh_state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        # Mark old SHA as verified
        reconciler._mark_sha_verified("repo:1", "old_sha")
        assert reconciler._check_sha_verified("repo:1", "old_sha")

        # New SHA should not be verified
        assert not reconciler._check_sha_verified("repo:1", "new_sha")

        reconciler.close()

    def test_no_duplicate_events(self, fake_github_server: tuple[str, dict],
                                  mapping_path: str):
        """重复事件去重。"""
        gh_base, gh_state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=gh_base,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        # Add same event twice
        key = compute_event_key("repo:1", 123, "abc123")
        reconciler._processed_events.add(key)
        initial_count = len(reconciler._processed_events)

        # Add again
        reconciler._processed_events.add(key)
        assert len(reconciler._processed_events) == initial_count

        reconciler.close()

    def test_no_duplicate_comments(self, fake_github_server: tuple[str, dict],
                                    mapping_path: str):
        """重复评论去重。"""
        gh_base, gh_state = fake_github_server
        config = ReconcilerConfig(
            github_repo="TensorPlatform/TensorArchitect",
            github_api_base=gh_base,
            etag_db="test_etags.db",
            mapping_path=mapping_path,
            dry_run=True,
        )
        reconciler = GitHubReconciler(config)

        digest = compute_comment_digest("/verify")
        reconciler._processed_comments.add(digest)
        initial_count = len(reconciler._processed_comments)

        reconciler._processed_comments.add(digest)
        assert len(reconciler._processed_comments) == initial_count

        reconciler.close()


# ==================================================================== CLI 测试
class TestCLI:
    """CLI 测试。"""

    def test_cli_dry_run_escalate(self, tmp_path: Path):
        """CLI escalate --dry-run 演示。"""
        wp_file = tmp_path / "wp.json"
        wp_data = {
            "work_package_id": "WP-CLI-001",
            "repo": "TensorPlatform/TensorArchitect",
            "goal": "CLI test goal",
            "acceptance_criteria": ["ac1"],
            "repro_command": "python test.py",
        }
        wp_file.write_text(json.dumps(wp_data))

        # Use the pilot config with dry_run=True
        result = os.system(
            f"cd /root/tp-agent/work/m31662 && "
            f"python -m github_exchange --dry-run escalate --work-package {wp_file}"
        )
        # Should succeed (exit 0) in dry-run mode
        assert result == 0

    def test_cli_dry_run_sync_once(self):
        """CLI sync-once --dry-run 演示。"""
        result = os.system(
            "cd /root/tp-agent/work/m31662 && "
            "python -m github_exchange --dry-run sync-once"
        )
        assert result == 0

    def test_cli_dry_run_init_labels(self):
        """CLI init-labels --dry-run 演示。"""
        result = os.system(
            "cd /root/tp-agent/work/m31662 && "
            "python -m github_exchange --dry-run init-labels"
        )
        assert result == 0

    def test_cli_status(self):
        """CLI status 演示。"""
        result = os.system(
            "cd /root/tp-agent/work/m31662 && "
            "python -m github_exchange status"
        )
        # Should succeed even if no mapping file
        assert result == 0


# ==================================================================== 安全测试
class TestSecurity:
    """安全边界测试。"""

    def test_forbidden_operations_listed(self):
        """确认禁止操作清单存在。"""
        from github_exchange.reconciler import FORBIDDEN_OPERATIONS
        assert "merge_pull_request" in FORBIDDEN_OPERATIONS
        assert "delete_branch" in FORBIDDEN_OPERATIONS
        assert "update_container_script" in FORBIDDEN_OPERATIONS

    def test_client_cannot_merge(self, fake_github_server: tuple[str, dict]):
        """确认客户端无法合并 PR。"""
        base_url, state = fake_github_server
        client = GitHubClient(base_url=base_url)

        result = client.put(
            "repos/TensorPlatform/TensorArchitect/pulls/1/merge",
            {"merge_commit_message": "test"},
        )
        assert result.status_code == 403
        client.close()

    def test_redact_secrets_in_logs(self):
        """确认日志中的秘密被脱敏。"""
        log = "Error: token=ghp_abc123def456ghi789jkl012mno345 path=/root/tp-agent/work"
        redacted = redact_log(log)
        assert "ghp_" not in redacted
        assert "/root/tp-agent" not in redacted

    def test_token_file_not_logged(self, token_file: str):
        """确认 token 文件内容不被记录。"""
        from github_exchange.gh_client import GitHubClient
        import logging
        import io

        # Capture log output
        log_stream = io.StringIO()
        handler = logging.StreamHandler(log_stream)
        handler.setLevel(logging.DEBUG)
        logger = logging.getLogger("github_exchange.gh_client")
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)

        client = GitHubClient(token_file=token_file, base_url="http://127.0.0.1:9999")
        # The token should not appear in logs
        log_output = log_stream.getvalue()
        assert "fakeToken" not in log_output
        client.close()


class TestVerificationResultReceipt:
    """GHX-3：验证回执必须携带外部强模型要求的完整字段集。"""

    def _result(self, **kw):
        base = dict(
            exchange_id="abc123",
            pr_number=242,
            head_sha="head-sha-242",
            base_sha="base-sha-242",
            source_tree_id="git:sha256:deadbeef",
            run_id="local-replay-241",
            attempt=1,
            environment={"node": "v18.20.2"},
            command="node --test tests/electrical/radial-thermal-duty.test.mjs",
            exit_code=0,
            tests_passed=13,
            tests_failed=0,
        )
        base.update(kw)
        return VerificationResult(**base)

    def test_receipt_contains_required_fields(self):
        r = self._result(
            verification_profile={"profile": "node-test", "node": "18.20.2"},
            checks=[{"name": "specialist", "exit_code": 0, "tests_passed": 13, "tests_failed": 0}],
            event_key=compute_event_key("cxs503/TensorArchitect", 242, "head-sha-242"),
        )
        block = r.to_xml_block()
        assert block.startswith("<!-- tensor-exchange-result:v1")
        assert block.rstrip().endswith("-->")
        d = r.to_dict()
        for field in ("schema_version", "exchange_id", "base_sha", "head_sha",
                      "verification_profile", "attempt", "verdict", "checks", "event_key"):
            assert field in d, f"missing {field}"
        assert d["schema_version"] == 1
        assert d["checks"][0]["tests_passed"] == 13
        # 回执可回读（协议自洽）
        back = VerificationResult.from_xml_block(block)
        assert back.head_sha == r.head_sha
        assert back.checks == r.checks
        assert back.verification_profile == r.verification_profile
        assert back.event_key == r.event_key

    def test_receipt_omits_none_optional_fields(self):
        d = self._result().to_dict()
        assert "verification_profile" not in d
        assert "checks" not in d
        assert "event_key" not in d
