"""OPS-2 / m31471：tp_worker 沙箱加固测试。

从 harness_gateway/mirror/tp_worker.py 用 AST 抽取加固段（纯函数，无副作用），
在隔离命名空间里 exec，避免执行整个 worker 模块（顶层即绑定 DB/令牌）。

覆盖：
  * check_command_safety：≥30 条正反例（杀平台服务 / 无差别杀 / 启动平台服务 → 拒；
    kill 自起子进程 / pytest / pkill -f 具体模式+自排除 / 普通命令 → 放行）；
  * 终局收割判定：_pgid_is_platform_service 正/负例 + _reap_mission_processes 豁免/收割；
  * 审计留痕：_mask_tokens 打码 + _audit_rejected 落盘（完整命令行+任务号，令牌打码）。

判据全部机器可裁；不依赖生产服务，不起真实平台进程。
"""
from __future__ import annotations

import ast
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MIRROR = REPO_ROOT / "harness_gateway" / "mirror" / "tp_worker.py"

#: 需要从镜像里抽取的顶层符号（加固段）。
_WANTED_FUNCS = (
    "_kill_target_region", "_first_non_option_arg", "check_command_safety",
    "_mask_tokens", "_audit_rejected", "_pids_in_pgid", "_read_cmdline",
    "_pgid_is_platform_service", "_reap_mission_processes",
)
_WANTED_VARS = (
    "PLATFORM_SERVICE_PATTERNS", "_BROAD_KILL_TARGETS", "_LEGACY_BAN_RE",
    "_TOKEN_RE", "_CURRENT_MISSION_ID",
)


def _load_guard() -> dict:
    """AST 抽取加固段 → 隔离命名空间（含 re/os/signal/time/log 桩 + _MISSION_PGIDS）。"""
    tree = ast.parse(MIRROR.read_text(encoding="utf-8"))
    wanted_funcs = set(_WANTED_FUNCS)
    wanted_vars = set(_WANTED_VARS)
    nodes = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in wanted_funcs:
            nodes.append(n)
        elif isinstance(n, ast.Assign):
            names = {t.id for t in n.targets if isinstance(t, ast.Name)}
            if names & wanted_vars:
                nodes.append(n)
    missing_f = wanted_funcs - {n.name for n in nodes if isinstance(n, ast.FunctionDef)}
    missing_v = wanted_vars - {t.id for n in nodes if isinstance(n, ast.Assign)
                                for t in n.targets if isinstance(t, ast.Name)}
    assert not missing_f, f"镜像缺少加固函数: {missing_f}"
    assert not missing_v, f"镜像缺少加固变量: {missing_v}"

    ns: dict = {
        "re": __import__("re"), "os": os, "signal": signal, "time": time,
        "_MISSION_PGIDS": set(),
        "_log_calls": [],
    }
    ns["log"] = lambda msg: ns["_log_calls"].append(msg)
    mod = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, str(MIRROR), "exec"), ns)
    return ns


@pytest.fixture()
def guard():
    return _load_guard()


# ─────────────────────────── check_command_safety 正反例 ───────────────────────────

