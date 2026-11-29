"""Stateless inference backend; resident tool and memory loops live in the harness."""
from __future__ import annotations

import json
import asyncio
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import tomllib
import httpx
from jsonschema import validate as validate_json_schema
from jsonschema.exceptions import ValidationError

from fastapi import HTTPException

# Platform tools are JSON actions interpreted by the resident harness, not native CLI tools.
INFERENCE_CONTRACT = (
    "You are the stateless inference component of a separate resident agent harness. "
    "Return only the JSON value matching the supplied output schema. "
    "Never invoke native Codex tools, MCP tools, resource discovery, shell, web, plans, or agents. "
    "The tools described in the prompt are external harness actions, not tools available in this CLI. "
    "To request one, emit its name and arguments through the supplied JSON action schema. "
    "The host executes that action and supplies observations on the next inference. "
    "Do not search for or try to connect these tools through MCP."
)
_CALL_LOCK = threading.Lock()
PROBE_SCHEMA = {"type": "object", "properties": {"marker": {"type": "string"}},
                "required": ["marker"], "additionalProperties": False}
PLAN_SCHEMA = {"type": "object", "properties": {
    "goal": {"type": "string"},
    "steps": {"type": "array", "items": {"type": "string"}},
    "acceptance_criteria": {"type": "array", "items": {"type": "string"}}},
    "required": ["goal", "steps", "acceptance_criteria"], "additionalProperties": False}


def configuration() -> dict:
    backend = os.getenv("FACTORY_MODEL_BACKEND", "codex").strip().lower()
    if backend == "hybrid":
        gpt_model = os.getenv("FACTORY_GPT_MODEL", "gpt-6.1-sol")
        codex = _codex_configuration(model_override=gpt_model)
        qwen = _openai_configuration(os.getenv("FACTORY_QWEN_MODEL", "qwen3.8-27b"))
        qwen_model = qwen["model"]
        allowed = allowed_models()
        if gpt_model not in allowed:
            codex["configured"] = False
            codex["missing"] = [*codex["missing"], "GPT model in FACTORY_ALLOWED_MODELS"]
        if qwen_model not in allowed:
            qwen["configured"] = False
            qwen["missing"] = [*qwen["missing"], "Qwen model in FACTORY_ALLOWED_MODELS"]
        codex["model"] = gpt_model
        available = ([gpt_model] if codex["configured"] else []) + ([qwen_model] if qwen["configured"] else [])
        from services.factory_model_catalog import catalog
        capabilities = catalog()
        for name, capability in capabilities.items():
            if capability['kind'] == 'chat' and name not in available and _openai_configuration(name)['configured']:
                available.append(name)
        return {"backend": "hybrid", "configured": bool(available),
                "model": gpt_model, "models": allowed, "available_models": available,
                "provider": "Codex + model gateway", "model_capabilities": list(capabilities.values()),
                "wire_api": "model-routed", "authentication": "provider-specific-environment",
                "transport": "hybrid", "missing": {"gpt": codex["missing"], "qwen": qwen["missing"]},
                "capabilities": ["connection-test", "task-draft", "resident-inference"],
                "autonomous_worker_verified": False, "gpt_model": gpt_model, "qwen_model": qwen_model,
                "_codex": codex, "_qwen": qwen}
    if backend in {"openai-compatible", "openai_compatible"}:
        return _openai_configuration(os.getenv("FACTORY_API_MODEL") or os.getenv("LLM_MODEL", "qwen3.8-27b"))
    return _codex_configuration()


def _openai_configuration(model: str) -> dict:
    base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
    missing = []
    if not base_url:
        missing.append("LLM_BASE_URL")
    if not os.getenv("LLM_API_KEY", "").strip():
        missing.append("LLM_API_KEY")
    if not model:
        missing.append("FACTORY_API_MODEL or LLM_MODEL")
    if model and model not in allowed_models():
        missing.append("model in FACTORY_ALLOWED_MODELS")
    return {"backend": "openai-compatible", "configured": not missing, "model": model,
            "provider": "OpenAI-compatible Chat Completions", "wire_api": "chat/completions",
            "authentication": "bearer-environment-variable", "transport": "https",
            "missing": missing, "capabilities": ["connection-test", "task-draft", "resident-inference"],
            "autonomous_worker_verified": False, "_base_url": base_url}


