"""执行器：调度清偿验证任务并收集证据。

安全：命令白名单（python3/python/pytest），不经 shell，超时熔断。
探针契约：stdout 输出 JSON ``{"checks": [{"name","kind","passed","detail"}, ...]}``，
kind ∈ main|negative|convergence；exit 0 = 全部通过。
无可用验证命令的任务记 ``deferred``（如实欠账，不粉饰）。
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

ALLOWED_COMMANDS = {"python3", "python", "pytest"}
_STDOUT_JSON_RE = re.compile(r"\{.*\}", re.S)


def _parse_stdout_json(stdout: str) -> Optional[Dict[str, Any]]:
    """取 stdout 中最后一个完整 JSON 对象（探针契约）。"""
    tail = stdout[-200_000:]
    m = None
    for m in _STDOUT_JSON_RE.finditer(tail):
        pass
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def execute_task(task, repo_root: str, run_dir: str,
                 timeout: int = 600) -> Dict[str, Any]:
    """执行单个清偿任务 → 证据 dict（落盘 <run_dir>/<task_id>.json）。"""
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    evidence: Dict[str, Any] = {
        "task_id": task.task_id,
        "kind": task.kind,
        "subject": task.subject,
        "threshold_verbatim": task.threshold_verbatim,
        "command": task.command,
        "started_at": started,
        "status": "deferred",
        "reason": None,
        "exit_code": None,
        "checks": [],
        "passed": None,
        "evidence_sha256": None,
    }
    if not task.command:
        evidence["reason"] = "no_runnable_command"
        _finish(evidence, run_dir)
        return evidence
    if task.command[0] not in ALLOWED_COMMANDS:
        evidence["reason"] = f"command_not_allowed:{task.command[0]}"
        _finish(evidence, run_dir)
        return evidence
    try:
        p = subprocess.run(task.command, cwd=repo_root, capture_output=True,
                           text=True, timeout=timeout, shell=False)
        evidence["exit_code"] = p.returncode
        evidence["stdout_tail"] = p.stdout[-4000:]
        evidence["stderr_tail"] = p.stderr[-2000:]
        structured = _parse_stdout_json(p.stdout)
        checks = structured.get("checks") if isinstance(structured, dict) else None
        if checks is None:
            checks = [{"name": "exit_code", "kind": "main",
                       "passed": p.returncode == 0,
                       "detail": f"exit={p.returncode}（探针未输出结构化 checks，回退 exit code）"}]
        evidence["checks"] = checks
        evidence["status"] = "executed"
        mains = [c for c in checks if c.get("kind") == "main"]
        negs = [c for c in checks if c.get("kind") == "negative"]
        convs = [c for c in checks if c.get("kind") == "convergence"]
        evidence["passed"] = bool(
            p.returncode == 0
            and mains and all(c.get("passed") for c in mains)
            and negs and all(c.get("passed") for c in negs)
            and convs and all(c.get("passed") for c in convs)
        )
    except subprocess.TimeoutExpired:
        evidence["status"] = "timeout"
        evidence["reason"] = f"timeout>{timeout}s"
        evidence["passed"] = False
    except Exception as exc:  # noqa: BLE001 — 证据如实记录异常
        evidence["status"] = "error"
        evidence["reason"] = f"{type(exc).__name__}: {exc}"
        evidence["passed"] = False
    _finish(evidence, run_dir)
    return evidence


def _finish(evidence: Dict[str, Any], run_dir: str) -> None:
    evidence["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    payload = json.dumps(evidence, ensure_ascii=False, sort_keys=True)
    import hashlib
    evidence["evidence_sha256"] = hashlib.sha256(payload.encode()).hexdigest()
    out = Path(run_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{evidence['task_id']}.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")


def execute_all(tasks: List, repo_root: str, run_dir: str,
                timeout: int = 600) -> List[Dict[str, Any]]:
    return [execute_task(t, repo_root, run_dir, timeout) for t in tasks]
