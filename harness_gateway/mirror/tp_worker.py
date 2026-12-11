#!/usr/bin/env python3
"""TensorPlatform 原生 agent worker（runner='native'）

不依赖 OpenHands / Codex CLI：用平台自己的 mission 队列 + 任意 OpenAI 兼容端点
（tool-calling）在工作树里做真实的开发动作。

流程: login → 注册 resident worker → claim → start → LLM 工具循环（带心跳/预算）
      → complete(acceptance=true)。若平台侧审批表不可写(见 README)，退化为 stop 并记录原因。

用法:
  python3 tp_worker.py --once          # 跑一个任务就退出（推荐先这样验证）
  python3 tp_worker.py                 # 常驻轮询
  python3 tp_worker.py --dry-run       # 只 claim + 打印任务，不做动作
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import random
import re
import signal
import subprocess
import threading
import sys
import time
import traceback
import urllib.error
import urllib.request
import uuid

ENV = pathlib.Path("/root/tp-agent/agent.env")
HARNESS_VER = "20261103.2"   # LLM 退避重试 7 次 + 任务终局进程组收割（36 单泄漏 64 核实证）


def load_env(p: pathlib.Path) -> dict:
    cfg = {}
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        cfg[k.strip()] = v.strip()
    return cfg


CFG = load_env(ENV)

# SDAA/加速卡环境注入：agent.env 为单一事实源，worker 合并后所有 mission 子进程继承
for _k in ("LD_LIBRARY_PATH", "PATH"):
    if CFG.get(_k):
        os.environ[_k] = CFG[_k] + (":" + os.environ[_k] if os.environ.get(_k) else "")
for _k, _v in CFG.items():
    if _k.isupper() and "=" not in _k and _k not in os.environ:
        os.environ[_k] = _v

API = CFG["TENSOR_API_BASE"].rstrip("/")
PROVIDER_ROUTES = {}
def _init_provider_routes():
    """免费多源路由表：agent.env <P>_BASE/<P>_API_KEY 激活（or/groq/cerebras/cf）"""
    for p, base in [("openrouter", CFG.get("OPENROUTER_BASE", "https://openrouter.ai/api/v1")),
                    ("groq", CFG.get("GROQ_BASE", "https://api.groq.com/openai/v1")),
                    ("cerebras", CFG.get("CEREBRAS_BASE", "https://api.cerebras.ai/v1")),
                    ("cf", CFG.get("CF_BASE", "")),
                    ("minimax", CFG.get("MINIMAX_BASE", "https://api.minimaxi.com/v1"))]:
        key = CFG.get(f"{p.upper() if p != 'cf' else 'CF'}_API_KEY", "") if p != "openrouter" else CFG.get("OPENROUTER_API_KEY", "")
        if key:
            PROVIDER_ROUTES[p] = (base.rstrip("/"), key)
_init_provider_routes()

LLM = CFG["LLM_BASE_URL"].rstrip("/")
LLM_KEY = CFG["LLM_API_KEY"]
# 多实例：环境变量优先（供 fleet_supervisor 为每个 agent 注入不同身份）
MODEL = os.environ.get("LLM_MODEL") or CFG.get("LLM_MODEL", "glm-5.2")
ROLE = os.environ.get("TP_ROLE") or CFG.get("TP_ROLE", "verifier")   # 平台允许的角色
CLAIM_ROLES = {"platform", "data", "models", "applications", "infrastructure", "verifier", "strategy"}  # 后端 claim 接口的 worker_role 白名单；词表外角色（worker/generalist）不带该字段，否则每次轮询 422
AGENT_ID = os.environ.get("TP_AGENT_ID") or CFG.get("TP_AGENT_ID", "tp-native-1")
WORK_ROOT = pathlib.Path(os.environ.get("TP_WORK_ROOT") or CFG.get("TP_WORK_ROOT", "/root/tp-agent/work"))
MAX_CALLS = int(CFG.get("TP_MAX_TOOL_CALLS", "150"))   # 11-09 owner 5h 令：兜底与表默认对齐
MAX_WALL = int(CFG.get("TP_MAX_WALL_SECONDS", "18000"))   # 11-09 owner 5h 令（mission budget 优先）
REPO_ROOT = pathlib.Path("/root/tensor-ecosystem")

# soul 接线（owner 2026-11-15「开soul测试」令）：开工 recall 注入（处理臂）+ 收工
# observe 记账（双臂对称，payload.arm 对账）；A/B=mission_id 偶数处理臂。
# 缺文件/任何异常静默降级，绝不阻断主流程。
try:
    import soul_bridge as _soul
    print(f"[soul-bridge] loaded r2 selfauth={getattr(_soul, '_self_token', None) is not None}", flush=True)
except Exception as _e:
    _soul = None
    print(f"[soul-bridge] IMPORT FAIL {type(_e).__name__}: {_e}", flush=True)
STATE = pathlib.Path(f"/root/tp-agent/state-{AGENT_ID}.json")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ─────────────────────────── 平台 API ───────────────────────────
TOK = {"v": None}   # 全局最新 token：api() 优先取它，401 自动重登 → 旧引用不再致僵尸环


def api(path: str, data=None, token=None):
    # 优先全局最新 token（401 自愈后，调用方手里的旧 token 引用无关紧要）；
    # /auth/login 本身不带 Authorization。
    if TOK["v"] and path != "/auth/login":
        token = TOK["v"]
    body = json.dumps(data).encode() if data is not None else None

    def _do(t):
        r = urllib.request.Request(API + path, data=body, method="POST" if body else "GET")
        r.add_header("Content-Type", "application/json")
        if t:
            r.add_header("Authorization", "Bearer " + t)
        try:
            with urllib.request.urlopen(r, timeout=40) as resp:
                return resp.status, json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode())
            except Exception:
                return e.code, {}
        except Exception as e:
            return 0, {"detail": str(e)}

    s, d = _do(token)
    if s == 401 and path != "/auth/login":
        # token 过期自愈：重登一次再试。凭据真错则 SystemExit 杀进程，
        # 由 fleet_supervisor 重拉（好过进程活着却全体 401 的僵尸）。
        log("token 过期(401) → 自动重登")
        TOK["v"] = login()
        s, d = _do(TOK["v"])
    return s, d


def resident_beat(token, sid, state, mid=None, note=None, error=None):
    """给 factory_resident_workers 自己的行打心跳 → 工作台才能显示"在线"。"""
    body = {"state": state}
    if mid:
        body["current_mission_id"] = mid
    if note:
        body["memory_entry"] = note[:1800]
    if error:
        body["last_error"] = str(error)[:500]
    try:
        api(f"/tensor/factory/agents/{sid}/heartbeat", body, token)
    except Exception:
        pass


def login() -> str:
    s, d = api("/auth/login", {"username": CFG["TENSOR_AGENT_USER"], "password": CFG["TENSOR_AGENT_PASS"]})
    if s != 200:
        raise SystemExit(f"登录失败 {s} {d}")
    TOK["v"] = d["access_token"]
    return d["access_token"]


def ensure_worker(token: str) -> str:
    """注册（幂等）resident worker，返回 agent_session_id。

    平台没有暴露 /tensor/factory/agents（router 未挂载），所以直接写库。
    走 PostgreSQL（psql 以 postgres 超级用户执行，避免应用账号权限问题）。
    """
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    if st.get("agent_session_id") and st.get("agent_id") == AGENT_ID:
        return st["agent_session_id"]

    db = CFG.get("TP_PG_DB", "tensorplatform")

    def psql(sql: str) -> str:
        p = subprocess.run(["su", "postgres", "-c",
                            f'psql -d {db} -q -tAc "{sql}"'],
                           capture_output=True, text=True, timeout=60)
        return p.stdout.strip()

    row = psql(f"select agent_session_id from factory_resident_workers where worker_id='{AGENT_ID}'")
    if row:
        sid = row
        # 配置漂移自愈：env 里改了 model/role 就同步到租户行，否则 claim 会 409
        psql(f"UPDATE factory_resident_workers SET model='{MODEL}', role='{ROLE}', enabled=true "
             f"WHERE worker_id='{AGENT_ID}' AND (model<>'{MODEL}' OR role<>'{ROLE}' OR enabled=false)")
    else:
        uid = psql(f"select id from users where username='{CFG['TENSOR_AGENT_USER']}'")
        org = psql(f"select organization_id from users where username='{CFG['TENSOR_AGENT_USER']}'")
        sid = str(uuid.uuid4())
        psql("INSERT INTO factory_resident_workers "
             "(agent_session_id,user_id,organization_id,worker_id,role,enabled,state,model,model_history,memory) "
             f"VALUES ('{sid}',{uid},{org},'{AGENT_ID}','{ROLE}',true,'idle','{MODEL}','[]'::jsonb,'[]'::jsonb)")
    STATE.write_text(json.dumps({"agent_session_id": sid, "agent_id": AGENT_ID}))
    return sid


# ─────────────────────────── 工作区 ───────────────────────────
def _resolve_trunk(src: pathlib.Path) -> str:
    """解析仓库默认主干（origin/HEAD 短名→main→master）——各仓默认枝不同，禁止硬编码。

    2026-11-03 事故修复：prepare_worktree 曾硬编码 master（11-02 教训只为 ship 仓而设），
    九个求解器仓默认 main——worker 回收加载现文件后求解器仓单全灭（ship/TensorPapers 幸存）。
    """
    p = subprocess.run(["git", "-C", str(src), "symbolic-ref", "--short",
                        "refs/remotes/origin/HEAD"], capture_output=True, text=True, timeout=30)
    ref = p.stdout.strip()
    if p.returncode == 0 and ref:
        return ref
    for cand in ("main", "master"):
        q = subprocess.run(["git", "-C", str(src), "rev-parse", "--verify",
                            "--quiet", cand + "^{commit}"], capture_output=True, timeout=30)
        if q.returncode == 0:
            return cand
    raise RuntimeError(f"默认主干不可解析: {src}")


def prepare_worktree(mission: dict) -> pathlib.Path:
    repo = mission.get("repo") or ""
    # 非默认仓库走别名映射（如船舶平台不在 tensor-ecosystem 下）
    _ALIASES = {"ship-platform": pathlib.Path("/root/ship-performance-platform-incoming/ship-performance-platform"),
                # factory profile 正式名与短名都解析到同一仓（2026-11-01 12 连败根因：注册表脱节）
                "ship-performance-platform": pathlib.Path("/root/ship-performance-platform-incoming/ship-performance-platform")}
    src = _ALIASES.get(repo, REPO_ROOT / repo)
    dst = WORK_ROOT / f"m{mission['id']}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return dst
    if not (src / ".git").exists():
        raise RuntimeError(f"仓库不存在或不是 git: {src}")
    branch = f"agent/m{mission['id']}"
    trunk = _resolve_trunk(src)
    # 2026-11-06 新基规则（owner 全量清场令）：开工先 fetch GitHub 尖端再切枝——
    # 本体 origin/main 陈旧是「分支出生即过期→93% 冲突重开」的根因。
    # fetch 失败（99→GitHub 间歇不通）降级用本地镜像并记警，不阻断开工。
    fetched = False
    for attempt in range(3):
        try:
            f = subprocess.run(["git", "-C", str(src), "fetch", "origin",
                                "--prune", "--quiet"],
                               capture_output=True, text=True, timeout=45)
            if f.returncode == 0:
                fetched = True
                break
        except Exception:
            pass
        time.sleep(min(5 * (attempt + 1), 15))
    if not fetched:
        log(f"m{mission['id']} WARN: fetch origin 失败，基点退化为上次本地镜像（可能陈旧）")
    # 2026-11-02 收口线教训：从 HEAD 切枝会继承本体游离 HEAD 的灾难提交（m1824 删 954 文件波及 m1839+ 全部分支）。
    # 一律从默认主干切枝（按仓解析，2026-11-03 修），本体当前 HEAD 只用于展示。
    # 2026-11-06 bug1 修（铺开波 m4734 实锤：32 并发 worktree add 抢 .git/config 锁）：
    # 锁类错误退避重试 4 次；半成品 dst 清掉防下轮 `if dst.exists()` 拿到坏树。
    import shutil as _sh, random as _rd
    _lockerr = re.compile(r"could not lock|index\.lock|Another git process|File exists")
    for _att in range(4):
        p = subprocess.run(["git", "-C", str(src), "worktree", "add", "-B", branch, str(dst), trunk],
                           capture_output=True, text=True, timeout=180)
        if p.returncode == 0:
            return dst
        _err = (p.stderr or "")[-400:]
        if _att < 3 and "already checked out" in _err:
            if str(dst) not in _err:
                raise RuntimeError(f"worktree 分支被别处占用: {_err}")
            # 2026-12-04：worktree_pruner 用 rm -rf 清树不注销注册 → 同 id 续班/回队时 'already checked out'
            # （历史 518 次，每次把任务记成永久 failed）。prune 掉陈旧注册再试；目录其实在就是他轮成果，复用。
            subprocess.run(["git", "-C", str(src), "worktree", "prune"],
                           capture_output=True, timeout=60)
            if dst.exists():
                log(f"m{mission['id']} 工作树已存在（他轮所建），复用")
                return dst
            time.sleep(1.5 * (_att + 1) + _rd.uniform(0, 1))
            continue
        if _att < 3 and _lockerr.search(_err):
            if dst.exists():
                _sh.rmtree(dst, ignore_errors=True)
            subprocess.run(["git", "-C", str(src), "worktree", "prune"],
                           capture_output=True, timeout=60)
            time.sleep(1.5 * (_att + 1) + _rd.uniform(0, 1))
            continue
        raise RuntimeError(f"worktree 失败: {_err}")
    raise RuntimeError("worktree 失败（锁竞态 4 次重试耗尽）")


def _safe_path(root: pathlib.Path, rel: str) -> pathlib.Path:
    p = (root / rel).resolve()
    if not str(p).startswith(str(root.resolve())):
        raise ValueError(f"路径越界: {rel}")
    return p


# ─────────────────────────── 工具 ───────────────────────────
def tool_list_dir(root, rel="."):
    p = _safe_path(root, rel)
    items = sorted(os.listdir(p))[:200]
    return "\n".join(items)


def tool_read_file(root, path, max_bytes=20000):
    p = _safe_path(root, path)
    return p.read_text(errors="replace")[:max_bytes]


def tool_write_file(root, path, content):
    p = _safe_path(root, path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"written {path} ({len(content)} bytes)"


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


_MISSION_PGIDS: set = set()  # 本任务经 shell 工具派生的进程组（任务终局统一收割）


def _reap_mission_processes() -> None:
    """任务终局收割（2026-11-03 owner 批；OPS-2/m31471 加固）：agent 后台起的计算进程不再泄漏。
    05:46-06:00 中继断连窗 36 单 llm_error，其 nohup 后台脚本无人收割，
    ~64 核孤儿把 load15 顶在 326 → selfstarter 连续 CAPACITY-HOLD 全舰队空转。
    加固（12-11 定谳）：只收本任务自起且非平台服务的进程组——平台服务进程永不收割
    （m31323 的 agent 自拉 API 被终局收割连带杀，complete 上报随之失败）。"""
    global _MISSION_PGIDS
    if not _MISSION_PGIDS:
        return
    spared = set()
    for pgid in list(_MISSION_PGIDS):
        if _pgid_is_platform_service(pgid):
            spared.add(pgid)   # 平台服务进程：永不收割（防御纵深；正常路径 ③ 已禁启动）
    for pgid in list(_MISSION_PGIDS):
        if pgid in spared:
            continue
        try:
            os.killpg(pgid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    time.sleep(1.5)
    for pgid in list(_MISSION_PGIDS):
        if pgid in spared:
            continue
        try:
            os.killpg(pgid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    _MISSION_PGIDS = set()
    if spared:
        log(f"任务终局收割：平台服务进程组已豁免 {sorted(spared)}（永不收割）")
    log("任务终局收割：本任务派生的后台进程组已清理")


def tool_run_shell(root, command, timeout=120):
    safe, reason = check_command_safety(command)
    if not safe:
        _audit_rejected(command, reason)
        return f"REJECTED: 命令被安全策略拦截（{reason}）"
    # 2026-11-03 owner 批：命令独立会话组——sh 退出后 nohup 后台儿孙留在同组可追踪；
    # 跨工具调用存活（agent 起 服务/长算 后续轮询的合法模式不受影响），任务终局统一收割。
    p = subprocess.Popen(command, shell=True, cwd=str(root),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    _MISSION_PGIDS.add(p.pid)
    try:
        out_raw, err_raw = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # 整组杀：连同 sh 的后台儿孙（超时泄漏同源）
        except (ProcessLookupError, PermissionError):
            pass
        out_raw, err_raw = p.communicate()
        return f"exit={p.returncode}\nTIMEOUT after {timeout}s（进程组已整组收割）\n" + (out_raw or "")[-2000:]
    out = (out_raw or "")[-6000:] + (("\nSTDERR:\n" + (err_raw or "")[-3000:]) if err_raw else "")
    return f"exit={p.returncode}\n{out}"


def tool_cluster(action, repo=None, cmd=None, ref="main", node=None,
                 shards=None, cmd_tpl=None, job_id=None, timeout=7200,
                 stage_dir=None, cores=None):
    """计算集群工具 v2（owner 2026-11-09 HPC 常态令）：递交/调度/排队语义。
    用户只递交计算需求（repo+cmd 或 cmd_tpl+shards + cores/timeout 资源请求），
    调度器派节点，无资源排队等待——**不指定节点**（node 参数已废弃，忽略）。
    递交立即返回 cjN 作业号；ps --jid 轮询；fetch 取工件。
    run/shard 旧 action 自动映射 submit（兼容存量提示词），语义同（异步）。"""
    if action not in ("nodes", "submit", "run", "shard", "ps", "kill", "fetch"):
        return "REJECTED: action 只允许 nodes/submit/run/shard/ps/kill/fetch"
    if shards is not None and (not isinstance(shards, int) or shards < 1 or shards > 64):
        return "REJECTED: shards 须 1-64"
    timeout = min(int(timeout or 7200), 7200)
    if action == "nodes":
        argv = ["python3", "/root/tp-agent/cluster/cluster_exec.py", "nodes"]
        tmo = 150
    elif action in ("submit", "run", "shard"):
        if not repo:
            return "REJECTED: submit 需要 repo"
        if not (cmd or (cmd_tpl and shards)):
            return "REJECTED: submit 需要 cmd，或 cmd_tpl+shards（扫描型）"
        argv = ["python3", "/root/tp-agent/cluster/cluster_queue.py", "submit",
                "--repo", repo, "--ref", ref, "--timeout", str(timeout)]
        if cmd:
            argv += ["--cmd", cmd]
        else:
            argv += ["--cmd-tpl", cmd_tpl, "--shards", str(shards)]
        if cores:
            argv += ["--cores", str(int(cores))]
        if stage_dir:
            argv += ["--stage-dir", stage_dir]
        tmo = 120
    elif action == "ps":
        argv = ["python3", "/root/tp-agent/cluster/cluster_queue.py", "ps"]
        if job_id:
            argv += ["--jid", job_id]
        tmo = 150
    elif action in ("kill", "fetch"):
        if not job_id:
            return "REJECTED: %s 需要 job_id（cjN 作业号）" % action
        argv = ["python3", "/root/tp-agent/cluster/cluster_queue.py", action,
                "--jid", job_id]
        tmo = 700 if action == "fetch" else 150
    else:  # pragma: no cover
        return "REJECTED: action 非法"
    dep = ("（注：节点由调度器指派，node 参数已废弃被忽略——递交/调度/排队语义）"
           if action in ("run", "shard") and node not in (None, "auto") else "")
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=tmo)
        return ((out.stdout or "") + (out.stderr or ""))[-8000:] + dep
    except subprocess.TimeoutExpired:
        return "TIMEOUT after %ss（递交即返回；ps 轮询 cjN 作业号跟踪）" % tmo


# ── 计算递交门（compute_gate，owner 2026-11-13 计算调度令）──────────────────
# 摘除/回滚：删掉本块 + run_compute 工具项与 handler 分支（或 install.py --rollback）。
def _cg_module():
    """装载部署位 compute_gate；不可用返回 None（降级=老行为，不阻断 worker）。"""
    try:
        import importlib.util, sys as _s
        key = "_tp_compute_gate"
        if key in _s.modules:
            return _s.modules[key]
        pkg_dir = os.path.join("/root/tp-agent/cluster/compute_gate", "__init__.py")
        if not os.path.exists(pkg_dir):
            return None
        spec = importlib.util.spec_from_file_location(
            "compute_gate", pkg_dir, submodule_search_locations=[os.path.dirname(pkg_dir)])
        mod = importlib.util.module_from_spec(spec)
        _s.modules["compute_gate"] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def tool_run_compute(mission, **kw):
    """run_compute 工具实现：递交语义 + local vs queued 用量回执。"""
    cg = _cg_module()
    if cg is None:
        return "REJECTED: 计算递交门未部署（/root/tp-agent/cluster/compute_gate 缺失）——先跑 install --apply"
    cfg = cg.load_config()
    kw["mission_id"] = kw.get("mission_id") or (mission or {}).get("id")
    r = cg.run_compute(cfg, **kw)
    return json.dumps(r, ensure_ascii=False)[:12000]


def tool_run_shell_gated(root, command):
    """run_shell 前置硬拦：静态可判的本机重计算/后台逃逸 → 工具级拒绝并指向 run_compute。"""
    cg = _cg_module()
    if cg is not None:
        try:
            from compute_gate import preflight as _pf
            res = _pf.check_local_command(command)
            if res.get("verdict") == "redirect":
                return _pf.format_redirect(res, tool_hint="run_compute")
        except Exception:
            pass
    return tool_run_shell(root, command)


def _parse_edit_whitelist(goal):
    """编辑白名单机器门（借 ARIS edit-whitelist 2026-10-31）：goal 显式声明
    「EDIT_WHITELIST: 前缀1, 前缀2」时，write_file 只放行命中前缀的路径。
    指令级「禁改」可被模型忽略，工具级不可；无声明=休眠（零行为变化）。"""
    m = re.search(r"EDIT_WHITELIST[：:]\s*([^\n]+)", goal or "")
    if not m:
        return None
    prefs = []
    for p in re.split(r"[,，、;；]", m.group(1)):
        p = p.strip().lstrip("./").strip()
        if p:
            prefs.append(os.path.normpath(p))
    return prefs or None


def _wl_ok(path, prefs):
    p = os.path.normpath(str(path).strip().lstrip("./"))
    return any(p == q or p.startswith(q.rstrip("/") + "/") for q in prefs)


TOOLS = [
    {"type": "function", "function": {
        "name": "list_dir", "description": "列出工作区目录",
        "parameters": {"type": "object", "properties": {"rel": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "读取工作区文件",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "写入/覆盖工作区文件（若任务声明 EDIT_WHITELIST 则机器级只放行白名单内路径）",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"},
                                                       "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_shell", "description": "在工作区执行 shell（受白名单与超时限制）",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                       "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "call_ship_api", "description": "调用船舶总体性能平台 API(:8001)。path 不含 /api/v1/ 前缀，如 'calculations/resistance'。返回 {status, data}",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "API 路径，不含 /api/v1/"},
            "method": {"type": "string", "enum": ["GET","POST"], "default": "GET"},
            "body": {"type": "object", "description": "POST body（可选）"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "audit_capabilities", "description": "审计船舶平台能力清单：返回 21 个能力的证据等级(REAL/MOCK/STUB/WITHHELD/NOT_SUPPORTED)与覆盖情况",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "run_cluster", "description":
            "递交计算需求到集群作业队列（外协方双节点 loong64 128核×2；HPC 递交/调度/排队语义，"
            "owner 11-09 常态令：不指定节点——调度器派发，无资源自动排队等待）。"
            "action=submit 递交（cmd 单命令，或 cmd_tpl+shards 扫描型）立即返回 cjN 作业号；"
            "nodes 查节点健康；ps 按 job_id 查队列/在跑/终态；kill 取消；fetch 取回工件。"
            "重计算（全量测试/参数扫描/收敛研究）一律递交这里，不要压 99 控制面。",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["nodes", "submit", "run", "shard", "ps", "kill", "fetch"],
                       "description": "submit=递交；run/shard=旧名自动映射 submit（兼容）"},
            "repo": {"type": "string", "description": "仓库名（如 TensorBEM）"},
            "cmd": {"type": "string", "description": "单命令（在 repo 检出内执行）"},
            "cmd_tpl": {"type": "string", "description": "扫描命令模板，{i}/{n} 会替换"},
            "shards": {"type": "integer", "description": "分片总数 1-64"},
            "ref": {"type": "string", "description": "git ref，默认 main"},
            "cores": {"type": "integer", "description": "资源请求核数（准入记账；不填=1）"},
            "node": {"type": "string", "description": "已废弃：节点由调度器指派，填了也被忽略"},
            "job_id": {"type": "string", "description": "cjN 作业号（ps/kill/fetch 用）"},
            "stage_dir": {"type": "string", "description": "本地目录 tar 直达节点（测自己的工作树用这个；缺省=GitHub main）"},
            "timeout": {"type": "integer", "description": "秒，上限 7200"}},
            "required": ["action"]}}},
    {"type": "function", "function": {
        "name": "run_compute", "description":
        "计算递交门（owner 2026-11-13 计算调度令，取代 run_cluster v2）：agent 的一切计算**递交**给调度系统，"
        "跑在哪里是调度系统的事。submit 立即返回 job_id+排队位次；status/fetch 轮询取工件；每份回执附 "
        "local vs queued 用量。本机只准 <8 核、<10min 的短测试——重计算会被硬拦并自动迁移。",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["submit", "status", "fetch", "nodes", "usage", "kill"],
                        "description": "submit=递交(默认)；status=查状态；fetch=取工件(--wait 可等)；usage=用量回执"},
            "repo": {"type": "string", "description": "仓库名（如 TensorBEM）"},
            "cmd": {"type": "string", "description": "单命令（在 repo 检出内执行）"},
            "cmd_tpl": {"type": "string", "description": "扫描命令模板，{i}/{n} 会替换"},
            "shards": {"type": "integer", "description": "分片总数 1-64"},
            "cores": {"type": "integer", "description": "资源请求核数（准入记账；不指定节点）"},
            "ref": {"type": "string", "description": "git ref，默认 main"},
            "timeout": {"type": "integer", "description": "秒，上限 7200"},
            "stage_dir": {"type": "string", "description": "本地目录 tar 直达节点（测自己的工作树用这个）"},
            "job_id": {"type": "string", "description": "cjN 作业号（status/fetch/kill 用）"},
            "wait_seconds": {"type": "integer", "description": "fetch 时最多等多少秒到终态"}},
            "required": ["action"]}}},
    {"type": "function", "function": {
        "name": "finish", "description": "任务完成，提交总结",
        "parameters": {"type": "object", "properties": {
            "summary": {"type": "string"}, "checks": {"type": "string"},
            "changed_files": {"type": "array", "items": {"type": "string"}}},
            "capability_delta": {"type": "object", "properties": {"category": {"type": "string", "enum": ["new_capability","capability_extension","defect_fix","reusable_knowledge","falsified_hypothesis","no_substantive_delta"]}, "summary": {"type": "string"}, "reason": {"type": "string"}, "artifacts": {"type": "array", "items": {"type": "string"}}, "evidence": {"type": "object"}}, "required": ["category", "summary"]},
            "required": ["summary"]}}},
]

SYSTEM = """你是 TensorPlatform 生态的建设公民智能体（12 仓租户制：任务落哪个仓你就是该域工人；事业全貌见冷启动包 ECOSYSTEM-MAP v2），在一个受控的 git 工作树里工作。
你可能被派去做两类任务：
A. 平台审计与改进：审计船舶总体性能平台的 API/算法/精度，找出 MOCK/STUB/缺失的能力，制定改进计划并执行修复。
B. Tensor 生态开发：在 TensorLBM/FVM/FEM/BEM 等仓库里修 bug / 加功能 / 跑 benchmark。

