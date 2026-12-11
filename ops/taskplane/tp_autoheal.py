#!/usr/bin/env python3
"""tp_autoheal —— 元守护（owner 2026-10-31「完全依赖 AI 的运行机制」令）
冷启动 + 死亡免疫：一条进程看住全部常设守护，死了自动拉活，冷机一键全栈自起。
人不再当「继续」按钮：沉默=对可逆内部动作放行（审计+回滚兜底），人只处理残差
（对外/真金白银/赦免/署名——见 AUTONOMY_CHARTER.md）。
60s 循环：API 保活前置 → PG/API 前置健康 → 逐守护 pgrep → 缺则 setsid 拉起（冷却+翻动熔断）。
owner 否决面 = /srv/tensor/agent/autoheal_config.json 的 enabled 开关（指令面配置化已批）。
"""
import json, os, subprocess, time, datetime, re, socket

LOG = "/var/log/tp-fleet/autoheal.log"
STATE = "/srv/tensor/agent/autoheal_state.json"
CONFIG = "/srv/tensor/agent/autoheal_config.json"
API_LAUNCHER = "/root/tp-agent/launch8010.py"
API_HEALTH = "http://127.0.0.1:8010/health"
CYCLE = 60
COOLDOWN = 120        # 同一守护两次拉起最小间隔
FLAP_WINDOW = 1800    # 翻动熔断窗口
FLAP_MAX = 5          # 窗口内重启超过此数 → 自动停用待 owner

# API 保活参数
API_COOLDOWN = 120
API_FLAP_WINDOW = 1800
API_FLAP_MAX = 5
API_RESTART_MAX = 3  # 连续拉起失败次数上限
API_HEALTH_TIMEOUT = 5
API_STARTUP_TIMEOUT = 30  # 启动后等待健康检查的最大时间

# name: (pgrep 模式, 拉起命令, 默认启用, 说明)
REGISTRY = {
    "fleet":     ("fleet_supervisor.sh",          "/usr/bin/bash /srv/tensor/agent/fleet_supervisor.sh", True,  "32 工人舰队+模型门+配额兜底"),
    "dispatcher":("campaign_dispatcher.py",       "/usr/bin/python3 /srv/tensor/agent/campaign_dispatcher.py", True, "战役 DAG 派发+v5 自主提案波"),
    "pusher":    ("tp_pusher.py",                 "/usr/bin/python3 /srv/tensor/agent/tp_pusher.py", True,  "成熟成果→GitHub CI→PR"),
    "report_watch": ("report_watch.py",           "/usr/bin/python3 /srv/tensor/agent/report_watch.py", True, "报告断更补账（owner 常设）"),
    "qa_factory": ("qa_factory/daemon.py", "/usr/bin/python3 /srv/tensor/agent/work/m15877/tools/qa_factory/daemon.py", True,
                   "QA 产线：机器三查分档 + 一致性门授权清账（flock/心跳可观测）"),
    "report_qa": ("report_qa.py",                 "/usr/bin/python3 /srv/tensor/agent/report_qa.py", True, "报告论文级质检"),
    "guide":     ("guide_tracker.py",             "/usr/bin/python3 /srv/tensor/agent/guide_tracker.py", True, "指南对标 KPI 看板（owner 常设）"),
    "wave":      ("wave_cycle.py",                "/usr/bin/python3 /srv/tensor/agent/wave_cycle.py", True, "波次循环+议事会（owner 10-30 放行，护栏内置）"),
    "credit":    ("credit_ledger.py",             "/usr/bin/python3 /srv/tensor/agent/credit_ledger.py", True, "信用账本（owner 10-31 批）"),
    "shadow":    ("shadow_merge.py",              "/usr/bin/python3 /srv/tensor/agent/shadow_merge.py", True, "影子合并试运行（owner 10-31 批，L3 无人代合并）"),
    "shift":     ("operator_shift.py",            "/usr/bin/python3 /srv/tensor/agent/operator_shift.py", False, "值班长班次（已被提案波承接+曾是重复派单源，默认停）"),
    "approver":  ("auto_approver.py",             "/usr/bin/bash /srv/tensor/agent/auto_approver_loop.sh", False, "全自动审批器（待 owner 明示启用）"),
    "idle_guard":  ("idle_guard.py",  "/usr/bin/python3 /srv/tensor/agent/idle_guard.py", True, "空闲冷启动（owner 2026-11-01：无running≥10min→kill哑dispatcher+冷启动引导单）"),
    "runtime_sync": ("runtime_sync.py", "/usr/bin/python3 /srv/tensor/agent/runtime_sync.py", True, "生产树追平 GitHub main（owner 2026-11-01 点名放行）"),
    "eco_patrol":   ("eco_patrol.py",   "/usr/bin/python3 /srv/tensor/agent/eco_patrol.py", True, "生态巡更派发器 11 库（owner 2026-11-01 点名放行）"),
    "selfstarter": ("selfstarter.py", "/usr/bin/python3 /srv/tensor/agent/selfstarter.py", True, "全面agent自找活（owner 2026-11-01：generalist席空闲≥20min→钉扎自驱单）"),
    "agent_directory": ("agent_directory.py", "/usr/bin/python3 /srv/tensor/agent/agent_directory.py", True, "生态发现面+个体记忆边车 :8011（owner 2026-11-01 批）"),
    "paper_line": ("paper_line.py", "/usr/bin/python3 /srv/tensor/agent/paper_line.py", True, "顶刊论文生产线守护（owner 2026-11-01 批：挖矿调度+停链看门狗+帽）"),
    "planner": ("planner_line.py", "/usr/bin/python3 /srv/tensor/agent/planner_line.py", True, "常驻任务规划师线（owner 2026-11-01 可以冗余：与提案波/议事会三重冗余，6h 班）"),
    "fleet_governor": ("fleet_governor.py", "/usr/bin/python3 /srv/tensor/agent/fleet_governor.py", True, "席位治理：淘汰不干活+补员+冗余（owner 2026-11-01 批）"),
    # 主线锚长设供给（FEAT-ANCHOR-FEEDER）：case_feeder 泛化版，锚源 repro_pool/oss→XVAL/算例池/开放锚兜底
    "anchor_feeder": ("anchor_feeder.py", "/usr/bin/python3 /srv/tensor/agent/anchor_feeder.py", True,
                      "主线锚长设供给：REPRO-(repro_pool)+XVAL-(oss)+CASE-+开放锚兜底，闲位门 idle≥8，六仓轮转，覆盖账回流"),
}


