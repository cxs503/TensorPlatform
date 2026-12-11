# ─────────────────────────── worker 沙箱加固（OPS-2 / m31471，12-11 事故定谳）───────────────────────────
# 12-11 平台 API :8010 停机 7h09m 定谳：在跑任务的 agent 在工具 shell 里对平台自身服务做运维
# （m31323 的 agent 05:50 自拉 API，05:55 任务终局收割连带杀掉，complete 上报随之失败）。
# 三层防线（误杀面最小化：kill 自起子进程 / pytest / pkill -f 具体模式+自排除 一律放行）：
#   ① 杀进程类命令目标匹配平台服务特征 → 拒绝+审计
#   ② 无差别杀（pkill -f 过宽模式 / killall 宽模式 / 空目标）→ 拒绝+审计
#   ③ 启动平台服务（uvicorn --port 8010 / launch8010.py / boot_stack_*.sh）→ 拒绝+审计
# 终局收割只收本任务自起且非平台服务的进程组（平台服务进程永不收割）。
# 被拒命令记完整命令行+任务号（≥32 长令牌样式串打码）。

#: 平台服务进程特征（杀/启动 均禁）。用于 kill 目标匹配与 /proc/<pid>/cmdline 匹配。
PLATFORM_SERVICE_PATTERNS = (
    r"\buvicorn\b",
    r"launch8010",
    r"main:app",
    r"\btp_worker\b",
    r"\btp_autoheal\b",
    r"\bacademy_campaign\b",
    r"\bsupervisor\b",
    r"\bpostgres\b",
    r"\bnginx\b",
)

#: 无差别杀的目标模式（过宽：会误伤平台/无关进程）。
_BROAD_KILL_TARGETS = (
    r"python3?", r"pythonw", r"\bsh\b", r"\bbash\b", r"\bnode\b", r"\bjava\b",
    r"\bperl\b", r"\bruby\b", r"\bgit\b", r"\bdocker\b",
)

#: 旧禁令（2026-11-03 起）：保留原语义，零行为变化。
_LEGACY_BAN_RE = re.compile(
    r"\b(rm\s+-rf\s+/|git\s+push|git\s+reset\s+--hard|shutdown|reboot|curl\s+.*\|"
    r"|pkill\s+(-\S+\s+)*python3?\b|killall\s+python3?\b)")

#: 目标区域分词（双引号串 / 单引号串 / 非空白 token）。
_TOKEN_RE = re.compile(r""""[^"]*"|'[^']*'|\S+""")

#: 当前任务号（审计用；_run_mission_core 入口设置，工具 shell 拒绝时随审计行落盘）。
_CURRENT_MISSION_ID = ""


def _kill_target_region(command: str) -> str:
    """提取首个 kill/pkill/killall 动词之后的目标区域（到管道/分号/换行/&&/|| 截断）。"""
    m = re.search(r"\b(pkill|killall|kill)\b(.*)", command)
    if not m:
        return ""
    return re.split(r"[|;&\n]", m.group(2), 1)[0]


def _first_non_option_arg(region: str) -> str:
    """取目标区域里第一个非选项参数（去引号）。无则空串。"""
    for tok in _TOKEN_RE.findall(region):
        t = tok.strip().strip("\"'")
        if t.startswith("-"):
            continue
        return t
    return ""


def check_command_safety(command: str) -> tuple:
    """worker 沙箱命令门。返回 (is_safe, reason)：is_safe=True 放行；False 拒绝（reason 供审计）。

    判定序：旧禁令 → 启动平台服务 → 杀平台服务 → 无差别杀。任一命中即拒。
    放行面：kill <pid>（自起子进程）/ pytest / pkill -f 具体模式（含自排除写法）/ 普通命令。
    """
    cmd = command or ""
    low = cmd.lower()
    if _LEGACY_BAN_RE.search(cmd):
        return False, "legacy_ban"
    # ③ 启动平台服务
    if re.search(r"\buvicorn\b", low) and re.search(r"(--port[=\s]+8010\b|:8010\b|port[=\s]+8010\b)", low):
        return False, "launch_platform_service:uvicorn:8010"
    if re.search(r"launch8010", low):
        return False, "launch_platform_service:launch8010"
    if re.search(r"boot_stack_\S*\.sh", low):
        return False, "launch_platform_service:boot_stack"
    # ①② 杀进程类
    if re.search(r"\b(pkill|killall|kill)\b", low):
        region = _kill_target_region(cmd)
        target = _first_non_option_arg(region)
        # ① 目标匹配平台服务特征
        for pat in PLATFORM_SERVICE_PATTERNS:
            if re.search(pat, target, re.IGNORECASE):
                return False, f"kill_platform_service:{pat}"
        # ② 无差别杀：空目标 / 过宽模式
        if target == "":
            return False, "indiscriminate_kill:no_target"
        if re.fullmatch(r"\d+", target):
            return True, ""   # kill <pid>：静态不可判目标身份，放行（agent 自起子进程）
        for pat in _BROAD_KILL_TARGETS:
            if re.search(pat, target, re.IGNORECASE):
                return False, f"indiscriminate_kill:broad:{pat}"
    return True, ""


def _mask_tokens(command: str) -> str:
    """审计打码：≥32 长的令牌样式串（字母数字及令牌常见符号）保留首尾各 4 位，中间打码。"""
    def _repl(m):
        s = m.group(0)
        if len(s) <= 8:
            return "*" * len(s)
        return s[:4] + "*" * (len(s) - 8) + s[-4:]
    return re.sub(r"[A-Za-z0-9_\-+/=]{32,}", _repl, command or "")


def _audit_rejected(command: str, reason: str) -> None:
    """被拒命令留痕：完整命令行（令牌打码）+ 任务号 + 拒绝原因。"""
    log(f"[AUDIT-REJECT] mission={_CURRENT_MISSION_ID or '-'} reason={reason} cmd={_mask_tokens(command)}")


def _pids_in_pgid(pgid: int) -> list:
    """列出进程组 pgid 内的全部 pid（/proc 扫描；stat 的 comm 可含空格/括号，rsplit 末括号）。"""
    pids = []
    try:
        entries = os.listdir("/proc")
    except OSError:
        return pids
    for e in entries:
        if not e.isdigit():
            continue
        try:
            with open(f"/proc/{e}/stat", "rb") as f:
                data = f.read().decode("ascii", "replace")
            pgrp = int(data.rsplit(")", 1)[1].split()[2])
        except (OSError, ValueError, IndexError):
            continue
        if pgrp == pgid:
            pids.append(int(e))
    return pids


def _read_cmdline(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return f.read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        return ""


def _pgid_is_platform_service(pgid: int) -> bool:
    """进程组内任一进程 cmdline 命中平台服务特征 → 视为平台服务（终局收割永不触碰）。"""
    for pid in _pids_in_pgid(pgid):
        cl = _read_cmdline(pid)
        if not cl:
            continue
        for pat in PLATFORM_SERVICE_PATTERNS:
            if re.search(pat, cl, re.IGNORECASE):
                return True
    return False