def _codex_configuration(*, model_override: str | None = None) -> dict:
    enabled = os.getenv("FACTORY_MODEL_BACKEND", "codex").strip().lower() in {"codex", "hybrid"}
    home = Path(os.getenv("CODEX_HOME", str(Path.home() / ".codex")))
    try:
        config = tomllib.loads((home / "config.toml").read_text())
    except (OSError, ValueError):
        config = {}
    provider_id = config.get("model_provider", "openai")
    provider = config.get("model_providers", {}).get(provider_id, {})
    model = os.getenv("FACTORY_CODEX_MODEL") or model_override or config.get("model", "")
    binary = shutil.which("codex")
    transport = os.getenv("FACTORY_CODEX_TRANSPORT", "cli")
    daemon_socket = os.getenv("FACTORY_CODEX_DAEMON_SOCKET", "")
    # Presence only: the CLI owns credential parsing, refresh and use.
    auth_present = (home / "auth.json").is_file() or bool(os.getenv("CODEX_API_KEY"))
    unsupported = set(provider) - {"name", "base_url", "wire_api", "env_key",
                                  "requires_openai_auth", "supports_websockets"}
    missing = []
    if not enabled:
        missing.append("FACTORY_MODEL_BACKEND=codex")
    if transport not in {"cli", "daemon"}:
        missing.append("supported Codex transport")
    if transport == "cli" and not binary:
        missing.append("codex CLI")
    if not model:
        missing.append("Codex model")
    if transport == "daemon" and (not daemon_socket or not Path(daemon_socket).is_socket()):
        missing.append("running Codex daemon socket")
    if transport == "cli" and not auth_present and not os.getenv(provider.get("env_key", "")):
        missing.append("Codex login or provider credential")
    if unsupported:
        missing.append("provider settings require explicit adapter support")
    if provider.get("wire_api", "responses") != "responses":
        missing.append("Responses API provider")
    return {"backend": "codex", "configured": not missing, "model": model,
            "provider": provider.get("name", provider_id), "wire_api": "responses",
            "authentication": "codex-daemon-session" if transport == "daemon" else "service-user-codex",
            "transport": transport, "missing": missing,
            "capabilities": ["connection-test", "task-draft"],
            "autonomous_worker_verified": False,
            "_binary": binary, "_provider_id": provider_id, "_provider": provider,
            "_daemon_socket": daemon_socket}


def status() -> dict:
    config = configuration()
    public = {key: value for key, value in config.items() if not key.startswith("_")}
    if config.get("backend") == "hybrid":
        public["provider_status"] = {
            "gpt": {key: value for key, value in config["_codex"].items() if not key.startswith("_")},
            "qwen": {key: value for key, value in config["_qwen"].items() if not key.startswith("_")},
        }
    return public


