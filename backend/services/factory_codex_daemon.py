"""Use an already authenticated local app server without exporting its credentials.

Each inference gets a new ephemeral thread. Resident memory and tool execution
remain in the platform harness; existing interactive threads are never resumed.
"""
from collections import deque
import json
import os
import tempfile
import time

from fastapi import HTTPException
from jsonschema import ValidationError, validate
from websockets.exceptions import WebSocketException
from websockets.sync.client import unix_connect

from services.factory_codex import INFERENCE_CONTRACT


class Connection:
    def __init__(self, socket_path, deadline):
        self.deadline = deadline
        self.seq = 0
        self.pending = deque()
        self.ws = unix_connect(socket_path, open_timeout=self.remaining(),
                               close_timeout=1, max_size=2 * 1024 * 1024)

    def remaining(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        return remaining

    def receive(self):
        message = json.loads(self.ws.recv(timeout=self.remaining()))
        if not isinstance(message, dict):
            raise HTTPException(502, "Codex 后台返回无效协议消息")
        # Native approval or tool requests must not block this text-only adapter.
        if "method" in message and "id" in message:
            raise HTTPException(502, "文本模型调用出现工具请求，结果已拒绝")
        return message

    def call(self, method, params):
        self.seq += 1
        request_id = self.seq
        self.ws.send(json.dumps({"id": request_id, "method": method, "params": params}))
        while True:
            message = self.receive()
            if message.get("id") == request_id:
                if "error" in message:
                    # Protocol errors may contain provider information; don't echo them.
                    raise HTTPException(502, "Codex 后台拒绝模型请求，请检查后台状态")
                return message["result"]
            if "method" in message:
                if len(self.pending) >= 4096:
                    raise HTTPException(502, "Codex 后台通知超过允许数量")
                self.pending.append(message)

    def next_event(self):
        self.remaining()
        return self.pending.popleft() if self.pending else self.receive()


def generate(config, prompt, schema, *, timeout_seconds):
    deadline = time.monotonic() + max(1, min(600, timeout_seconds))
    connection = None
    thread_id = turn_id = None
    completed = False
    try:
        connection = Connection(config["_daemon_socket"], deadline)
        connection.call("initialize", {
            "clientInfo": {"name": "kunlun-resident-inference", "version": "1.0"},
            "capabilities": {"experimentalApi": True}})
        connection.ws.send(json.dumps({"method": "initialized"}))
        # Read the daemon's existing account. Never initiate login or copy tokens.
        account = connection.call("account/read", {"refreshToken": False})
        if not account.get("account"):
            raise HTTPException(503, "Codex 后台当前没有可复用的登录状态")
        with tempfile.TemporaryDirectory(prefix="kunlun-daemon-model-") as directory:
            overrides = {
                "features.shell_tool": False, "features.unified_exec": False,
                "features.multi_agent": False, "features.enable_mcp_apps": False,
                "web_search": "disabled"}
            for key, value in config["_provider"].items():
                overrides[f'model_providers.{config["_provider_id"]}.{key}'] = value
            started = connection.call("thread/start", {
                "model": config["model"], "modelProvider": config["_provider_id"],
                "cwd": directory, "approvalPolicy": "never", "sandbox": "read-only",
                "ephemeral": True, "baseInstructions": INFERENCE_CONTRACT,
                "developerInstructions": INFERENCE_CONTRACT,
                "dynamicTools": [], "config": overrides})
            thread_id = started["thread"]["id"]
            effort = os.getenv("FACTORY_REASONING_EFFORT", "high")
            started_turn = connection.call("turn/start", {
                "threadId": thread_id,
                "input": [{"type": "text", "text": prompt, "text_elements": []}],
                "outputSchema": schema, "effort": effort})
            turn_id = started_turn["turn"]["id"]
            final_text = None
            usage = {}
            while True:
                event = connection.next_event()
                params = event.get("params") or {}
                if params.get("threadId") != thread_id:
                    continue
                if params.get("turnId") not in {None, turn_id}:
                    continue
                method = event.get("method")
                if method in {"item/started", "item/completed"}:
                    item = params.get("item") or {}
                    if item.get("type") not in {"userMessage", "agentMessage", "reasoning"}:
                        raise HTTPException(502, "文本模型调用出现工具活动，结果已拒绝")
                    if method == "item/completed" and item.get("type") == "agentMessage":
                        final_text = item.get("text")
                elif method == "thread/tokenUsage/updated":
                    tokens = (params.get("tokenUsage") or {}).get("last") or {}
                    usage = {dest: tokens[source] for source, dest in {
                        "inputTokens": "input_tokens", "cachedInputTokens": "cached_input_tokens",
                        "outputTokens": "output_tokens"}.items()
                        if type(tokens.get(source)) is int}
                elif method == "turn/completed":
                    turn = params.get("turn") or {}
                    if turn.get("id") != turn_id:
                        continue
                    if turn.get("status") != "completed":
                        raise HTTPException(502, "Codex 后台模型推理未正常完成")
                    completed = True
                    break
            if not isinstance(final_text, str) or len(final_text.encode()) > 64 * 1024:
                raise HTTPException(502, "模型未返回允许大小的结构化结果")
            result = json.loads(final_text)
            validate(result, schema)
            return {"model": config["model"], "reasoning_effort": effort,
                    "data": result, "usage": usage}
    except TimeoutError:
        raise HTTPException(504, "模型调用超时，请检查 Codex 后台与网关状态") from None
    except (OSError, WebSocketException):
        raise HTTPException(502, "无法调用现有 Codex 后台，请检查服务连接") from None
    except (ValueError, KeyError, TypeError, ValidationError):
        raise HTTPException(502, "Codex 后台未返回有效的结构化结果") from None
    finally:
        if connection is not None:
            if thread_id and turn_id and not completed:
                # Cancel only this adapter's own turn, even after its deadline.
                try:
                    connection.ws.send(json.dumps({"id": "cancel", "method": "turn/interrupt",
                        "params": {"threadId": thread_id, "turnId": turn_id}}))
                except (OSError, WebSocketException):
                    pass
            try:
                connection.ws.close()
            except (OSError, WebSocketException):
                pass
