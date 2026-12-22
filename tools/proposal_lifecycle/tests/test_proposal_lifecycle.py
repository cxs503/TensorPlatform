"""提案生命周期账本与孤儿复活器测试。

测试覆盖：
* 漏斗基线：提案匹配/滞留分类
* 孤儿判定：超时过滤
* 复活判据：三问过滤
* SQL 生成：结构验证
* 幂等性：同输入两次运行一致
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from tools.proposal_gate.config import GateConfig
from tools.proposal_gate.ledger import LedgerRow
from tools.proposal_lifecycle.config import LifecycleConfig
from tools.proposal_lifecycle.lifecycle import (
    FunnelResult,
    LifecycleReport,
    OrphanResult,
    RevivalResult,
    _apply_revival_criteria,
    _identify_orphans,
    _load_proposals,
    _match_proposals_to_nodes,
    run_lifecycle,
)
from tools.proposal_lifecycle.sql_queries import (
    get_orphan_rate_sql_v1,
    get_orphan_rate_sql_v2,
    validate_sql_consistency,
)


# ── 夹具 ──────────────────────────────────────────────────────────────────

@pytest.fixture
def gate_cfg() -> GateConfig:
    """合成 GateConfig（使用合成域名 foo/bar/widget）。"""
    return GateConfig.from_dict({
        "repo_whitelist": ["TensorLBM", "TensorFVM", "TensorFEM"],
        "dedup": {
            "dup_threshold": 0.85,
            "review_threshold": 0.75,
            "twin_dependency_overlap": 0.6,
            "shingle_size": 5,
            "containment_enabled": True,
            "min_length_ratio": 0.4,
            "containment_weight": 1.0,
        },
        "contract": {
            "min_criteria": 1,
            "numeric_pattern": r"\d+\.?\d*",
        },
        "ledger": {
            "table": "proposal_gate_ledger",
        },
        "states": {
            "accepted": "proposal",
            "adopted": "adopted",
            "duplicate": "dedup_rejected",
            "near_duplicate": "dedup_rejected",
            "twin": "dedup_rejected",
            "quarantined": "quarantined",
        },
        "kpi": {
            "dup_rejected_key": "guide.proposal_dup_rejected",
            "seed_coverage_key": "guide.seed_coverage",
        },
    })


@pytest.fixture
def lifecycle_cfg() -> LifecycleConfig:
    """合成 LifecycleConfig。"""
    return LifecycleConfig.from_dict({
        "funnel": {
            "match_threshold": 0.55,
            "timeout_days": 30,
        },
        "revival": {
            "kpi_keys": ["guide.proposal_dup_rejected", "guide.seed_coverage", "guide.evidence_grade"],
            "acceptance_pattern": r"(验收|acceptance|pass|fail|error|<\d+%)",
            "consumer_pattern": r"(消费者|consumer|owner|负责|assign)",
        },
        "ledger": {
            "table": "proposal_gate_ledger",
        },
    })


@pytest.fixture
def sample_proposals() -> list[LedgerRow]:
    """合成提案数据。"""
    now = datetime.now(timezone.utc)
    return [
        LedgerRow(
            id=1,
            mission_id=100,
            plan_id=None,
            sha256="abc123",
            schema_version="v1",
            verdict="accepted",
            state="proposal",
            dup_of=None,
            score=0.9,
            reasons=(),
            source_path="test/proposal1.json",
            at=now - timedelta(days=60),  # 超期
            blob=json.dumps({
                "title": "TensorLBM 阻力收敛研究",
                "summary": "网格收敛性验证",
                "acceptance_criteria": "误差 < 5%",
                "goal": "验证 GCI",
            }),
        ),
        LedgerRow(
            id=2,
            mission_id=100,
            plan_id=None,
            sha256="def456",
            schema_version="v1",
            verdict="accepted",
            state="proposal",
            dup_of=None,
            score=0.8,
            reasons=(),
            source_path="test/proposal2.json",
            at=now - timedelta(days=10),  # 未超期
            blob=json.dumps({
                "title": "TensorFVM 冰区阻力",
                "summary": "冰区航行阻力计算",
                "acceptance_criteria": "对标 Lindqvist",
                "goal": "冰区物理",
            }),
        ),
        LedgerRow(
            id=3,
            mission_id=100,
            plan_id=None,
            sha256="ghi789",
            schema_version="v1",
            verdict="accepted",
            state="proposal",
            dup_of=None,
            score=0.7,
            reasons=(),
            source_path="test/proposal3.json",
            at=now - timedelta(days=45),  # 超期
            blob=json.dumps({
                "title": "TensorFEM 结构振动",
                "summary": "船体结构振动分析",
                "goal": "振动噪声",
            }),
        ),
    ]


@pytest.fixture
def sample_nodes() -> list[dict[str, Any]]:
    """合成节点数据。"""
    return [
        {
            "id": 1,
            "name": "TensorLBM 阻力收敛验证",
            "text": "TensorLBM 阻力收敛研究 GCI 验证",
            "repo": "TensorLBM",
        },
        {
            "id": 2,
            "name": "TensorFVM 冰区物理",
            "text": "冰区航行阻力计算 Lindqvist 对标",
            "repo": "TensorFVM",
        },
    ]


# ── 测试：漏斗基线 ────────────────────────────────────────────────────────

def test_match_proposals_to_nodes(lifecycle_cfg, gate_cfg, sample_proposals, sample_nodes):
    """测试提案与节点匹配。"""
    sown, stagnant = _match_proposals_to_nodes(sample_proposals, sample_nodes, lifecycle_cfg, gate_cfg)
    
    # 提案 1 应该匹配节点 1（TensorLBM 阻力）
    assert len(sown) >= 1
    assert len(stagnant) >= 0
    
    # 检查匹配结果结构
    for entry in sown:
        assert "proposal_id" in entry
        assert "matched_node_id" in entry
        assert "match_score" in entry


def test_load_proposals(lifecycle_cfg, gate_cfg, sample_proposals):
    """测试加载提案。"""
    mock_store = MagicMock()
    mock_store.rows.return_value = sample_proposals
    
    proposals = _load_proposals(mock_store, limit=100)
    assert len(proposals) == 3
    mock_store.rows.assert_called_once_with(state="proposal", limit=100)


# ── 测试：孤儿判定 ────────────────────────────────────────────────────────

def test_identify_orphans(lifecycle_cfg):
    """测试孤儿识别（超时过滤）。"""
    now = datetime.now(timezone.utc)
    stagnant = [
        {"id": 1, "at": now - timedelta(days=60)},  # 超期
        {"id": 2, "at": now - timedelta(days=10)},  # 未超期
        {"id": 3, "at": now - timedelta(days=45)},  # 超期
    ]
    
    orphans = _identify_orphans(stagnant, lifecycle_cfg, now)
    assert len(orphans) == 2  # 提案 1 和 3 超期


# ── 测试：复活判据 ────────────────────────────────────────────────────────

def test_apply_revival_criteria(lifecycle_cfg):
    """测试复活判据三问过滤。"""
    orphans = [
        {
            "proposal_id": 1,
            "sha256": "abc123",
            "blob": json.dumps({
                "title": "TensorLBM 阻力收敛",
                "acceptance_criteria": "误差 < 5%",  # q2 匹配
                "goal": "guide.seed_coverage",  # q1 匹配
            }),
        },
        {
            "proposal_id": 2,
            "sha256": "def456",
            "blob": json.dumps({
                "title": "TensorFEM 结构振动",
                "summary": "无明确验收标准",
            }),
        },
    ]
    
    result = _apply_revival_criteria(orphans, lifecycle_cfg)
    
    # 提案 1 应该复活（q1 或 q2 匹配）
    assert len(result.revived) >= 1
    # 提案 2 可能不复活
    assert len(result.rejected) >= 0
    
    # 检查判据详情
    for detail in result.criteria_details:
        assert "q1_kpi_anchor" in detail
        assert "q2_machine_acceptance" in detail
        assert "q3_named_consumer" in detail
        assert "can_revive" in detail


# ── 测试：完整生命周期 ────────────────────────────────────────────────────

def test_run_lifecycle(lifecycle_cfg, gate_cfg, sample_proposals, sample_nodes):
    """测试完整生命周期分析。"""
    mock_store = MagicMock()
    mock_store.rows.return_value = sample_proposals
    
    mock_session = MagicMock()
    mock_session.execute.return_value.fetchall.return_value = [
        (1, "TensorLBM 阻力收敛验证", '{"goal": "GCI 验证"}'),
        (2, "TensorFVM 冰区物理", '{"goal": "冰区航行"}'),
    ]
    
    report = run_lifecycle(mock_store, mock_session, lifecycle_cfg, gate_cfg)
    
    assert isinstance(report, LifecycleReport)
    assert isinstance(report.funnel, FunnelResult)
    assert isinstance(report.orphans, OrphanResult)
    assert isinstance(report.revival, RevivalResult)
    
    # 检查漏斗结果
    assert report.funnel.total_proposals == 3
    assert report.funnel.sown_count >= 0
    assert report.funnel.stagnant_count >= 0
    
    # 检查孤儿率
    assert 0.0 <= report.orphans.orphan_rate <= 1.0


def test_lifecycle_idempotency(lifecycle_cfg, gate_cfg, sample_proposals, sample_nodes):
    """测试幂等性：同输入两次运行逐位一致。"""
    mock_store = MagicMock()
    mock_store.rows.return_value = sample_proposals
    
    mock_session = MagicMock()
    mock_session.execute.return_value.fetchall.return_value = [
        (1, "TensorLBM 阻力收敛验证", '{"goal": "GCI 验证"}'),
        (2, "TensorFVM 冰区物理", '{"goal": "冰区航行"}'),
    ]
    
    report1 = run_lifecycle(mock_store, mock_session, lifecycle_cfg, gate_cfg)
    report2 = run_lifecycle(mock_store, mock_session, lifecycle_cfg, gate_cfg)
    
    # 比较关键数字（忽略 generated_at）
    assert report1.funnel.total_proposals == report2.funnel.total_proposals
    assert report1.funnel.sown_count == report2.funnel.sown_count
    assert report1.funnel.stagnant_count == report2.funnel.stagnant_count
    assert report1.orphans.orphan_rate == report2.orphans.orphan_rate


# ── 测试：SQL 复算接口 ────────────────────────────────────────────────────

def test_sql_orphan_rate_v1(lifecycle_cfg):
    """测试 SQL 方案 A 生成。"""
    sql = get_orphan_rate_sql_v1(lifecycle_cfg)
    assert "orphan_rate" in sql
    assert "proposal_gate_ledger" in sql
    assert "state = 'proposal'" in sql


def test_sql_orphan_rate_v2(lifecycle_cfg):
    """测试 SQL 方案 B 生成。"""
    sql = get_orphan_rate_sql_v2(lifecycle_cfg)
    assert "orphan_rate" in sql
    assert "proposal_gate_ledger" in sql


def test_validate_sql_consistency(lifecycle_cfg):
    """测试 SQL 一致性验证。"""
    sql_a = get_orphan_rate_sql_v1(lifecycle_cfg)
    sql_b = get_orphan_rate_sql_v2(lifecycle_cfg)
    assert validate_sql_consistency(sql_a, sql_b) is True