def generate(prompt: str, schema: dict, *, model: str | None = None, timeout_seconds: float = 85) -> dict:
    config = configuration()
    if config.get("backend") == "hybrid":
        selected_model = model or config["model"]
        if selected_model not in allowed_models():
            raise HTTPException(422, "模型未列入平台允许列表")
        if selected_model == config["qwen_model"]:
            config = config["_qwen"]
        elif selected_model == config["gpt_model"]:
            config = config["_codex"]
        else:
            config = _openai_configuration(selected_model)
        config["model"] = selected_model
    elif model is not None:
        if model not in allowed_models():
            raise HTTPException(422, "模型未列入平台允许列表")
        config["model"] = model
    if not config["configured"]:
        raise HTTPException(503, "GPT 调用配置未就绪，请检查模型接入状态")
    from services.factory_model_catalog import model_capability
    if model_capability(config['model'])['kind'] != 'chat':
        raise HTTPException(422, '专用模型须通过该智能体的专用能力任务调用，不能作为聊天推理模型')
    if not _CALL_LOCK.acquire(blocking=False):
        raise HTTPException(429, "模型正在处理另一个请求，请稍后重试")
    try:
        if config.get("backend") == "openai-compatible":
            return _generate_openai_compatible(config, prompt, schema, timeout_seconds)
        if config.get("transport") == "daemon":
            from services.factory_codex_daemon import generate as daemon_generate
            return daemon_generate(config, prompt, schema, timeout_seconds=timeout_seconds)
        with tempfile.TemporaryDirectory(prefix="kunlun-model-") as directory:
            work = Path(directory)
            schema_file, output = work / "schema.json", work / "result.json"
            schema_file.write_text(json.dumps(schema))
            command = [config["_binary"], "exec", "--ignore-user-config", "--ignore-rules",
                       "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
                       "--json", "--color", "never", "--model", config["model"],
                       "--output-schema", str(schema_file), "--output-last-message", str(output),
                       "-c", 'approval_policy="never"', "-c", 'web_search="disabled"',
                       "-c", "developer_instructions=" + json.dumps(INFERENCE_CONTRACT),
                       "-c", 'features.shell_tool=false', "-c", 'features.unified_exec=false',
                       "-c", 'features.multi_agent=false', "-c", 'features.enable_mcp_apps=false',
                       "-c", 'model_reasoning_effort='+json.dumps(os.getenv('FACTORY_REASONING_EFFORT','high')),
                       "-c", "model_provider=" + json.dumps(config["_provider_id"])]
            for key, value in config["_provider"].items():
                command += ["-c", f'model_providers.{config["_provider_id"]}.{key}=' + json.dumps(value)]
            command.append("-")
            with (work / "events.jsonl").open("w+") as events:
                # Never inherit the current interactive turn's prompts or task context.
                process = subprocess.Popen(command, cwd=directory, stdin=subprocess.PIPE,
                                           stdout=events, stderr=subprocess.DEVNULL,
                                           text=True, start_new_session=True)
                try:
                    process.communicate(input=INFERENCE_CONTRACT + "\n\n" + prompt, timeout=max(1, min(600, timeout_seconds)))
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    raise HTTPException(504, "模型调用超时，请检查 Codex 登录和网关状态") from None
                if process.returncode or not output.is_file():
                    raise HTTPException(502, "Codex 调用失败，请在服务器检查登录、网关与模型权限")
                if output.stat().st_size > 64 * 1024 or events.tell() > 2 * 1024 * 1024:
                    raise HTTPException(502, "模型返回内容超过允许大小")
                events.seek(0)
                usage = {}
                completed = False
                for line in events:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    item_type = (event.get("item") or {}).get("type")
                    if item_type and item_type not in {"agent_message", "reasoning"}:
                        raise HTTPException(502, "文本模型调用出现工具活动，结果已拒绝")
                    if event.get("type") in {"error", "turn.failed"}:
                        raise HTTPException(502, "Codex 模型推理未正常完成")
                    if event.get("type") == "turn.completed":
                        completed = True
                        usage = event.get("usage") or {}
                if not completed:
                    raise HTTPException(502, "缺少模型调用完成记录")
                try:
                    result = json.loads(output.read_text())
                except (OSError, ValueError):
                    raise HTTPException(502, "模型未返回有效的结构化结果") from None
                return {"model": config["model"], "reasoning_effort":os.getenv("FACTORY_REASONING_EFFORT","high"), "data": result,
                        "usage": {k: v for k, v in usage.items()
                                  if k in {"input_tokens", "cached_input_tokens", "output_tokens"}
                                  and isinstance(v, int)}}
    except OSError:
        raise HTTPException(502, "无法启动 Codex，请检查服务账号的执行环境") from None
    finally:
        _CALL_LOCK.release()