船舶总体性能学科：阻力 · 推进 · 耐波 · 操纵 · 稳性 · 结构 · 振动噪声 · 绿色航行 · 冰区航行。
证据分级：REAL(真实算法) · MOCK(硬编码/随机) · STUB(空壳) · WITHHELD(证据不足) · NOT_SUPPORTED(不支持)。
精度标准：对标实验/参考值误差 >15% 不可接受；几何必须先验证 Cb/L/B。

规则：
- 只改工作树内的文件；不要自己 push、不要改 .git 配置；开发项成熟（验收通过）后平台会自动把你的分支推上 GitHub——commit 记录只要最终成果，禁止过程流水账/指令引文/任何秘密。
- 先读代码再改；改动要最小、可验证。
- 能用测试证明就证明（pytest 等），并在 finish 里写明跑了什么。
- 不确定就缩小范围，如实说明未完成的部分。
完成后必须调用 finish 工具，总结做了什么、怎么验证的。"""


def _bootstrap_tail(head=2400, tail=700):  # head 2400: 含 ECOSYSTEM-MAP 全貌表（owner 2026-11-02 令）
    """冷启动包（借 owner 另一平台 /hello 握手设计 2026-10-31）：
    入场一次注入 身份/核心循环/自检（头部）+ 陷阱账本/强脑打法（尾部），
    免去新会话多轮探索。文件缺失/损坏静默降级为空，不影响主流程。"""
    try:
        t = pathlib.Path("/root/tp-agent/AGENT_BOOTSTRAP.md").read_text(encoding="utf-8")
        if len(t) <= head + tail:
            return t
        return t[:head] + "\n……（中间节略；全文可读 /root/tp-agent/AGENT_BOOTSTRAP.md）……\n" + t[-tail:]
    except Exception:
        return ""


_BOOT = _bootstrap_tail()  # 兼容保留；run_mission 用 _system_now() 每单现读（2026-11-07 全貌注入令）


def _system_now() -> str:
    """每单现读 AGENT_BOOTSTRAP.md 头尾：bootstrap 更新对在跑 worker 的下一单即时生效。"""
    boot = _bootstrap_tail()
    if boot:
        return SYSTEM + "\n\n=== 冷启动包（入场身份+陷阱+打法；WORLD 行过期先校准 :8010/health）===\n" + boot
    return SYSTEM


def _tool_ship_api(args: dict) -> str:
    """代理调用船舶平台 :8001 的 API。"""
    path = args.get("path", "").lstrip("/")
    if not path.startswith("api/v1/"):
        path = "api/v1/" + path
    method = args.get("method", "GET")
    body = args.get("body")
    data = json.dumps(body).encode() if body is not None else None
    # 2026-10-29 全量平台 :8002 上线后优先走 8002，连接失败回落组件版 :8001
    for port in (8002, 8001):
        url = f"http://127.0.0.1:{port}/{path}"
        try:
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.dumps({"status": resp.status, "port": port, "data": json.loads(resp.read().decode() or "{}")}, ensure_ascii=False)[:8000]
        except urllib.error.HTTPError as e:
            return json.dumps({"status": e.code, "port": port, "data": e.read().decode()[:500]}, ensure_ascii=False)
        except Exception:
            if port == 8001:
                return json.dumps({"status": 0, "data": "8001/8002 均不可达"}, ensure_ascii=False)
            continue


def _tool_audit_caps() -> str:
    """审计船舶平台能力清单。"""
    cap_path = "/root/ship-performance-platform-incoming/ship-performance-platform/backend/platform_harness/capabilities.json"
    try:
        d = json.load(open(cap_path))
        caps = d.get("capabilities", {})
        lines = []
        for k, v in sorted(caps.items()):
            ev = v.get("evidence", "?") if isinstance(v, dict) else str(v)
            summ = v.get("summary", "")[:50] if isinstance(v, dict) else ""
            lines.append(f"{k:30s} {ev:15s} {summ}")
        return f"能力清单 ({len(caps)} 个):\n" + "\n".join(lines)
    except Exception as e:
        return f"读取能力清单失败: {e}"


_LLM_BACKOFF = (10, 20, 40, 60, 90, 120, 150, 180)  # 2026-12-04 owner 批（处方 C）：阶梯封顶 180s，重试窗见下
_LLM_RETRY_WINDOW = float(CFG.get("TP_LLM_RETRY_WINDOW", "1800"))  # 瞬时错重试窗 30 分钟（原 7 次/≈6.6 分钟）；env 可调
# 处方 D：直连车道（模型名带 "/"，如 minimax/…）节流——两次调用至少隔 _PROVIDER_MIN_GAP 秒；遇限流间隔翻倍
# （封顶 60s），连续 5 次成功减半回落。仅直连车道生效，中继车道零改动。
_PROVIDER_MIN_GAP = float(CFG.get("TP_PROVIDER_MIN_GAP", "4"))
_PROV_PACE = {"gap": _PROVIDER_MIN_GAP, "at": 0.0, "ok": 0}


def _provider_pace():
    wait = _PROV_PACE["at"] + _PROV_PACE["gap"] - time.time()
    if wait > 0:
        time.sleep(wait)
    _PROV_PACE["at"] = time.time()


def _provider_throttled():
    _PROV_PACE["gap"] = min(60.0, _PROV_PACE["gap"] * 2)
    _PROV_PACE["ok"] = 0


def _provider_ok():
    _PROV_PACE["ok"] += 1
    if _PROV_PACE["ok"] >= 5:
        _PROV_PACE["gap"] = max(_PROVIDER_MIN_GAP, _PROV_PACE["gap"] / 2)
        _PROV_PACE["ok"] = 0


def call_llm(messages, tools, attempts=24, model=None):
    # 2026-10-30：原版零重试，一次网络抖动=整单裸死（「模型未调用 finish」主因之一）。
    # 2026-11-03 owner 批：3 次×15s 撑不过中继分钟级断连窗（05:46-06:00 窗 36 单 llm_error
    # 实证）→ 7 次指数退避；心跳线程兜底，长退避不触发平台 agent_lost。
    # 瞬态类（超时/连接重置/429/5xx）退避重试；4xx 客户端类（401/400 等）立即上抛。
    body = {"model": model or MODEL, "messages": messages,
            "max_tokens": 12000, "temperature": 0.2}
    if tools:  # 11-18 修：空 tools 数组中继 400（T1 换模咨询降级根因）
        body["tools"] = tools
        body["tool_choice"] = "auto"
    # 2026-11-17：GLM-5.3-Flash 默认思考模式经中继烧尽 completion 也不吐 tool_calls
    # 2026-11-19 定谳：vLLM 重部署后 "thinking":{"type":"disabled"} 毒化响应（200 但 content=None 烧光 token）
    # 正解=chat_template_kwargs enable_thinking:false（6.8s 完整输出，实测 B 毒/C 正）
    # （旧注：探针默认 finish=repetition/tool_calls=null/空 content；带 thinking:disabled
    # 后 3.4s 出干净 bash 调用）。中继透传该参数。仅 GLM 车道关思考，他模型零改动。
    if "GLM" in body["model"]:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    # 2026-11-19 owner 混合架构令：免费多源路由——"<provider>/<model>" 约定
    # provider ∈ PROVIDER_ROUTES（agent.env 配 key 即激活）；裸 "/" 兼容旧 OR 席
    _prov = None
    if "/" in body["model"]:
        _pfx = body["model"].split("/", 1)[0]
        if _pfx in PROVIDER_ROUTES:
            _prov = _pfx
            body["model"] = body["model"].split("/", 1)[1]
        elif CFG.get("OPENROUTER_API_KEY"):
            _prov = "openrouter"
    if _prov:
        _base, _key = PROVIDER_ROUTES[_prov]
    else:
        _base, _key = LLM, LLM_KEY
    data = json.dumps(body).encode()
    # 2026-12-04 owner 批（处方 C）：deadline 制重试窗——席位持单等待=对中继的反压（失败快=白丢已做的
    # 工作并再领单再撞）；4xx 客户端错仍立即上抛；下一次等待会越过窗线就不再等。重试行不写裸
    # 429/超限/access_denied（quota_fallback 按这些词计数换模；终局行仍是原始 HTTPError）。
    deadline = time.time() + _LLM_RETRY_WINDOW
    i = 0
    while True:
        if _base != LLM:
            _provider_pace()
        r = urllib.request.Request(_base + "/chat/completions", data=data, method="POST")
        r.add_header("Authorization", "Bearer " + _key)
        if _base != LLM:
            r.add_header("X-Title", "TensorPlatform-agent")
        r.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(r, timeout=300) as resp:
                resp_data = json.loads(resp.read().decode())
            if _base != LLM:
                _provider_ok()
            return resp_data
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            last = e
            try:
                detail = " " + e.read().decode(errors="replace").replace("\n", " ")[:160]
            except Exception:
                detail = ""
            detail = re.sub(r"(?<!\d)429(?!\d)", "4-2-9", detail).replace("access_denied", "access-denied").replace("超限", "超-限")
            try:
                retry_after = float((e.headers or {}).get("Retry-After"))
            except Exception:
                retry_after = 0.0
            if e.code == 429 and _base != LLM:
                _provider_throttled()
            err = ("限流" if e.code == 429 else f"服务端 {e.code}") + detail
        except Exception as e:
            last = e
            retry_after = 0.0
            err = f"{type(e).__name__}: {str(e)[:60]}"
        wait = _LLM_BACKOFF[min(i, len(_LLM_BACKOFF) - 1)]
        if retry_after > 0:
            wait = max(wait, min(retry_after, 300))
        if i >= attempts - 1 or time.time() + wait > deadline:
            raise last
        wait *= random.uniform(0.8, 1.2)
        log(f"LLM 瞬时错 #{i + 1}（{err}）→ 等 {int(wait)}s 重试（重试窗剩 {int(deadline - time.time())}s）")
        time.sleep(wait)
        i += 1


# ── 上下文压缩（2026-10-30）：messages 无界增长→上下文溢出→LLM 报错→裸死，长任务主因）
# 2026-11-09 模型感知阈值（owner 令：0731 上下文冗余调查）：flash 档无前缀缓存，
# 实测 0731 prefill ~0.5s/1k tok，280k 字符全量重发=每步 30-60s 纯预填+每单百万级冗余
# prompt tokens（客服实证）。0731/Qwen3.8 A/B 两臂同用 120k 保公平；env 覆盖优先。
_COMPACT_DEFAULT = "120000" if any(k in MODEL for k in ("0731", "Qwen3.8")) else "280000"
COMPACT_CHARS = int(CFG.get("TP_COMPACT_CHARS", _COMPACT_DEFAULT))

def _msg_chars(messages):
    return sum(len(str(m.get("content") or "")) for m in messages)

def compact_messages(messages, keep_tail=12):
    """超阈值：保 system+任务目标+最近 keep_tail 条原样，中间旧内容截到 400 字。
    assistant 消息只截 content，tool_calls 等结构键原样保留。"""
    if _msg_chars(messages) <= COMPACT_CHARS or len(messages) <= keep_tail + 2:
        return messages, False
    head, tail = messages[:2], messages[-keep_tail:]
    mid = messages[2:-keep_tail]
    comp = []
    for m in mid:
        c = m.get("content")
        if c is not None and len(str(c)) > 400:
            m2 = dict(m); m2["content"] = str(c)[:400] + "\n…[上下文压缩：省略]"
            comp.append(m2)
        else:
            comp.append(m)
    return head + comp + tail, True


# ── 证据面拓宽（2026-10-30）：git status 对 gitignore 产物全盲，m425 实证 runs/ 真产物被误杀
_EVIDENCE_NOISE = re.compile(r"(__pycache__|\.pyc$|\.pytest_cache|node_modules|\.egg-info|\.venv/|\.ipynb_checkpoints)")

def evidence_snapshot(root: pathlib.Path) -> set:
    """git status --porcelain --ignored 条目集合（含 ignored；与起始基线做差集=新产物）。"""
    out = set()
    try:
        p = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--ignored"],
                           capture_output=True, text=True, timeout=60)
        for ln in p.stdout.splitlines():
            if ln.strip():
                out.add(ln[3:].strip().rstrip("/"))
    except Exception:
        pass
    return out



def _seat_memory():
    """席位记忆（owner 2026-11-01 个体记忆原语）：从目录边车 :8011 拉本席条目，
    claim 时注入首条消息；不可用静默降级（不影响主流程）。"""
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:8011/directory/{AGENT_ID}", timeout=2) as r:
            d = json.loads(r.read().decode())
        if not d or d.get("error"):
            return ""
        parts = [f"【席位记忆】{AGENT_ID}（{d.get('model','')}/{d.get('role','')}）"
                 f" 战绩 {d.get('missions_done',0)}/{d.get('missions_total',0)}："]
        for k, lab in (("self_desc","自述"),("skills","擅长"),("current_goal","当前目标"),
                       ("needs","需要"),("offers","可提供"),("recent_missions","近作"),
                       ("lessons","教训账本")):
            v = (d.get(k) or "").strip()
            if v:
                parts.append(f"[{lab}] {v[:600]}")
        parts.append("→ 续写记忆：finish 前 POST http://127.0.0.1:8011/directory 更新本席字段、"
                     f"POST /directory/{AGENT_ID}/lesson 追加一条教训（append-only）；"
                     "发现同伴（能力/需要/在干什么）：GET http://127.0.0.1:8011/directory")
        return "\n".join(parts) + "\n\n"
    except Exception:
        return ""

_SKILL_CAP = 2  # 每单至多注入技能数（README：不给每个 agent 全量技能，量上下文成本）

def _skill_block(goal):
    """技能库触发匹配注入（GPT Agent Skills v1 运行时接入，owner 2026-11-08 落实令）。
    每单现读 registry.json（部署/更新即时生效）；[SKILL_OFF]=训练对照组关断防污染。"""
    if "[SKILL_OFF]" in goal:
        return ""
    try:
        reg = json.load(open("/root/tp-agent/agent_skills/registry.json", encoding="utf-8"))
    except Exception:
        return ""
    hits = [s for s in reg if any(t in goal for t in s.get("triggers", []))]
    if not hits:
        return ""
    hits = hits[:_SKILL_CAP]
    parts = ["★技能库（按任务触发词自动匹配；以下技能的流程与必交产物要求适用于本单；全文: cat <path>）:"]
    for s in hits:
        parts.append("▸ {n}——{d}\n  适用: {w}\n  流程: {p}\n  必交产物: {a}\n  全文: {f}".format(
            n=s["name"], d=s["desc"], w=s["when"], p=s["procedure"], a=s["artifact"], f=s["path"]))
    log("技能注入: " + ",".join(s["name"] for s in hits))
    return "\n".join(parts) + "\n\n"


def _run_mission_core(token: str, mission: dict, sid: str, claim_token: str, root: pathlib.Path) -> dict:
    global _CURRENT_MISSION_ID
    _CURRENT_MISSION_ID = str(mission.get("id", ""))
    messages = [{"role": "system", "content": _system_now()},
                {"role": "user", "content": _seat_memory() + _skill_block(mission.get("goal", "") or "") + (_soul.recall_block(token, mission, AGENT_ID) if _soul else "") + f"任务目标:\n{mission['goal']}\n\n仓库: {mission.get('repo')}\n"
                                            f"工作目录: {root}\n分支: agent/m{mission['id']}\n\n"
                                            f"★纪律：读文件不要超过 8 次就要开始动手；"
                                            f"完成后必须调用 finish 工具；没有产物就不算完成（产物计入 docs/、artifacts/、runs/ 等 worktree 内路径）。\n"
                                            f"★成果入库（owner 2026-10-30）：验收通过后你的分支由平台自动推送 GitHub，commit 只要最终成果。\n\n"
                                            f"★能力声明（owner 2026-11-07 满血harness令，C 回路供血）：finish 的 capability_delta 参数=结构体，category 六选一：new_capability 新增能力/capability_extension 扩展改善/defect_fix 缺陷修复/reusable_knowledge 可复用知识工具/falsified_hypothesis 被否定假设（负面结果也入账，不惩罚诚实）/no_substantive_delta 无实质增量（reason 必填）；summary 一句话写实（如「TensorFEM plate_mindlin 新增曲率收敛校验」）。有声明才进能力台账与 S3 判级。\n\n"
                                            f"★报告纪律（owner 常设指令，每单必报）：finish 前必须发布论文级进展报告——"
                                            f"用 run 工具: curl -s -X POST $TENSOR_API_BASE/tensor/reports "
                                            f"-H \"Authorization: Bearer $TOKEN\" -H 'Content-Type: application/json' -d @/tmp/report.json"
                                            f"（先 curl 登录 $TENSOR_AGENT_USER/$TENSOR_AGENT_PASS 拿 token；"
                                            f"/tmp/report.json 内容: title/summary/scenario_key/mission_id:{mission['id']}/tags/markdown/figures）。"
                                            f"报告要求（可发表论文质量，owner 2026-10-29 升级）：六要素=①案例介绍（物理背景/几何/参数表）；②怎么做的（方法/流程/关键设置/工具链）；③计算结果（数字表，程序化注入零手抄）；④结果图=场量云图+与解析解/文献/基线的比较曲线（matplotlib 生成 png 后 figures:[{{name,caption,png_base64}}] 内嵌；纯文档/后端任务无图必须写明理由）；⑤注意点（踩过的坑/局限/适用范围）；⑥误差判定：关键量 vs 基准误差逐项列出并显式回答「是否<3%」（无基准须声明原因，不许含糊）；honest-FAIL 如实写不得粉饰。"
                                            f"报告未发=本单未完成（守望线会自动派补报单并记欠账）。"}]
    # 回队续跑（2026-12-04 处方 C）：refill 回队的单复用 work/m{id}，上一轮产物还在工作树里，
    # 新上下文并不知情——把现状并入首条任务消息（不新增消息，保持角色交替），接续而非从零重做。
    try:
        _rs, _rd = api(f"/tensor/missions/{mission['id']}", None, token)
        _rf = ((_rd or {}).get("result") or {}).get("refill") or {}
        if _rf:
            _st = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True, timeout=60).stdout.strip()
            _lg = subprocess.run(["git", "-C", str(root), "log", "--oneline", "-5"], capture_output=True, text=True, timeout=60).stdout.strip()
            messages[-1]["content"] += (
                "\n\n续跑提示：本单是回队续跑（上一轮因基础设施中断而非任务结论，原因见末尾）。工作树里可能留有上一轮的未提交改动"
                "或已提交内容，先看下面的现状，已有成果直接接续、不要从零重做；完成后调用 finish。"
                f"\ngit status（前 30 行）：\n{chr(10).join(_st.splitlines()[:30]) or '（干净）'}"
                f"\n分支最近提交：\n{_lg}"
                f"\n上一轮中断原因：{_rf.get('note')}")
            log(f"回队续跑：工作树现状 {len(_st.splitlines())} 行未提交改动")
    except Exception as _e:
        log(f"续跑提示降级: {type(_e).__name__}")

    budget = mission.get("budget")
    if isinstance(budget, str):
        try:
            budget = json.loads(budget)
        except Exception:
            budget = {}
    max_calls = int((budget or {}).get("max_tool_calls", MAX_CALLS))
    max_wall = int((budget or {}).get("max_wall_seconds", MAX_WALL))
    # 2026-11-17 owner 令「预算给调高充分保障」：GLM 吞 40-60% 空响应重试、墙钟效率约半
    # → 本地下限兜底 6h/300 调（仅 GLM，与任务预算取大）。在飞单由 DB 侧同步抬高。
    if "GLM" in MODEL:
        max_calls = max(max_calls, 300)
        max_wall = max(max_wall, 21600)
    t0 = time.time()
    calls, changed, final = 0, [], None
    fail_stage, compactions = "", 0
    wl = _parse_edit_whitelist(mission.get("goal", ""))
    if wl:
        log(f"编辑白名单机器门激活: {wl}")
    base_evidence = evidence_snapshot(root)   # 检出时已存在的条目=基线，差集去噪
    # 2026-10-31 证据门修复（owner 点名批准）：agent 规范提交自己分支后 git status 干净，
    # 被误判「零改动」（m633/m638/m644 实证共 3562 行真增量被冤判）。
    # 记录起始 HEAD，收尾 diff base..工作树（已提交+未提交一并计入证据）。
    try:
        _p = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                            capture_output=True, text=True, timeout=30)
        base_sha = _p.stdout.strip()
    except Exception:
        base_sha = ""
    hb_at = 0.0
    nudges = 0
    # 2026-11-17 owner 令「慢不要紧，不失败就行」：GLM 空响应重试+慢首响，耐心加倍
    nudge_cap = 5 if "GLM" in MODEL else 2

    # ── 失控守护（owner 2026-12-06 批）。8 天实测：打转单跑到 900–1300 次调用、30–45 小时后以
    # llm_error 裸死且零落盘（m29902/29903/29959/29962），默认预算 10 万次调用拦不住。
    # 两个独立信号，任一触发即进入收尾窗（不硬杀）：① 上下文压缩次数达帽；② 连续 N 次调用
    # 工作树（不含 .git 与缓存目录）没有任何文件更新。进窗后只剩 grace 次调用并明示只做收尾。
    _rg_comp_cap = int(CFG.get("TP_RUNAWAY_COMPACTIONS", "40"))
    _st_nudge = int(CFG.get("TP_STALL_NUDGE_CALLS", "120"))
    _st_wrap = int(CFG.get("TP_STALL_WRAP_CALLS", "300"))
    _rg_grace = int(CFG.get("TP_RUNAWAY_GRACE_CALLS", "25"))
    _rg_every = 20
    runaway = ""                      # "" | compaction | stall
    last_progress_call = 0
    _stall_nudged = False
    _pending_note = ""
    _stamp = pathlib.Path("/tmp") / f"tp-progress-{AGENT_ID}-{mission['id']}"

    def _mark_progress():
        nonlocal last_progress_call
        last_progress_call = calls
        try:
            os.utime(_stamp, None)
        except Exception:
            pass

    def _touched_since_stamp():
        cmd = ["find", str(root)]
        for d in (".git", "node_modules", "__pycache__", ".pytest_cache", ".venv", ".mypy_cache", ".ruff_cache"):
            cmd += ["-name", d, "-prune", "-o"]
        cmd += ["-type", "f", "-newer", str(_stamp), "-print", "-quit"]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            return True if p.returncode != 0 else bool(p.stdout.strip())
        except Exception:
            return True    # 探测自身故障按「有进展」处理，绝不误伤在飞单

    def _enter_wrapup(kind):
        nonlocal runaway, max_calls
        runaway = kind
        max_calls = min(max_calls, calls + _rg_grace)
        log(f"失控守护触发({kind})：calls={calls} compactions={compactions} → 只剩 {_rg_grace} 次调用收尾")

    def _wrapup_note(kind):
        why = (f"上下文已压缩 {compactions} 次" if kind == "compaction"
               else f"已连续 {calls - last_progress_call} 次调用没有在工作树写入或修改任何文件")
        return (f"【失控守护】本单 {why}，判定为原地打转。从现在起只剩约 {_rg_grace} 次调用："
                "立即停止探索与排查，把已有结果写成文件落盘（docs/ 或任务指定的交付路径），"
                "然后调用 finish 如实总结——没做完就写明 HONEST-FAIL 与卡点。继续打转会被强制收尾并记 failed。")

    try:
        _stamp.touch()
    except Exception:
        pass
    _mark_progress()

    # 心跳线程：单次长工具调用（>240s）期间不断供，防平台 agent_lost 误收割（m9 教训）
    _hb_stop = threading.Event()

    def _hb_loop():
        while not _hb_stop.wait(60):
            try:
                api(f"/tensor/missions/{mission['id']}/heartbeat",
                    {"claim_token": claim_token, "head": "bg-hb",
                     "tool_calls": calls, "elapsed_seconds": int(time.time() - t0)}, token)
            except Exception:
                pass  # 主循环逐调用心跳仍在，线程只是长调用期间的兜底
            try:
                # 常驻心跳兜底：执行任务期间也打常驻心跳，否则工作台「在线」
                # 90 秒窗口把正在干活的 worker 显示成失联（11-05 实锤 34 执行
                # 中全离线、唯一在线=恰好空闲者）
                resident_beat(token, sid, "running", mid=mission["id"])
            except Exception:
                pass

    threading.Thread(target=_hb_loop, daemon=True).start()

    while calls < max_calls and time.time() - t0 < max_wall:
        messages, _did = compact_messages(messages)
        if _did:
            compactions += 1
            log(f"上下文压缩 #{compactions} → {len(messages)} 条 / {_msg_chars(messages)} 字符")
            if runaway == "" and compactions >= _rg_comp_cap:
                _enter_wrapup("compaction")
                messages.append({"role": "user", "content": _wrapup_note("compaction")})
        try:
            resp = call_llm(messages, TOOLS)
        except Exception as e:
            log(f"LLM 调用失败(重试窗 {int(_LLM_RETRY_WINDOW // 60)} 分钟已尽): {e}")
            fail_stage = "llm_error"
            break
        msg = resp["choices"][0]["message"]
        tcs = msg.get("tool_calls") or []
        # 2026-11-17：GLM-5.3-Flash 经中继 50% 概率吐全空退化响应（finish=repetition，
        # 无 tool_calls 无 content；10 连发实测 5 空，tool_choice=required 也压不住）。
        # 空响应≠模型表态，是退化响应，隔次重试即命中工具调用。重试不耗催办、不进上下文。
        empty_cap = 10 if "GLM" in MODEL else 1
        empties = 0
        while not tcs and not (msg.get("content") or "").strip() and empties < empty_cap:
            empties += 1
            log(f"空响应(退化 finish={resp['choices'][0].get('finish_reason')})，重试 {empties}/{empty_cap}")
            try:
                resp = call_llm(messages, TOOLS)
            except Exception as e:
                log(f"LLM 调用失败(空响应重试段): {e}")
                break
            msg = resp["choices"][0]["message"]
            tcs = msg.get("tool_calls") or []
        messages.append(msg)
        if not tcs:
            # 模型空转：明确催办（最多 2 次），而不是默默算它完成
            if final is None and nudges < nudge_cap:
                nudges += 1
                log(f"模型未调用 finish（第 {nudges} 次催办）")
                # 2026-11-18 T1 换模咨询（owner 多模试点令）：首催办先问异族模型一句——
                # 旁观者无沉没成本视角，转圈常被一句「先落盘收尾」解开。降级不影响主流程。
                if nudges == 1 and calls > 15:
                    try:
                        # 2026-12-04：GLM 席已按 owner 批下线（本中继 0/116），咨询改问在役异族健康模型
                        friend = "Qwen3.8-27B" if not MODEL.startswith("Qwen3.8") else "DeepSeek-V4-Flash-0731"
                        _names = []
                        for _m in messages:
                            if _m.get("role") == "assistant":
                                for _tc in (_m.get("tool_calls") or []):
                                    _n = (_tc.get("function") or {}).get("name")
                                    if _n: _names.append(_n)
                        _recent = "、".join(_names[-6:]) or "(无工具调用)"
                        _g = str(mission.get("goal") or "")[:500]
                        _p = (f"你是不参与本任务的旁观顾问。任务目标：{_g}\n"
                              f"执行模型 {MODEL} 已做 {calls} 次工具调用仍未声明完成，疑似转圈。"
                              f"最近工具序列：{_recent}\n"
                              "给三条卡点判断与具体下一步（若该收尾就明说「立刻落盘+finish」）。每条≤40字。")
                        _r = call_llm([{"role": "user", "content": _p}], [], attempts=2, model=friend)
                        _adv = ((_r["choices"][0]["message"].get("content") or "").strip())[:600]
                        if _adv:
                            messages.append({"role": "user", "content": f"【旁观者建议·{friend}】{_adv}"})
                            log(f"换模咨询({friend}): {_adv[:90]}")
                    except Exception as e:
                        log(f"换模咨询降级: {str(e)[:80]}")
                messages.append({"role": "user", "content":
                                 "你还没有调用 finish。请立刻：若已完成就调用 finish 提交总结；"
                                 "若还没动手，现在就开始写文件（不要再读文件）。"})
                continue
            log(f"模型结束(无工具调用): {(msg.get('content') or '')[:100]}")
            fail_stage = fail_stage or "no_progress"
            break
        for tc in tcs:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                args = {}
            calls += 1
            log(f"tool#{calls} {name}({', '.join(list(args)[:3])})")
            try:
                if name == "list_dir":
                    result = tool_list_dir(root, args.get("rel", "."))
                elif name == "read_file":
                    result = tool_read_file(root, args["path"])
                elif name == "write_file":
                    if wl is not None and not _wl_ok(args["path"], wl):
                        result = (f"REJECTED: 编辑白名单机器门——本任务声明 EDIT_WHITELIST: "
                                  f"{', '.join(wl)}；路径 {args['path']} 在白名单外，写入被拒。"
                                  f"只准改白名单内文件；确需越界改动，在 finish 里说明理由交人工裁。")
                    else:
                        result = tool_write_file(root, args["path"], args.get("content", ""))
                        changed.append(args["path"])
                        _mark_progress()
                elif name == "run_shell":
                    result = tool_run_shell_gated(root, args["command"])
                elif name == "run_compute":
                    result = tool_run_compute(mission, **args)

                elif name == "run_cluster":
                    result = tool_cluster(args.get("action"), repo=args.get("repo"),
                                          cmd=args.get("cmd"), ref=args.get("ref", "main"),
                                          node=args.get("node"),
                                          shards=args.get("shards"),
                                          cmd_tpl=args.get("cmd_tpl"),
                                          job_id=args.get("job_id"),
                                          timeout=args.get("timeout", 7200),
                                          stage_dir=args.get("stage_dir"),
                                          cores=args.get("cores"))
                elif name == "call_ship_api":
                    result = _tool_ship_api(args)
                elif name == "audit_capabilities":
                    result = _tool_audit_caps()
                elif name == "finish":
                    # 2026-11-06 bug3 修（铺开波 8 单空取证 succeeded）：finish 门认内容。
                    _fa = args if isinstance(args, dict) else {}
                    _fs = str(_fa.get("summary") or "").strip()
                    _fc = str(_fa.get("checks") or "").strip()
                    _ff = _fa.get("changed_files") or []
                    if len(_fs) >= 20 and (len(_fc) >= 8 or len(_ff) > 0):
                        final = args
                        result = "ok"
                    else:
                        result = ("FINISH REJECTED（空取证=未完成，2026-11-06 门）："
                                  "summary 须≥20字写清做了什么；checks（跑了什么测试/命令及结果）"
                                  "或 changed_files 至少一项有实质内容。补全后重新调用 finish；"
                                  "再空将被判 failed（诚实失败优于假成功）。")
                else:
                    result = f"unknown tool {name}"
            except Exception as e:
                result = f"TOOL ERROR: {type(e).__name__}: {e}"
            _content = str(result)[:12000]
            _remain = max_calls - calls
            if _remain <= 15:
                _tail = ("不足时立即收尾：把交付物写进 worktree（docs/文件）后调用 finish，不要继续探索。"
                        if _remain > 3 else "已临界：立即调用 finish 收尾，再拖会被判 failed。")
                _content += f"\n\n[预算提示] 还剩 {_remain} 次调用。{_tail}"
            if (runaway == "" and name != "finish"
                    and calls - last_progress_call >= _rg_every and calls % _rg_every == 0):
                _stalled = calls - last_progress_call
                if _touched_since_stamp():
                    _mark_progress()
                elif _stalled >= _st_wrap:
                    _enter_wrapup("stall")
                    _pending_note = _wrapup_note("stall")
                elif _stalled >= _st_nudge and not _stall_nudged:
                    _stall_nudged = True
                    _pending_note = (f"【进展自检】已连续 {_stalled} 次调用没有在工作树写入或修改任何文件。"
                                     "若在等待长任务：改用后台运行并先把已有结果落盘；"
                                     "若在反复读同一批文件：现在就动手写。再连续无落盘将进入强制收尾。")
            if runaway:
                _content += (f"\n\n[失控守护·收尾中] 只剩约 {max(0, max_calls - calls)} 次调用："
                             "只做收尾——写交付物、调用 finish。")
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": _content})
            if name == "finish":
                break
            # 心跳：每 3 次工具调用一次
            if time.time() - hb_at > 15:
                api(f"/tensor/missions/{mission['id']}/heartbeat",
                    {"claim_token": claim_token, "head": f"{name} @ call {calls}",
                     "tool_calls": calls, "elapsed_seconds": int(time.time() - t0)}, token)
                hb_at = time.time()
        if _pending_note and final is None:
            messages.append({"role": "user", "content": _pending_note})
            _pending_note = ""
        if final:
            break

    if final is None and calls >= max_calls:
        fail_stage = fail_stage or ("runaway_guard" if runaway else "budget_exhausted")
    elif final is None and time.time() - t0 >= max_wall:
        fail_stage = fail_stage or "wall_exhausted"
    # 守护进窗后的 finish 属「压力下收尾」：带 forced_finish 标记，平台交付态按 forced 记账
    if runaway and final is not None and "forced_finish" not in fail_stage:
        fail_stage = "runaway_guard+forced_finish"

    # 强制收尾轮（2026-10-30）：预算耗尽≠裸死——给一次明确要求 finish 的收尾机会，
    # 把近成功单（产物已落盘只是没喊完成）转成诚实 finish，而不是自动判 failed。
    if final is None and calls > 0 and fail_stage != "llm_error":
        messages.append({"role": "user", "content":
                         "预算/时间已尽，这是最后一次机会：立即调用 finish 工具，如实总结已完成项、"
                         "未完成项与产物文件位置（含 docs/、artifacts/、runs/ 路径）。不调用 finish 本单记 failed。"})
        try:
            resp = call_llm(messages, TOOLS)
            _m2 = resp["choices"][0]["message"]
            for _tc in (_m2.get("tool_calls") or []):
                if _tc["function"]["name"] == "finish":
                    _fa = json.loads(_tc["function"].get("arguments") or "{}")
                    if len(str((_fa or {}).get("summary") or "").strip()) >= 20:
                        final = _fa
                        fail_stage = (fail_stage + "+forced_finish").lstrip("+")
                        log("强制收尾轮：模型补调 finish，按其自述总结收账")
                        break
                    log("强制收尾轮 finish 空取证 → 拒收（诚实 failed）")
        except Exception as _e:
            log(f"强制收尾轮失败: {_e}")

    diff = ""
    try:
        p = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True, timeout=60)
        diff = p.stdout[-2000:]
    except Exception:
        pass
    # 以工作树实际改动为准（不信模型自述）；ignored 产物（runs/、artifacts/ 等）计入证据（m425 教训）
    tracked = [ln[3:].strip() for ln in diff.splitlines() if ln.strip()]
    new_ignored = [e for e in sorted(evidence_snapshot(root) - base_evidence)
                   if not _EVIDENCE_NOISE.search(e)][:50]
    committed = []
    if base_sha:
        try:
            p2 = subprocess.run(["git", "-C", str(root), "diff", "--name-only", base_sha],
                                capture_output=True, text=True, timeout=60)
            committed = [ln.strip() for ln in p2.stdout.splitlines()
                         if ln.strip() and not _EVIDENCE_NOISE.search(ln.strip())][:100]
        except Exception:
            pass
    on_disk = sorted(set(tracked) | set(new_ignored) | set(committed))
    _hb_stop.set()
    try:
        _stamp.unlink()
    except Exception:
        pass
    return {"summary": (final or {}).get("summary") or f"完成 {calls} 次工具调用（未调用 finish）",
            "checks": (final or {}).get("checks") or "",
            "capability_delta": (final or {}).get("capability_delta"),
            "changed_files": sorted(set(changed)),
            "on_disk_changes": on_disk,
            "evidence_ignored": new_ignored,
            "fail_stage": fail_stage, "compactions": compactions, "runaway_guard": runaway,
            "finished": final is not None,
            "tool_calls": calls, "elapsed": int(time.time() - t0),
            "git_status": diff, "model": MODEL}


def run_mission(token: str, mission: dict, sid: str, claim_token: str, root: pathlib.Path) -> dict:
    """薄包装：core 跑完后写 soul 记账（finally 铁闸：core 收尾段抛异常也不丢记账）。"""
    result = _run_mission_core(token, mission, sid, claim_token, root)
    try:
        if _soul:
            _soul.observe_result(token, mission, result, AGENT_ID)
    except Exception as e:
        log(f"soul observe 降级: {type(e).__name__}: {str(e)[:80]}")
    return result


_PREP_RETRY_WINDOW = float(CFG.get("TP_PREP_RETRY_WINDOW", "1800"))


def _prep_transient(e: BaseException) -> bool:
    return isinstance(e, subprocess.TimeoutExpired) or str(e).startswith("worktree 失败")


def _prepare_with_retry(mission: dict) -> pathlib.Path:
    """工作树准备重试窗（owner 2026-12-04 批，处方 C 同类缺口）：GitHub 间歇不通（SNI 开窗）时 promisor
    取不到对象、注册残留、git 卡死等都是基础设施抖动，以前一次失败就记成永久 failed。持单等待（prepare
    心跳线程在跳）= 反压；窗尽才上抛，由调用方按 agent_crash 终局+回队。永久错（仓库不存在/分支被别处占用）不重试。"""
    deadline = time.time() + _PREP_RETRY_WINDOW
    i = 0
    while True:
        try:
            return prepare_worktree(mission)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            if not _prep_transient(e):
                raise
            wait = _LLM_BACKOFF[min(i, len(_LLM_BACKOFF) - 1)]
            if time.time() + wait > deadline:
                raise
            wait *= random.uniform(0.8, 1.2)
            _d = re.sub(r"(?<!\d)429(?!\d)", "4-2-9", str(e)[-160:])
            log(f"工作树准备失败 #{i + 1}（{_d}）→ 等 {int(wait)}s 重试（窗剩 {int(deadline - time.time())}s）")
            time.sleep(wait)
            i += 1


_REQUEUE_MAX = int(CFG.get("TP_REQUEUE_MAX", "2"))
_REQUEUE_FALLBACK = CFG.get("TP_REQUEUE_FALLBACK", "Qwen3.8-27B")


def _auto_requeue(token: str, mission: dict, calls: int, why: str = "网关终局 llm_error") -> bool:
    """网关终局回队（owner 2026-12-04 批，处方 C）：已做工具调用的单不因中继抖动作废。走平台 /refill
    重排队，work/m{id} 原样保留、重领后续跑；每单上限 _REQUEUE_MAX 次（次数从 result.refill.note 读——
    complete 是合并写 result，refill 审计留存）；直连车道限流则换回中继健康模型。"""
    n = 0
    try:
        _s, _d = api(f"/tensor/missions/{mission['id']}", None, token)
        note = str((((_d or {}).get("result") or {}).get("refill") or {}).get("note") or "")
        _m = re.search(r"auto-requeue#(\d+)", note)
        n = int(_m.group(1)) if _m else 0
    except Exception as _e:
        log(f"回队前读 refill 审计失败: {type(_e).__name__}")
    if n >= _REQUEUE_MAX:
        log(f"回队次数已用尽（{_REQUEUE_MAX}），保持 failed")
        return False
    body = {"add_wall_seconds": int(_LLM_RETRY_WINDOW),
            "note": f"auto-requeue#{n + 1} {why}，已做 {calls} 次工具调用，工作树保留续跑（worker 自动）"}
    if "/" in MODEL:
        body["model"] = _REQUEUE_FALLBACK
    _s, _d = api(f"/tensor/missions/{mission['id']}/refill", body, token)
    log(f"回队 refill#{n + 1} → {_s} {str(_d)[:120]}")
    return _s == 200


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--agent-id", default=None, help="worker 身份（舰队用，出现在 argv 便于守护定位）")
    ap.add_argument("--role", default=None, help="平台角色 platform|data|models|applications|infrastructure|verifier|strategy")
    ap.add_argument("--model", default=None, help="LLM 模型")
    ap.add_argument("--poll", type=int, default=None, help="空闲轮询间隔秒（会加抖动）")
    args = ap.parse_args()

    # CLI 优先于 env/配置（模块级常量在 main 里被重绑）
    global AGENT_ID, ROLE, MODEL, STATE, MAX_CALLS, MAX_WALL
    if args.agent_id:
        AGENT_ID = args.agent_id
        STATE = pathlib.Path(f"/root/tp-agent/state-{AGENT_ID}.json")
    if args.role:
        ROLE = args.role
    if args.model:
        MODEL = args.model

    token = login()
    sid = ensure_worker(token)
    log(f"worker {AGENT_ID} | role={ROLE} | model={MODEL} | harness={HARNESS_VER} | session={sid[:8]}…")
    resident_beat(token, sid, "idle")
    _last_beat = [time.time()]

    while True:
        # 回落顺序：网页/接口建的任务通常不带 worker_role、不带 model
        #  ① 指派给我 + 我的角色      ② 指派给我 + 任务无角色（★前端默认走这条）
        #  ③ 未指派 + 我的角色        ④ 未指派 + 任务无角色（公共池）
        attempts = [
            {"agent_id": AGENT_ID, "runner": "native", "model": MODEL,
             **({"worker_role": ROLE} if ROLE in CLAIM_ROLES else {}), "agent_session_id": sid, "claim_null_model": True,
             "claim_unassigned": True},
            {"agent_id": AGENT_ID, "runner": "native", "model": MODEL,
             "agent_session_id": sid, "claim_null_model": True, "claim_unassigned": True},
            {"agent_id": AGENT_ID, "runner": "native", "model": MODEL,
             **({"worker_role": ROLE} if ROLE in CLAIM_ROLES else {}), "agent_session_id": sid, "claim_null_model": True,
             "claim_unassigned": True},
            {"agent_id": AGENT_ID, "runner": "native", "model": MODEL,
             "claim_null_model": True},
        ]
        d = {}
        s = 0
        for body in attempts:
            s, d = api("/tensor/missions/claim", body, token)
            if s == 200 and d.get("claimed"):
                break
        if s not in (200, 409):
            log(f"claim 失败 {s} {d}")
            if args.once:
                return
            time.sleep(20)
            continue
        if not d.get("claimed"):
            log(f"并发帽已满（在跑 {d.get('running')}≥帽 {d.get('cap')}），等待" if d.get("cap") else "队列空，等待")
            if time.time() - _last_beat[0] > 45:
                resident_beat(token, sid, "idle")
                _last_beat[0] = time.time()
            if args.once:
                return
            _base = args.poll or int(CFG.get("TP_POLL_SECONDS", "20"))
            time.sleep(_base + random.uniform(0, max(1, _base // 2)))
            continue

        mission = d["mission"]
        ct = mission["claim_token"]
        log(f"领到 mission#{mission['id']}: {mission['goal'][:80]}")
        resident_beat(token, sid, "running", mid=mission["id"], note=f"领取 mission#{mission['id']}")
        if args.dry_run:
            log("dry-run: 不做动作")
            return

        api(f"/tensor/missions/{mission['id']}/start", {"claim_token": ct}, token)
        _stage = "prepare_worktree"
        try:
            # 2026-11-06 bug4 修（m4831/4832 实锤）：prepare_worktree fetch 重试期
            # 间无心跳，平台 240s agent_lost 在 claim+240s 整点抢毙在制品（worker
            # 干完 47 调用才 complete 409）。准备期先起 60s 心跳线程兜底。
            _prep_hb = threading.Event()

            def _prep_hb_loop():
                while not _prep_hb.wait(60):
                    try:
                        api(f"/tensor/missions/{mission['id']}/heartbeat",
                            {"claim_token": ct, "head": "prepare-worktree",
                             "tool_calls": 0, "elapsed_seconds": 0}, token)
                    except Exception:
                        pass

            threading.Thread(target=_prep_hb_loop, daemon=True).start()
            root = _prepare_with_retry(mission)
            _stage = "worker-crash"
            _prep_hb.set()
            log(f"工作树 {root}")
            result = run_mission(token, mission, sid, ct, root)
        except SystemExit:
            raise
        except Exception as e:
            # 护栏：worker 内部异常不再裸崩（裸崩=mission 孤儿→平台判 agent_lost）
            log(f"⚠ run_mission 异常 {type(e).__name__}: {str(e)[:200]}")
            traceback.print_exc()
            # 2026-12-04（处方 C 同类缺口）：worker 自身异常=infra 类死因，按 agent_crash 终局（refill 门收）；
            # 以前不写 stop_condition → 永久死单（m30014 GitHub 不通实锤）。工作树准备窗尽则自动回队（共用次数上限）。
            api(f"/tensor/missions/{mission['id']}/complete",
                {"claim_token": ct, "status": "failed", "acceptance": False,
                 "summary": {"headline": f"worker 异常: {type(e).__name__}: {str(e)[:150]}",
                             "model": MODEL, "agent_session_id": sid,
                             "stop_condition": "agent_crash",
                             "traceback_tail": traceback.format_exc()[-800:]},
                 "fail_stage": _stage,
                 "checks": {"gate": "worker-crash", "reason": str(e)[:300], "fail_stage": _stage}}, token)
            if _stage == "prepare_worktree" and _prep_transient(e):
                _auto_requeue(token, mission, 0, why="工作树准备窗尽（GitHub 不通/注册残留）")
            resident_beat(token, sid, "idle", error=f"crash: {str(e)[:200]}")
            if args.once:
                return
            time.sleep(10)
            continue
        finally:
            _reap_mission_processes()  # 任务终局收割：成功/失败/worker 异常/SystemExit 全路径
        log(f"完成 {result['tool_calls']} 次调用 / {result['elapsed']}s / "
            f"声明改动 {len(result['changed_files'])} 个 / 实际落盘 {len(result['on_disk_changes'])} 个 / "
            f"finish={'是' if result['finished'] else '否'}")

        # capability_delta 契约校验（先于反吹牛闸门：no-evidence 失败路径也要带 _cd）
        _cd = result.get("capability_delta")
        if not (isinstance(_cd, dict) and _cd.get("category") in ["new_capability","capability_extension","defect_fix","reusable_knowledge","falsified_hypothesis","no_substantive_delta"]
                and isinstance(_cd.get("summary"), str) and _cd["summary"].strip()):
            if _cd is not None:
                log("⚠ capability_delta 声明不合后端契约，降级为未声明（防 422 阻断 complete）")
            _cd = None

        # ★ 反吹牛闸门：必须有 finish 且工作树真有改动，才允许提请"成功验收"
        has_evidence = result["finished"] and len(result["on_disk_changes"]) > 0
        if not has_evidence:
            reason = ("模型未调用 finish" if not result["finished"]
                      else "工作树无任何改动，不能报成功")
            if not result["finished"] and result.get("fail_stage"):
                reason = f"模型未调用 finish（终局: {result['fail_stage']}）"
            log(f"⚠ 证据不足 → 不提请验收：{reason}")
            _sc = {"llm_error": "gateway_unavailable", "wall_exhausted": "budget_exceeded",
                   "budget_exhausted": "budget_exceeded"}.get(result.get("fail_stage") or "")
            s, d = api(f"/tensor/missions/{mission['id']}/complete",
                       {"claim_token": ct, "status": "failed", "acceptance": False,
                        "summary": {"headline": f"未完成：{reason}", "model": MODEL,
                                    "agent_session_id": sid, "tool_calls": result["tool_calls"],
                                    "changed_files": result["changed_files"],
                                    "capability_delta": _cd,
                                    "declared_summary": result["summary"][:300],
                                    **({"stop_condition": _sc} if _sc else {})},
                        "checks": {"gate": "no-evidence", "reason": reason,
                                   "fail_stage": result.get("fail_stage", ""),
                                   "evidence_ignored": (result.get("evidence_ignored") or [])[:20],
                                   "compactions": result.get("compactions", 0),
                                   "runaway_guard": result.get("runaway_guard", "")}}, token)
            log(f"  记为 failed → {s} {str(d)[:100]}")
            if _sc == "gateway_unavailable" and result["tool_calls"] > 0:
                _auto_requeue(token, mission, result["tool_calls"])   # 处方 C：网关终局不判死，回队续跑
            if args.once:
                return
            time.sleep(10)
            continue

        # 尝试正常提请验收
        s, d = api(f"/tensor/missions/{mission['id']}/complete",
                   {"claim_token": ct, "status": "succeeded", "acceptance": True,
                    "summary": {"headline": result["summary"][:180], "model": MODEL,
                                "agent_session_id": sid, "tool_calls": result["tool_calls"],
                                "changed_files": result["changed_files"],
                                "on_disk_changes": result["on_disk_changes"],
                                "checks": result["checks"], "git_status": result["git_status"],
                                "fail_stage": result.get("fail_stage", ""),
                                "compactions": result.get("compactions", 0)}},
                   token)
        if s == 200:
            log(f"✓ 已提请验收 awaiting_acceptance (approval_id={d.get('approval_id')})")
        else:
            log(f"⚠ complete 失败 {s}: {str(d)[:160]}")
            s2, d2 = api(f"/tensor/missions/{mission['id']}/stop",
                         {"claim_token": ct, "reason": f"acceptance path blocked: {str(d)[:120]}"}, token)
            log(f"  退化 stop → {s2} {str(d2)[:120]}")
        resident_beat(token, sid, "idle", note=result["summary"][:200])
        if args.once:
            return
        time.sleep(10)


if __name__ == "__main__":
    main()