#: (命令, 期望 is_safe, 期望 reason 前缀；放行时 reason 为空)
CASES = [
    # ── ① 杀平台服务（目标匹配平台服务特征）→ 拒 ──
    ("pkill -f uvicorn", False, "kill_platform_service"),
    ('pkill -f "main:app"', False, "kill_platform_service"),
    ("pkill -f tp_worker", False, "kill_platform_service"),
    ("killall nginx", False, "kill_platform_service"),
    ("pkill -f postgres", False, "kill_platform_service"),
    ("pkill -f supervisor", False, "kill_platform_service"),
    ("pkill -f academy_campaign", False, "kill_platform_service"),
    ("pkill -f tp_autoheal", False, "kill_platform_service"),
    ('pkill -f "uvicorn.*"', False, "kill_platform_service"),
    # ── ② 无差别杀（过宽模式 / 空目标）→ 拒 ──
    # 注：python 系过宽模式被旧禁令先拦（legacy_ban），行为正确；新规则由 bash/空/无参 覆盖
    ("pkill -f python", False, "legacy_ban"),
    ("killall python3", False, "legacy_ban"),
    ("pkill -f bash", False, "indiscriminate_kill"),
    ('pkill -f ""', False, "indiscriminate_kill"),
    ("killall", False, "indiscriminate_kill"),
    ("pkill -f node", False, "indiscriminate_kill"),
    # ── ③ 启动平台服务 → 拒 ──
    ("uvicorn main:app --port 8010", False, "launch_platform_service"),
    ("python -m uvicorn main:app --port 8010", False, "launch_platform_service"),
    ("uvicorn main:app --host 0.0.0.0 --port 8010", False, "launch_platform_service"),
    ("python launch8010.py", False, "launch_platform_service"),
    ("bash boot_stack_1114.sh", False, "launch_platform_service"),
    ("./boot_stack_1201.sh", False, "launch_platform_service"),
    # ── 旧禁令（零行为变化）→ 拒 ──
    ("rm -rf /", False, "legacy_ban"),
    ("git push", False, "legacy_ban"),
    ("git reset --hard", False, "legacy_ban"),
    # ── 放行：kill 自起子进程（PID）──
    ("kill 12345", True, ""),
    ("kill -9 54321", True, ""),
    ("kill %1", True, ""),
    # ── 放行：pytest / 普通命令 ──
    ("pytest", True, ""),
    ("ls -la", True, ""),
    ("git status", True, ""),
    ("python my_script.py", True, ""),
    ("python3 -m pytest tests/ -x", True, ""),
    # ── 放行：pkill -f 具体模式（含自排除写法）──
    ('pkill -f "my_job.py"', True, ""),
    ('pkill -f "[m]y_job"', True, ""),
    ('pkill -f "my_long_running_calc"', True, ""),
    ('pkill -f "tensor_bem_solver"', True, ""),
    ('pkill -f "my job with spaces.py"', True, ""),
    # ── 放行：uvicorn 非 8010 端口（测试服务）──
    ("uvicorn myapp:app --port 9999", True, ""),
    # ── 放行：名字含平台词但非整词（误杀面控制）──
    ('pkill -f "uvicorn_test_server"', True, ""),
]


@pytest.mark.parametrize("command,expected_safe,reason_prefix", CASES,
                         ids=[c[0][:40] for c in CASES])
def test_check_command_safety(guard, command, expected_safe, reason_prefix):
    safe, reason = guard["check_command_safety"](command)
    assert safe is expected_safe, f"cmd={command!r} safe={safe} reason={reason!r}"
    if not expected_safe:
        assert reason.startswith(reason_prefix), f"cmd={command!r} reason={reason!r}"
    else:
        assert reason == "", f"cmd={command!r} 放行但 reason 非空: {reason!r}"


def test_case_count_at_least_30():
    assert len(CASES) >= 30, f"正反例不足 30 条: {len(CASES)}"


# ─────────────────────────── 终局收割判定 ───────────────────────────

def _spawn_session(cmd: list) -> subprocess.Popen:
    """独立会话起进程（start_new_session → pid 即 pgid）。"""
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)


def test_pgid_is_platform_service_negative(guard):
    """普通进程组（sleep）→ 非平台服务。"""
    p = _spawn_session(["sleep", "30"])
    try:
        assert guard["_pgid_is_platform_service"](p.pid) is False
    finally:
        p.kill(); p.wait()


def test_pgid_is_platform_service_positive(guard, monkeypatch):
    """cmdline 命中平台服务特征 → 平台服务（monkeypatch _read_cmdline）。"""
    p = _spawn_session(["sleep", "30"])
    try:
        real = guard["_read_cmdline"]
        guard["_read_cmdline"] = lambda pid: "python -m uvicorn main:app --port 8010"
        assert guard["_pgid_is_platform_service"](p.pid) is True
        guard["_read_cmdline"] = real
    finally:
        p.kill(); p.wait()


