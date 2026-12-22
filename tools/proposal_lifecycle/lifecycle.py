"""提案生命周期账本与孤儿复活器。

职责
----
* 漏斗基线：池内唯一提案 → 节点匹配（Jaccard≥阈值）→ 播种/滞留
* 孤儿判定：滞留超期且无对应节点的提案 → 孤儿清单
* 复活判据：按 KPI 锚点/机器可算验收/点名消费者三问过滤
* 复算接口：两条独立 SQL 双算孤儿率

纪律：零领域语义；所有阈值/超时/判据来自 LifecycleConfig。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from sqlalchemy import and_, func, select, text
from sqlalchemy.engine import Engine

from tools.proposal_gate.config import GateConfig
from tools.proposal_gate.ledger import LedgerStore, LedgerRow
from tools.proposal_gate.sources import load_campaign_nodes
from tools.proposal_gate.textsim import best_match, normalize

from .config import LifecycleConfig


@dataclass(frozen=True)
class FunnelResult:
    """漏斗基线结果。"""

    total_proposals: int
    sown_count: int
    stagnant_count: int
    sown_proposals: list[dict[str, Any]]
    stagnant_proposals: list[dict[str, Any]]
    sql_trace: str


@dataclass(frozen=True)
class OrphanResult:
    """孤儿清单。"""

    orphans: list[dict[str, Any]]
    orphan_rate: float
    sql_trace: str


@dataclass(frozen=True)
class RevivalResult:
    """复活判据过滤结果。"""

    revived: list[dict[str, Any]]
    rejected: list[dict[str, Any]]
    criteria_details: list[dict[str, Any]]


@dataclass(frozen=True)
class LifecycleReport:
    """完整生命周期报告。"""

    funnel: FunnelResult
    orphans: OrphanResult
    revival: RevivalResult
    generated_at: str


def _load_proposals(store: LedgerStore, limit: int = 100_000) -> list[LedgerRow]:
    """加载池内提案（state='proposal'）。"""
    return store.rows(state="proposal", limit=limit)


def _match_proposals_to_nodes(
    proposals: list[LedgerRow],
    nodes: list[dict[str, Any]],
    cfg: LifecycleConfig,
    gate_cfg: GateConfig,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """将提案与节点匹配，返回 (sown, stagnant)。"""
    threshold = cfg.match_threshold
    sown: list[dict[str, Any]] = []
    stagnant: list[dict[str, Any]] = []

    node_candidates = [(str(n["id"]), n["text"]) for n in nodes]

    for row in proposals:
        blob = row.blob or ""
        # 提取关键文本：标题 + 摘要 + 验收标准
        text_parts = []
        if blob:
            try:
                data = json.loads(blob)
                text_parts.extend([
                    str(data.get("title", "")),
                    str(data.get("summary", "")),
                    str(data.get("acceptance_criteria", "")),
                    str(data.get("goal", "")),
                ])
            except (json.JSONDecodeError, TypeError):
                text_parts.append(blob)
        
        probe_text = "\n".join(text_parts).strip()
        if not probe_text:
            probe_text = blob[:500]

        best_key, best_res = best_match(probe_text, node_candidates, gate_cfg, threshold=threshold)
        
        entry = {
            "proposal_id": row.id,
            "sha256": row.sha256,
            "mission_id": row.mission_id,
            "at": row.at.isoformat() if row.at else None,
            "blob_len": len(blob),
        }
        
        if best_key is not None and best_res is not None:
            entry["matched_node_id"] = int(best_key)
            entry["match_score"] = best_res.score
            entry["match_jaccard"] = best_res.jaccard
            entry["match_containment"] = best_res.containment
            sown.append(entry)
        else:
            entry["matched_node_id"] = None
            entry["match_score"] = 0.0
            stagnant.append(entry)

    return sown, stagnant


def _identify_orphans(
    stagnant: list[dict[str, Any]],
    cfg: LifecycleConfig,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """识别孤儿：滞留超期且无对应节点的提案。"""
    if now is None:
        now = datetime.now(timezone.utc)
    
    timeout = timedelta(days=cfg.timeout_days)
    cutoff = now - timeout
    
    orphans = []
    for entry in stagnant:
        at = entry.get("at")
        if at is None:
            continue
        
        # 解析时间
        if isinstance(at, str):
            try:
                at_dt = datetime.fromisoformat(at)
            except ValueError:
                continue
        else:
            at_dt = at
        
        if at_dt < cutoff:
            orphans.append(entry)
    
    return orphans


def _apply_revival_criteria(
    orphans: list[dict[str, Any]],
    cfg: LifecycleConfig,
) -> RevivalResult:
    """应用复活判据三问过滤。"""
    kpi_keys = cfg.kpi_keys
    acceptance_pattern = cfg.acceptance_pattern
    consumer_pattern = cfg.consumer_pattern
    
    revived = []
    rejected = []
    criteria_details = []
    
    for orphan in orphans:
        blob = orphan.get("blob", "")
        text_parts = []
        if blob:
            try:
                data = json.loads(blob)
                text_parts.extend([
                    str(data.get("title", "")),
                    str(data.get("summary", "")),
                    str(data.get("acceptance_criteria", "")),
                    str(data.get("goal", "")),
                    str(data.get("kpi", "")),
                ])
            except (json.JSONDecodeError, TypeError):
                text_parts.append(blob)
        
        full_text = "\n".join(text_parts).lower()
        
        # 三问
        q1_kpi = any(k.lower() in full_text for k in kpi_keys)
        q2_acceptance = bool(re.search(acceptance_pattern, full_text, re.IGNORECASE))
        q3_consumer = bool(re.search(consumer_pattern, full_text, re.IGNORECASE))
        
        detail = {
            "proposal_id": orphan["proposal_id"],
            "sha256": orphan["sha256"],
            "q1_kpi_anchor": q1_kpi,
            "q2_machine_acceptance": q2_acceptance,
            "q3_named_consumer": q3_consumer,
            "can_revive": q1_kpi or q2_acceptance or q3_consumer,
        }
        criteria_details.append(detail)
        
        if q1_kpi or q2_acceptance or q3_consumer:
            revived.append({**orphan, **detail})
        else:
            rejected.append({**orphan, **detail})
    
    return RevivalResult(
        revived=revived,
        rejected=rejected,
        criteria_details=criteria_details,
    )


def run_lifecycle(
    store: LedgerStore,
    db_session: Any,
    cfg: LifecycleConfig,
    gate_cfg: GateConfig,
    *,
    node_limit: int = 5000,
    proposal_limit: int = 100_000,
    now: datetime | None = None,
) -> LifecycleReport:
    """执行完整生命周期分析。"""
    if now is None:
        now = datetime.now(timezone.utc)
    
    # 1. 加载提案
    proposals = _load_proposals(store, limit=proposal_limit)
    
    # 2. 加载节点
    nodes = load_campaign_nodes(db_session, gate_cfg, limit=node_limit)
    
    # 3. 匹配
    sown, stagnant = _match_proposals_to_nodes(proposals, nodes, cfg, gate_cfg)
    
    # 4. 孤儿识别
    orphans = _identify_orphans(stagnant, cfg, now)
    
    # 5. 复活判据
    revival = _apply_revival_criteria(orphans, cfg)
    
    # 6. 组装报告
    total = len(proposals)
    sown_count = len(sown)
    stagnant_count = len(stagnant)
    orphan_rate = len(orphans) / total if total else 0.0
    
    funnel = FunnelResult(
        total_proposals=total,
        sown_count=sown_count,
        stagnant_count=stagnant_count,
        sown_proposals=sown,
        stagnant_proposals=stagnant,
        sql_trace=f"proposals={total}, sown={sown_count}, stagnant={stagnant_count}",
    )
    
    orphans_result = OrphanResult(
        orphans=orphans,
        orphan_rate=orphan_rate,
        sql_trace=f"orphans={len(orphans)}, rate={orphan_rate:.4f}",
    )
    
    return LifecycleReport(
        funnel=funnel,
        orphans=orphans_result,
        revival=revival,
        generated_at=now.isoformat(),
    )


# ── SQL 复算接口 ──────────────────────────────────────────────────────────

def sql_orphan_rate_query(cfg: LifecycleConfig, gate_cfg: GateConfig) -> str:
    """生成孤儿率计算的 SQL（方案 A：账本半连接 + 节点判据全文匹配）。"""
    threshold = cfg.match_threshold
    timeout_days = cfg.timeout_days
    table = cfg.get("ledger.table", "proposal_gate_ledger")
    
    return f"""
    -- 方案 A：账本半连接 + 节点判据全文匹配
    WITH proposal_pool AS (
        SELECT id, sha256, mission_id, at, blob
        FROM {table}
        WHERE state = 'proposal'
    ),
    node_matches AS (
        SELECT 
            pp.id as proposal_id,
            cn.id as node_id,
            -- 简化 Jaccard 估算：共用词数 / 总词数（实际应使用 n-gram）
            COUNT(DISTINCT unnest(string_to_array(lower(pp.blob), ' '))) as proposal_words,
            COUNT(DISTINCT unnest(string_to_array(lower(cn.name), ' '))) as node_words
        FROM proposal_pool pp
        CROSS JOIN campaign_nodes cn
        WHERE pp.at < NOW() - INTERVAL '{timeout_days} days'
        GROUP BY pp.id, cn.id
    ),
    matched_proposals AS (
        SELECT DISTINCT proposal_id
        FROM node_matches
        WHERE proposal_words > 0 AND node_words > 0
        -- 实际应使用 similarity() 函数，此处用词重叠率近似
        AND (
            SELECT COUNT(*) FROM unnest(string_to_array(lower(blob), ' ')) w1
            JOIN unnest(string_to_array(lower(cn.name), ' ')) w2 ON w1 = w2
        ) * 1.0 / (proposal_words + node_words) >= {threshold}
    )
    SELECT 
        COUNT(pp.id) as total_proposals,
        COUNT(pp.id) - COUNT(mp.proposal_id) as orphan_count,
        ROUND(1.0 - COUNT(mp.proposal_id)::float / COUNT(pp.id), 4) as orphan_rate
    FROM proposal_pool pp
    LEFT JOIN matched_proposals mp ON pp.id = mp.proposal_id
    WHERE pp.at < NOW() - INTERVAL '{timeout_days} days';
    """


def sql_orphan_rate_query_v2(cfg: LifecycleConfig, gate_cfg: GateConfig) -> str:
    """生成孤儿率计算的 SQL（方案 B：节点判据全文匹配 + 超时过滤）。"""
    threshold = cfg.match_threshold
    timeout_days = cfg.timeout_days
    table = cfg.get("ledger.table", "proposal_gate_ledger")
    
    return f"""
    -- 方案 B：节点判据全文匹配 + 超时过滤
    WITH stale_proposals AS (
        SELECT id, sha256, mission_id, at, blob
        FROM {table}
        WHERE state = 'proposal'
        AND at < NOW() - INTERVAL '{timeout_days} days'
    ),
    best_matches AS (
        SELECT 
            sp.id as proposal_id,
            cn.id as node_id,
            -- 使用 pg_trgm 或自定义函数计算相似度
            similarity(lower(sp.blob), lower(cn.name)) as sim_score
        FROM stale_proposals sp
        CROSS JOIN campaign_nodes cn
    ),
    matched AS (
        SELECT proposal_id
        FROM best_matches
        WHERE sim_score >= {threshold}
    )
    SELECT 
        COUNT(sp.id) as total_stale,
        COUNT(sp.id) - COUNT(m.proposal_id) as orphan_count,
        ROUND(1.0 - COUNT(m.proposal_id)::float / COUNT(sp.id), 4) as orphan_rate
    FROM stale_proposals sp
    LEFT JOIN matched m ON sp.id = m.proposal_id;
    """
