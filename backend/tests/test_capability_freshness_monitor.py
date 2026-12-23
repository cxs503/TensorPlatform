"""
能力台账新鲜度监控器 — 测试套件

验收判据验证：
C1 映射完整性：21 个能力全部有文件映射（21/21）
C2 变更检测：修改 resistance 相关文件 → resistance 能力自动标记 REVERIFY（检出率 100%）
C3 误报率：修改无关文件（如 frontend/） → 能力等级不变（误报 0/21）
C4 过期降级：人工将证据时间戳设为 91 天前 → 能力自动降为 WITHHELD（1/1 检出）
C5 降级可逆：重新运行审计通过后 → 能力恢复 REAL（1/1 恢复）
"""
from __future__ import annotations

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from services.capability_freshness_monitor import (
    CAPABILITY_FILE_MAP,
    DowngradeRecord,
    FreshnessMonitor,
    FreshnessReport,
    ChangeRecord,
    EVIDENCE_REAL,
    EVIDENCE_WITHHELD,
    EVIDENCE_REVERIFY,
)


# ── 测试夹具 ─────────────────────────────────────────────────────────


@pytest.fixture
def temp_ledger_path(tmp_path):
    """创建临时台账文件（使用 CAPABILITY_FILE_MAP 中的真实 ID）。"""
    capabilities = []
    for cap_id in CAPABILITY_FILE_MAP.keys():
        capabilities.append({
            "id": cap_id,
            "domain": "测试域",
            "claimed_level": EVIDENCE_REAL,
            "evidence": [],
            "last_verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
    ledger = {
        "schema_version": "2.0",
        "capabilities": capabilities,
    }
    path = tmp_path / "capability_ledger.json"
    path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    return path


@pytest.fixture
def monitor_with_temp_ledger(temp_ledger_path, tmp_path):
    """创建使用临时台账的 FreshnessMonitor。"""
    # 创建临时仓库根目录
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    # 初始化 git
    import subprocess
    subprocess.run(["git", "init"], cwd=repo_root, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=repo_root, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo_root, capture_output=True)
    # 创建初始提交
    (repo_root / "README.md").write_text("test", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_root, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo_root, capture_output=True)

    return FreshnessMonitor(
        repo_root=repo_root,
        ledger_path=temp_ledger_path,
        freshness_days=90,
    )


# ── C1: 映射完整性 ──────────────────────────────────────────────────


class TestC1MappingCompleteness:
    """验收判据 C1：21 个能力全部有文件映射。"""

    def test_all_21_capabilities_mapped(self):
        """验证 CAPABILITY_FILE_MAP 包含 21 个能力。"""
        assert len(CAPABILITY_FILE_MAP) == 21, f"Expected 21 capabilities, got {len(CAPABILITY_FILE_MAP)}"

    def test_each_capability_has_file_list(self):
        """验证每个能力都有非空文件列表。"""
        for cap_id, files in CAPABILITY_FILE_MAP.items():
            assert isinstance(files, list), f"{cap_id} files should be a list"
            assert len(files) > 0, f"{cap_id} should have at least one file"
            for f in files:
                assert f.startswith("backend/"), f"{f} should start with backend/"


# ── C2: 变更检测 ────────────────────────────────────────────────────


class TestC2ChangeDetection:
    """验收判据 C2：修改 resistance 相关文件 → resistance 能力自动标记 REVERIFY。"""

    def test_change_detection_triggers_reverify(self, monitor_with_temp_ledger, tmp_path):
        """验证修改 backend/services/resistance.py 会触发 calc.resistance 的 REVERIFY。"""
        # 创建模拟的 resistance 文件
        resistance_file = tmp_path / "repo" / "backend" / "services" / "resistance.py"
        resistance_file.parent.mkdir(parents=True, exist_ok=True)
        resistance_file.write_text("# resistance module", encoding="utf-8")

        # 创建 git 暂存并提交
        import subprocess
        subprocess.run(["git", "add", "backend/services/resistance.py"], cwd=tmp_path / "repo", capture_output=True)
        subprocess.run(["git", "commit", "-m", "add resistance"], cwd=tmp_path / "repo", capture_output=True)

        # 运行监控
        report = monitor_with_temp_ledger.run()

        # 验证：calc.resistance 应该被标记为 REVERIFY
        assert len(report.reverified_capabilities) > 0, "Expected at least one capability to be reverified"
        assert "calc.resistance" in report.reverified_capabilities, "calc.resistance should be in reverified list"

        # 验证台账更新
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        cap_res = next(c for c in ledger["capabilities"] if c["id"] == "calc.resistance")
        assert cap_res["claimed_level"] == EVIDENCE_REVERIFY, f"Expected REVERIFY, got {cap_res['claimed_level']}"


# ── C3: 误报率 ──────────────────────────────────────────────────────


class TestC3FalsePositiveRate:
    """验收判据 C3：修改无关文件（如 frontend/） → 能力等级不变（误报 0/21）。"""

    def test_unrelated_files_do_not_trigger_reverify(self, monitor_with_temp_ledger, tmp_path):
        """验证修改 frontend/ 文件不会触发任何能力 REVERIFY。"""
        # 创建模拟的 frontend 文件
        frontend_file = tmp_path / "repo" / "frontend" / "app.js"
        frontend_file.parent.mkdir(parents=True, exist_ok=True)
        frontend_file.write_text("// frontend app", encoding="utf-8")

        # 创建 git 暂存并提交
        import subprocess
        subprocess.run(["git", "add", "frontend/app.js"], cwd=tmp_path / "repo", capture_output=True)
        subprocess.run(["git", "commit", "-m", "add frontend"], cwd=tmp_path / "repo", capture_output=True)

        # 运行监控
        report = monitor_with_temp_ledger.run()

        # 验证：没有能力被标记为 REVERIFY
        assert len(report.reverified_capabilities) == 0, f"Expected 0 reverified, got {report.reverified_capabilities}"

        # 验证台账未变
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        for cap in ledger["capabilities"]:
            assert cap["claimed_level"] == EVIDENCE_REAL, f"{cap['id']} should remain REAL, got {cap['claimed_level']}"


# ── C4: 过期降级 ────────────────────────────────────────────────────


class TestC4ExpirationDowngrade:
    """验收判据 C4：人工将证据时间戳设为 91 天前 → 能力自动降为 WITHHELD。"""

    def test_expired_evidence_downgraded_to_withheld(self, monitor_with_temp_ledger, tmp_path):
        """验证 91 天前的证据会被降级为 WITHHELD。"""
        # 修改台账：将 calc.stability 的 last_verified_at 设为 91 天前
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        cap_stab = next(c for c in ledger["capabilities"] if c["id"] == "calc.stability")
        old_time = (datetime.now(timezone.utc) - timedelta(days=91)).isoformat(timespec="seconds")
        cap_stab["last_verified_at"] = old_time
        cap_stab["claimed_level"] = EVIDENCE_REAL
        monitor_with_temp_ledger.ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

        # 运行监控
        report = monitor_with_temp_ledger.run()

        # 验证：calc.stability 应该被降级
        assert "calc.stability" in report.downgraded_capabilities, "calc.stability should be downgraded"
        assert len(report.downgrade_records) == 1, f"Expected 1 downgrade record, got {len(report.downgrade_records)}"
        assert report.downgrade_records[0].old_level == EVIDENCE_REAL
        assert report.downgrade_records[0].new_level == EVIDENCE_WITHHELD

        # 验证台账更新
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        cap_stab_updated = next(c for c in ledger["capabilities"] if c["id"] == "calc.stability")
        assert cap_stab_updated["claimed_level"] == EVIDENCE_WITHHELD, f"Expected WITHHELD, got {cap_stab_updated['claimed_level']}"


# ── C5: 降级可逆 ────────────────────────────────────────────────────


class TestC5Reversibility:
    """验收判据 C5：重新运行审计通过后 → 能力恢复 REAL（1/1 恢复）。"""

    def test_downgraded_capability_can_be_restored(self, monitor_with_temp_ledger, tmp_path):
        """验证降级后的能力可以通过更新 last_verified_at 恢复为 REAL。"""
        # 先执行 C4 降级
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        cap_geo = next(c for c in ledger["capabilities"] if c["id"] == "geometry.generate")
        old_time = (datetime.now(timezone.utc) - timedelta(days=91)).isoformat(timespec="seconds")
        cap_geo["last_verified_at"] = old_time
        cap_geo["claimed_level"] = EVIDENCE_REAL
        monitor_with_temp_ledger.ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

        report1 = monitor_with_temp_ledger.run()
        assert "geometry.generate" in report1.downgraded_capabilities

        # 模拟重新审计通过：更新 last_verified_at 为当前时间，恢复 REAL
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        cap_geo = next(c for c in ledger["capabilities"] if c["id"] == "geometry.generate")
        cap_geo["last_verified_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        cap_geo["claimed_level"] = EVIDENCE_REAL
        monitor_with_temp_ledger.ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

        # 再次运行监控（不应再降级）
        report2 = monitor_with_temp_ledger.run()
        assert "geometry.generate" not in report2.downgraded_capabilities, "geometry.generate should not be downgraded again"

        # 验证台账保持 REAL
        ledger = json.loads(monitor_with_temp_ledger.ledger_path.read_text())
        cap_geo_final = next(c for c in ledger["capabilities"] if c["id"] == "geometry.generate")
        assert cap_geo_final["claimed_level"] == EVIDENCE_REAL, f"Expected REAL, got {cap_geo_final['claimed_level']}"


# ── 集成测试 ─────────────────────────────────────────────────────────


class TestIntegration:
    """完整流程集成测试。"""

    def test_full_monitor_run(self, monitor_with_temp_ledger, tmp_path):
        """验证完整监控流程返回正确的报告结构。"""
        # 创建变更文件
        resistance_file = tmp_path / "repo" / "backend" / "services" / "resistance.py"
        resistance_file.parent.mkdir(parents=True, exist_ok=True)
        resistance_file.write_text("# resistance", encoding="utf-8")
        import subprocess
        subprocess.run(["git", "add", "backend/services/resistance.py"], cwd=tmp_path / "repo", capture_output=True)
        subprocess.run(["git", "commit", "-m", "add resistance"], cwd=tmp_path / "repo", capture_output=True)

        report = monitor_with_temp_ledger.run()

        # 验证报告结构
        assert isinstance(report, FreshnessReport)
        assert report.total_capabilities == 21
        assert report.changed_capabilities > 0
        assert len(report.reverified_capabilities) > 0
        assert len(report.change_records) > 0
        assert isinstance(report.timestamp, str)

        # 验证序列化
        report_dict = report.to_dict()
        assert "total_capabilities" in report_dict
        assert "reverified_capabilities" in report_dict
        assert "downgraded_capabilities" in report_dict
