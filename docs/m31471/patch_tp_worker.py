#!/usr/bin/env python3
"""OPS-2 / m31471：tp_worker 沙箱加固补丁（对 harness_gateway/mirror/tp_worker.py 应用）。

从同目录的 snippet 文件读取代码段并插入/替换。只改唯一来源的仓内镜像（在线文件由协调官热装）。
幂等：若已打过补丁（检测到 GUARD 标记）则拒绝重复应用。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIRROR = HERE.parent.parent / "harness_gateway" / "mirror" / "tp_worker.py"

GUARD_MARKER = "worker 沙箱加固（OPS-2 / m31471"


def main() -> int:
    guard = (HERE / "guard_section.py").read_text(encoding="utf-8").rstrip("\n")
    new_reap = (HERE / "new_reap.py").read_text(encoding="utf-8").rstrip("\n")
    new_ban = (HERE / "new_ban_check.py").read_text(encoding="utf-8").rstrip("\n")

    text = MIRROR.read_text(encoding="utf-8")
    if GUARD_MARKER in text:
        print("ALREADY_PATCHED: 检测到 GUARD 标记，拒绝重复应用")
        return 2

    # 1) 在 _MISSION_PGIDS 前插入 GUARD 段
    anchor1 = "_MISSION_PGIDS: set = set()  # 本任务经 shell 工具派生的进程组（任务终局统一收割）"
    assert text.count(anchor1) == 1, f"anchor1 count={text.count(anchor1)}"
    text = text.replace(anchor1, guard + "\n\n\n" + anchor1, 1)

    # 2) 替换 _reap_mission_processes 整个函数（def 行 → 末行 log）
    start = text.index("def _reap_mission_processes() -> None:")
    end_marker = '    log("任务终局收割：本任务派生的后台进程组已清理")\n'
    end = text.index(end_marker, start) + len(end_marker)
    text = text[:start] + new_reap + "\n" + text[end:]

    # 3) 替换 tool_run_shell 的旧禁令检查
    old_ban = (
        '    banned = re.search(r"\\b(rm\\s+-rf\\s+/|git\\s+push|git\\s+reset\\s+--hard|shutdown|reboot|curl\\s+.*\\||pkill\\s+(-\\S+\\s+)*python3?\\b|killall\\s+python3?\\b)",\n'
        '                       command)\n'
        '    if banned:\n'
        '        return "REJECTED: 命令被安全策略拦截"\n'
    )
    assert text.count(old_ban) == 1, f"old_ban count={text.count(old_ban)}"
    text = text.replace(old_ban, new_ban + "\n", 1)

    # 4) _run_mission_core 入口设置 _CURRENT_MISSION_ID
    anchor4 = 'def _run_mission_core(token: str, mission: dict, sid: str, claim_token: str, root: pathlib.Path) -> dict:\n    messages = ['
    assert text.count(anchor4) == 1, f"anchor4 count={text.count(anchor4)}"
    text = text.replace(
        anchor4,
        'def _run_mission_core(token: str, mission: dict, sid: str, claim_token: str, root: pathlib.Path) -> dict:\n'
        '    global _CURRENT_MISSION_ID\n'
        '    _CURRENT_MISSION_ID = str(mission.get("id", ""))\n'
        '    messages = [',
        1,
    )

    MIRROR.write_text(text, encoding="utf-8")
    print(f"PATCHED: {MIRROR} ({len(text)} chars)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
