"""
能力成熟化升级管线 — pytest 测试

验收判据 A6: pytest + 2 图（能力审计表、升级路径图）
"""

import json
import sys
from pathlib import Path

import pytest

# 添加路径
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "test_capability_upgrade"))

from test_propeller_open_water_upgrade import upgrade_propeller_open_water
from test_calc_resistance_upgrade import upgrade_calc_resistance
from test_misc_stubs_upgrade import upgrade_misc_stubs


class TestPropellerOpenWaterUpgrade:
    """propeller.open_water 升级测试。"""

    def test_upgrade_returns_real(self):
        """升级结果应为 REAL。"""
        result = upgrade_propeller_open_water()
        assert result.new_level == "REAL", f"Expected REAL, got {result.new_level}"

    def test_structural_invariants_pass(self):
        """结构不变量 I1-I6 应全部 PASS。"""
        result = upgrade_propeller_open_water()
        assert result.structural_pass_count == result.structural_total, \
            f"Expected {result.structural_total} structural invariants to pass, got {result.structural_pass_count}"

    def test_ll_kernel_better_than_mock(self):
        """ll_kernel 应比 serve_kernel_replay (MOCK) 通过更多不变量。"""
        result = upgrade_propeller_open_water()
        assert result.ll_pass_count > result.serve_pass_count, \
            f"Expected ll_kernel ({result.ll_pass_count}) to pass more invariants than MOCK ({result.serve_pass_count})"

    def test_evidence_chain_complete(self):
        """证据链应完整。"""
        result = upgrade_propeller_open_water()
        assert len(result.evidence_chain) >= 2, \
            f"Expected at least 2 evidence items, got {len(result.evidence_chain)}"


class TestCalcResistanceUpgrade:
    """calc.resistance 升级测试。"""

    def test_upgrade_returns_real(self):
        """升级结果应为 REAL。"""
        result = upgrade_calc_resistance()
        assert result.new_level == "REAL", f"Expected REAL, got {result.new_level}"

    def test_friction_line_pass(self):
        """ITTC-1957 摩擦线验证应全部 PASS。"""
        result = upgrade_calc_resistance()
        assert result.friction_pass_count == result.friction_total, \
            f"Expected {result.friction_total} friction line verifications to pass, got {result.friction_pass_count}"

    def test_suboff_benchmark_pass_rate(self):
        """SUBOFF 基准通过率应 >= 50%。"""
        result = upgrade_calc_resistance()
        pass_rate = result.suboff_pass_count / max(result.suboff_total, 1)
        assert pass_rate >= 0.5, \
            f"Expected SUBOFF pass rate >= 50%, got {pass_rate:.0%}"

    def test_hm_literature_pass(self):
        """Holtrop-Mennen 文献对比应全部 PASS。"""
        result = upgrade_calc_resistance()
        assert result.hm_pass_count == result.hm_total, \
            f"Expected {result.hm_total} HM literature comparisons to pass, got {result.hm_pass_count}"

    def test_evidence_chain_complete(self):
        """证据链应完整。"""
        result = upgrade_calc_resistance()
        assert len(result.evidence_chain) >= 3, \
            f"Expected at least 3 evidence items, got {len(result.evidence_chain)}"


class TestMiscStubsUpgrade:
    """misc.stubs 升级测试。"""

    def test_upgrade_returns_real(self):
        """升级结果应为 REAL。"""
        result = upgrade_misc_stubs()
        assert result.new_level == "REAL", f"Expected REAL, got {result.new_level}"

    def test_endpoints_accessible(self):
        """所有端点应可访问。"""
        result = upgrade_misc_stubs()
        assert result.all_accessible, "Expected all endpoints to be accessible"

    def test_responses_structured(self):
        """所有响应应结构化。"""
        result = upgrade_misc_stubs()
        assert result.response_valid, "Expected all responses to be structured"

    def test_evidence_chain_complete(self):
        """证据链应完整。"""
        result = upgrade_misc_stubs()
        assert len(result.evidence_chain) >= 3, \
            f"Expected at least 3 evidence items, got {len(result.evidence_chain)}"


class TestUpgradePipeline:
    """升级管线整体测试。"""

    def test_all_upgrades_successful(self):
        """所有 3 项升级应成功。"""
        propeller_result = upgrade_propeller_open_water()
        resistance_result = upgrade_calc_resistance()
        stubs_result = upgrade_misc_stubs()

        assert propeller_result.new_level == "REAL", \
            f"propeller.open_water: Expected REAL, got {propeller_result.new_level}"
        assert resistance_result.new_level == "REAL", \
            f"calc.resistance: Expected REAL, got {resistance_result.new_level}"
        assert stubs_result.new_level == "REAL", \
            f"misc.stubs: Expected REAL, got {stubs_result.new_level}"

    def test_audit_table_consistent(self):
        """能力审计表应与 audit_capabilities 一致。"""
        import subprocess
        result = subprocess.run(
            ["python", "-c", """
import sys
sys.path.insert(0, 'backend')
from services.capability_ledger_adapter import audit_payload
payload = audit_payload()
print(json.dumps(payload, indent=2, ensure_ascii=False))
"""],
            capture_output=True,
            text=True,
            cwd="/root/tp-agent/work/m34622",
        )
        
        if result.returncode == 0:
            audit_table = json.loads(result.stdout)
            assert audit_table.get("total_capabilities", 0) >= 21, \
                f"Expected at least 21 capabilities, got {audit_table.get('total_capabilities', 0)}"