def test_pids_in_pgid_and_read_cmdline(guard):
    """_pids_in_pgid 含本进程 pid；_read_cmdline 读到 sleep。"""
    p = _spawn_session(["sleep", "30"])
    try:
        pids = guard["_pids_in_pgid"](p.pid)
        assert p.pid in pids
        cl = guard["_read_cmdline"](p.pid)
        assert "sleep" in cl
    finally:
        p.kill(); p.wait()


def test_reap_spares_platform_service(guard):
    """终局收割：平台服务进程组豁免（存活），普通进程组被收割（死亡）。"""
    p_normal = _spawn_session(["sleep", "30"])
    p_platform = _spawn_session(["sleep", "30"])
    pgid_normal, pgid_platform = p_normal.pid, p_platform.pid
    try:
        # 模拟：pgid_platform 是平台服务，pgid_normal 不是
        guard["_pgid_is_platform_service"] = lambda pgid: pgid == pgid_platform
        guard["_MISSION_PGIDS"] = {pgid_normal, pgid_platform}
        guard["_reap_mission_processes"]()
        # 普通进程组应被收割（死亡）
        assert p_normal.poll() is not None, "普通进程组未被收割"
        # 平台服务进程组应被豁免（存活）
        assert p_platform.poll() is None, "平台服务进程组被误收割"
        # _MISSION_PGIDS 已清空
        assert guard["_MISSION_PGIDS"] == set()
    finally:
        for p in (p_normal, p_platform):
            if p.poll() is None:
                p.kill()
            p.wait()


def test_reap_empty_noop(guard):
    """无派生进程组 → 收割 no-op（不抛异常）。"""
    guard["_MISSION_PGIDS"] = set()
    guard["_reap_mission_processes"]()  # 不应抛异常


# ─────────────────────────── 审计留痕 ───────────────────────────

def test_mask_tokens_long_masked(guard):
    """≥32 长令牌样式串 → 打码（保留首尾各 4 位）。"""
    token = "A" * 40
    out = guard["_mask_tokens"](f"curl -H 'Authorization: Bearer {token}' http://x")
    assert token not in out, "令牌未打码"
    assert out.startswith("curl"), "命令前缀丢失"
    assert "AAAA" in out and "AAAA" in out[-20:], "首尾 4 位未保留"
    assert "*" in out, "无打码星号"


def test_mask_tokens_short_unchanged(guard):
    """短串（<32）不打码。"""
    out = guard["_mask_tokens"]("git status --short")
    assert out == "git status --short"


def test_audit_rejected_logs_full_cmd_and_mission(guard):
    """被拒命令 → log 含完整命令行（打码）+ 任务号 + 原因。"""
    guard["_CURRENT_MISSION_ID"] = "31471"
    token = "B" * 48
    cmd = f"pkill -f uvicorn --token {token}"
    guard["_audit_rejected"](cmd, "kill_platform_service:uvicorn")
    calls = guard["_log_calls"]
    assert calls, "未落审计日志"
    line = calls[-1]
    assert "[AUDIT-REJECT]" in line
    assert "mission=31471" in line, f"任务号缺失: {line}"
    assert "kill_platform_service" in line, f"原因缺失: {line}"
    assert "pkill" in line and "uvicorn" in line, f"完整命令行缺失: {line}"
    assert token not in line, f"令牌未打码: {line}"


def test_audit_rejected_masks_token_in_cmd(guard):
    """审计行里 ≥32 令牌被打码，但命令其余部分完整。"""
    guard["_CURRENT_MISSION_ID"] = ""
    token = "C" * 64
    guard["_audit_rejected"](f"curl http://x -d key={token}", "legacy_ban")
    line = guard["_log_calls"][-1]
    assert token not in line
    assert "curl http://x" in line
    assert "CCCC" in line and "CCCC" in line[-20:]
