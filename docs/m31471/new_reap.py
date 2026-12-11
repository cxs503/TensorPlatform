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
