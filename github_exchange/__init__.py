"""github_exchange —— GitHub 准实时双向交换层。

面向外部 GPT/Codex 协作的 Issue/PR 工作包协议与工厂↔GitHub 协调器。

模块：
    gh_client     ETag 条件轮询客户端（零新增重依赖）
    protocol      标准工作包协议与标签状态机
    reconciler    工厂↔GitHub 双向协调器
    config        JSON 配置与试点模板
    cli           命令行入口
"""

from __future__ import annotations

__version__ = "0.1.0"
