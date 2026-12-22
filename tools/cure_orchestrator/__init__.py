"""清偿编排器（Cure Orchestrator）：WITHHELD / honest-FAIL 判决的自动清偿闭环。

管线：扫描（scanner）→ 生成『不降标』验证任务（generator）→ 执行收集证据
（executor）→ 自动升级台账（upgrader）。

判据四元组 = （被测量 measured, 阈值 threshold, 比较方向 direction, 验证命令/工件 artifact），
与 P336-W3 n03（判据可算性静态门）的定义一致。阈值字符串**逐字符继承**（C2）。
"""
from tools.cure_orchestrator.criteria import (
    CriterionRow,
    parse_direction,
    VERDICT_FAIL_TOKENS,
    VERDICT_PASS_TOKENS,
    VERDICT_TOKENS,
)
from tools.cure_orchestrator.scanner import scan_audit, scan_report
from tools.cure_orchestrator.generator import generate_tasks, CureTask
from tools.cure_orchestrator.executor import execute_task, ALLOWED_COMMANDS
from tools.cure_orchestrator.upgrader import (
    apply_upgrades,
    build_cure_ledger,
    dual_sql_check,
)

__all__ = [
    "CriterionRow",
    "CureTask",
    "parse_direction",
    "VERDICT_FAIL_TOKENS",
    "VERDICT_PASS_TOKENS",
    "VERDICT_TOKENS",
    "scan_audit",
    "scan_report",
    "generate_tasks",
    "execute_task",
    "ALLOWED_COMMANDS",
    "apply_upgrades",
    "build_cure_ledger",
    "dual_sql_check",
]
