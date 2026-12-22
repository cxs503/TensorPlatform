"""Face Liveness Inspection Tool

巡检验证面（test modules）的 alive/dead/unmapped 三态，检测跨模块符号迁移。

三态定义
--------
- **alive**: 模块可被 pytest --collect-only 正常采集，无 ImportError/collection error
- **dead**: 模块采集失败（ImportError / SyntaxError / collection error）
- **unmapped**: 能力台账中声明的能力 slug 未找到对应的测试文件

符号迁移检测
------------
AST 静态检查被测模块的 from-import 目标在同仓内是否可解析，
是否存在同名符号迁移的「疑似新家」。

用法
----
    python3 -m tools.face_liveness.cli --repo /path/to/repo --out artifacts/face_liveness
    python3 -m pytest tests/test_face_liveness/ -q

退出码
------
0: 所有声明的能力均为 alive
1: 存在 dead 且台账为 REAL 的能力（fail-closed）
2: 采集失败或配置错误
"""
from __future__ import annotations

__version__ = "0.1.0"