def log(msg):
    with open(LOG, "a") as f:
        f.write(f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}\n")


def load_json(path, default):
    try:
        return json.load(open(path))
    except Exception:
        return default


def save_json(path, obj):
    json.dump(obj, open(path, "w"), ensure_ascii=False, indent=1)


def alive(pattern):
    r = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True)
    # 排除自身与 pgrep/ssh 噪声：模式都指向具体脚本名，匹配即真
    return bool(r.stdout.strip())


def check_port_listening():
    """Check if port 8010 is listening and return the PID if so."""
    try:
        # Use ss to find the PID listening on port 8010
        r = subprocess.run(["ss", "-tlnp", "|", "grep", ":8010"], capture_output=True, text=True, shell=True)
        if r.returncode != 0:
            return None
        # Parse the output to get the PID
        # Example output: LISTEN 0  128  0.0.0.0:8010  0.0.0.0:*  users:(("python3",pid=12345,fd=3))
        match = re.search(r'pid=(\d+)', r.stdout)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return None


def check_api_health():
    """Check if API is healthy. Returns (is_healthy, is_listening)."""
    # Check if port is listening
    pid = check_port_listening()
    is_listening = pid is not None
    
    if not is_listening:
        return False, False
    
    # Check health endpoint
    try:
        r = subprocess.run(["curl", "-s", "-m", str(API_HEALTH_TIMEOUT), "-o", "/dev/null", "-w", "%{http_code}",
                            API_HEALTH], capture_output=True, text=True)
        is_healthy = r.stdout.strip() in ("200", "401", "403", "404")
        return is_healthy, True
    except Exception:
        return False, True