def _post_with_deadline(url: str, *, timeout: float, **kwargs):
    async def request():
        async def send():
            async with httpx.AsyncClient(trust_env=False) as client:
                return await client.post(url, timeout=timeout, **kwargs)
        return await asyncio.wait_for(send(), timeout=timeout)
    try:
        return asyncio.run(request())
    except TimeoutError:
        raise httpx.TimeoutException("model request deadline exceeded") from None


def _generate_openai_compatible(config: dict, prompt: str, schema: dict, timeout_seconds: float) -> dict:
    """Use chat completions strictly as a JSON-only inference backend (no tools)."""
    base_url = config["_base_url"]
    api_key = os.getenv("LLM_API_KEY", "")
    model = config["model"]
    schema_prompt = (INFERENCE_CONTRACT + "\n\nReturn one JSON object that validates against this JSON Schema:\n"
                     + json.dumps(schema, ensure_ascii=False, separators=(",", ":")))
    request_body = {"model": model,
                    "messages": [{"role": "system", "content": schema_prompt},
                                 {"role": "user", "content": prompt}],
                    "temperature": 0, "response_format": {"type": "json_object"}}
    deadline = time.monotonic() + max(1.0, timeout_seconds)
    response = None
    # Text inference has no tool side effects. Retry only rate limits, upstream
    # 5xx and transport failures, with a strict total deadline and short backoff.
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise HTTPException(504, "模型调用超时") from None
        try:
            response = _post_with_deadline(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"}, json=request_body,
                timeout=remaining,
            )
        except httpx.TimeoutException:
            if attempt == 2 or deadline - time.monotonic() <= 1:
                raise HTTPException(504, "模型调用超时") from None
        except httpx.HTTPError:
            if attempt == 2 or deadline - time.monotonic() <= 1:
                raise HTTPException(502, "无法连接配置的模型服务") from None
        else:
            if response.status_code not in {429, 500, 502, 503, 504} or attempt == 2:
                break
        delay = min(float(attempt + 1), max(0.0, deadline - time.monotonic() - 1.0))
        if delay:
            time.sleep(delay)
    if response is None:
        raise HTTPException(502, "无法连接配置的模型服务") from None
    if response.status_code != 200:
        raise HTTPException(502, f"模型服务请求失败（HTTP {response.status_code}）")
    try:
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("invalid response envelope")
        choice = (payload.get("choices") or [])[0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise ValueError("invalid response choice")
        content = choice.get("message", {}).get("content")
        result = json.loads(content) if isinstance(content, str) else None
        validate_json_schema(instance=result, schema=schema)
    except (ValueError, TypeError, KeyError, IndexError):
        raise HTTPException(502, "模型未返回有效的 JSON 结构化结果") from None
    except ValidationError:
        raise HTTPException(502, "模型结果不符合平台要求的 JSON Schema") from None
    usage = payload.get("usage") or {}
    if not isinstance(usage, dict):
        usage = {}
    return {"model": payload.get("model", model), "data": result,
            "usage": {key: value for key, value in usage.items()
                      if key in {"prompt_tokens", "completion_tokens", "total_tokens"}
                      and isinstance(value, int)}}


def allowed_models() -> list[str]:
    """Explicit operator allowlist; availability is established by real calls."""
    backend = os.getenv("FACTORY_MODEL_BACKEND", "codex").strip().lower()
    default = ("gpt-6.1-sol,qwen3.8-27b" if backend == "hybrid" else
               "qwen3.8-27b" if backend in {"openai-compatible", "openai_compatible"} else
               "gpt-6.1-sol,gpt-6-sol")
    from services.factory_model_catalog import catalog
    return list(dict.fromkeys([*filter(None, os.getenv("FACTORY_ALLOWED_MODELS", default).split(",")), *catalog()]))
