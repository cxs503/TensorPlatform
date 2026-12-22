"""tools.numerical_drift —— 基准测试数值漂移回归自动检测门（Numerical Drift Gate）。

代码变更 → 自动重跑基准 → 数值漂移量化（误差范数 / 分布差异 / 关键量偏差）
→ 回归判定（超预注册容差判回归）→ CI 阻断/放行（回归阻断合并、否则放行）。

**零领域语义**（平台铁律）：本包不出现任何应用域词条（船型/冰区/求解器名/物理量名）。
黄金基线、观测结果、检测规则、预注册容差全部来自 JSON 工件注入；本包只处理
「基线/观测装载 → 漂移量化 → 容差判定 → 报告/CI 门」的共性机制。测试夹具统一用
合成 case id ``synth.*`` 与合成指标名 ``m_*``/``p_*``。

流水线：``golden``（黄金基线装载）→ ``quantify``（漂移量化）
→ ``detector``（回归判定）→ ``report``（sha256 pin 报告）→ ``ci``（CI 门）。

入口：

    python3 -m tools.numerical_drift.acceptance   # C1–C5 验收 + 工件 + 图 + 报告
    python3 -m tools.numerical_drift.ci           # CI/PR 触发（回归则非零退出）
    python3 -m pytest tools/numerical_drift/tests -q   # 单元测试
"""
from __future__ import annotations

__all__ = [
    "model",
    "rules",
    "quantify",
    "detector",
    "report",
    "ci",
    "golden",
    "inject",
    "acceptance",
]

__version__ = "1.0.0"