def restart_api():
    """Restart the API using the canonical launcher."""
    log(f"INFO Attempting to restart API :8010...")
    start_time = time.time()
    try:
        # Use setsid and nohup to background the process
        subprocess.Popen(["setsid", "nohup", "python3", API_LAUNCHER],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
        
        # Wait for the API to become healthy
        for i in range(API_STARTUP_TIMEOUT):
            time.sleep(1)
            is_healthy, is_listening = check_api_health()
            if is_healthy:
                elapsed = time.time() - start_time
                log(f"INFO API :8010 restarted successfully in {elapsed:.1f}s")
                return True
            # Check if the process is still running
            pid = check_port_listening()
            if pid is None:
                # Process died immediately
                elapsed = time.time() - start_time
                log(f"ERROR API :8010 process died immediately after restart ({elapsed:.1f}s)")
                return False
        
        # Timeout reached
        elapsed = time.time() - start_time
        log(f"ERROR API :8010 did not become healthy within {API_STARTUP_TIMEOUT}s")
        return False
    except Exception as e:
        log(f"ERROR Failed to restart API :8010: {e}")
        return False


def handle_api_keepalive(state):
    """Handle API keepalive logic."""
    now = time.time()
    
    # Check API status
    is_healthy, is_listening = check_api_health()
    
    if is_healthy:
        # Reset failure counters
        state["api_failures"] = 0
        state["api_restart_failures"] = 0
        state["api_last_restart_time"] = 0
        state["api_disabled"] = False
        return state
    
    # API is not healthy
    state["api_failures"] = state.get("api_failures", 0) + 1
    
    # Check for zombie (port listening but not healthy)
    if is_listening:
        pid = check_port_listening()
        log(f"WARN API :8010 is listening (PID {pid}) but not healthy. Not restarting.")
        # Don't restart zombie
        return state
    
    # Port is not listening, try to restart
    # Check cooldown
    last_restart = state.get("api_last_restart_time", 0)
    if now - last_restart < API_COOLDOWN:
        log(f"INFO API :8010 cooldown active. Next restart in {API_COOLDOWN - (now - last_restart):.0f}s")
        return state
    
    # Check circuit breaker
    if state.get("api_disabled"):
        log(f"WARN API :8010 is disabled due to circuit breaker. Not restarting.")
        return state
    
    # Check restart failure limit
    restart_failures = state.get("api_restart_failures", 0)
    if restart_failures >= API_RESTART_MAX:
        state["api_disabled"] = True
        log(f"ERROR API :8010 restart limit reached ({restart_failures}/{API_RESTART_MAX}). Disabling.")
        return state
    
    # Attempt restart
    log(f"INFO API :8010 is down. Attempting restart ({restart_failures + 1}/{API_RESTART_MAX})...")
    success = restart_api()
    
    if success:
        state["api_restart_failures"] = 0
    else:
        state["api_restart_failures"] = restart_failures + 1
    
    state["api_last_restart_time"] = now
    return state


def api_up():
    r = subprocess.run(["curl", "-s", "-m", "5", "-o", "/dev/null", "-w", "%{http_code}",
                        API_HEALTH], capture_output=True, text=True)
    return r.stdout.strip() in ("200", "401", "403", "404")  # 端口活着即可（鉴权/路由差异不算死）


def spawn(cmd):
    subprocess.Popen(["setsid", "nohup"] + cmd.split(),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL, start_new_session=True)


def main():
    log("=== tp_autoheal 启动（元守护：冷启动+死亡免疫；owner 残差治理面=autoheal_config.json）===")
    while True:
        try:
            state = load_json(STATE, {"restarts": {}, "disabled": {}, "api_failures": 0, "api_restart_failures": 0, "api_last_restart_time": 0, "api_disabled": False})
            
            # Handle API keepalive first
            state = handle_api_keepalive(state)
            save_json(STATE, state)
            
            if not api_up():
                log("WARN API :8010 无响应——守护依赖它，本轮跳过（API 由容器编排保活）")
                time.sleep(CYCLE)
                continue
            now = time.time()
            for name, (pattern, cmd, default_on, desc) in REGISTRY.items():
                enabled = cfg.get(name, {}).get("enabled", default_on)
                if not enabled:
                    continue
                if state["disabled"].get(name):
                    continue  # 翻动熔断后停用，等 owner 开关复位
                if alive(pattern):
                    continue
                last = state["restarts"].get(name, {}).get("t", 0)
                if now - last < COOLDOWN:
                    continue
                hist = [t for t in state["restarts"].get(name, {}).get("hist", [])
                        if now - t < FLAP_WINDOW]
                hist.append(now)
                if len(hist) > FLAP_MAX:
                    state["disabled"][name] = f"flap x{len(hist)}/{FLAP_WINDOW}s"
                    save_json(STATE, state)
                    log(f"FLAP-BREAK {name}（{desc}）{FLAP_WINDOW}s 内 {len(hist)} 次死亡——停用待 owner（config 复位）")
                    continue
                state["restarts"][name] = {"t": now, "hist": hist}
                save_json(STATE, state)
                spawn(cmd)
                log(f"REVIVE {name}（{desc}）← {cmd} [窗口内第 {len(hist)} 次]")
        except Exception as e:
            log(f"ERROR {type(e).__name__}: {str(e)[:200]}")
        time.sleep(CYCLE)


if __name__ == "__main__":
    main()
