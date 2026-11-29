import json
from pathlib import Path
import subprocess

from fastapi import HTTPException
import pytest
from sqlalchemy import text

from services import factory_codex


def test_model_auth_roles_and_draft_has_no_mission_side_effect(factory, monkeypatch):
    client, headers = factory["client"], factory["headers"]
    root = "/api/v1/tensor/factory/model"
    calls = []

    def generate(prompt, schema, model=None):
        calls.append(prompt)
        data = {"marker": "TENSORPLATFORM_GPT_OK"} if schema == factory_codex.PROBE_SCHEMA else {
            "goal": "检查指定能耗数据并生成质量报告", "steps": ["核对缺失与重复记录"],
            "acceptance_criteria": ["报告包含检查方法和实际统计结果"]}
        return {"model": model or "test-model", "data": data, "usage": {"output_tokens": 25}}

    monkeypatch.setattr(factory_codex, "generate", generate)
    assert client.get(root).status_code == 401
    assert client.post(root + "/test", headers=headers(5)).status_code == 403
    assert client.post(root + "/draft", headers=headers(5), json={"goal": "Generate a quality report"}).status_code == 403
    assert not calls
    assert client.post(root + "/test", headers=headers(1)).json()["ok"]
    qwen_test = client.post(root + "/test?model=qwen3.8-27b", headers=headers(1))
    assert qwen_test.status_code == 200
    assert qwen_test.json()["model"] == "qwen3.8-27b"
    with factory["engine"].connect() as db:
        before = db.execute(text("SELECT count(*) FROM tensor_dev_missions")).scalar()
    draft = client.post(root + "/draft", headers=headers(2), json={"goal": "检查示例能耗数据的质量并给出验收标准"})
    assert draft.status_code == 200, draft.text
    assert draft.json()["requires_review"] is True
    with factory["engine"].connect() as db:
        assert db.execute(text("SELECT count(*) FROM tensor_dev_missions")).scalar() == before
    assert client.post(root + "/draft", headers=headers(2), json={"goal": "x" * 6001}).status_code == 422
    monkeypatch.setattr(factory_codex, "generate", lambda *a: {"model": "test", "data": {"goal": "missing fields"}, "usage": {}})
    assert client.post(root + "/draft", headers=headers(2), json={"goal": "Generate a quality report"}).status_code == 502


def test_codex_bridge_redaction_and_tool_free_command(monkeypatch):
    config = {"configured": True, "model": "test-model", "_binary": "/test/codex",
              "_provider_id": "local", "_provider": {"wire_api": "responses"}}
    monkeypatch.setattr(factory_codex, "configuration", lambda: config)
    assert "_provider" not in factory_codex.status()
    assert "_binary" not in factory_codex.status()
    seen = {}

    class Process:
        returncode = 0

        def __init__(self, command, **kwargs):
            seen.update(command=command, kwargs=kwargs)
            self.output = Path(command[command.index("--output-last-message") + 1])

        def communicate(self, input, timeout):
            self.output.write_text('{"marker":"TENSORPLATFORM_GPT_OK"}')
            seen["input"] = input
            seen["kwargs"]["stdout"].write(json.dumps({"type": "turn.completed", "usage": {
                "output_tokens": 10, "private": "do-not-expose"}}) + "\n")

    monkeypatch.setattr(factory_codex.subprocess, "Popen", Process)
    result = factory_codex.generate("fixed prompt", factory_codex.PROBE_SCHEMA)
    assert result["data"] == {"marker": "TENSORPLATFORM_GPT_OK"}
    assert result["usage"] == {"output_tokens": 10}
    assert "--ignore-user-config" in seen["command"]
    assert seen["command"][seen["command"].index("--sandbox") + 1] == "read-only"
    assert "features.shell_tool=false" in seen["command"]
    assert "developer_instructions=" + json.dumps(factory_codex.INFERENCE_CONTRACT) in seen["command"]
    assert seen["input"].startswith(factory_codex.INFERENCE_CONTRACT)
    assert "features.multi_agent=false" in seen["command"]
    assert 'model_reasoning_effort="high"' in seen["command"]
    assert result["reasoning_effort"]=="high"
    assert "--dangerously-bypass-approvals-and-sandbox" not in seen["command"]


def test_openai_compatible_backend_emits_schema_constrained_tool_free_chat(monkeypatch):
    monkeypatch.setenv("FACTORY_MODEL_BACKEND", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "http://model-gateway.local/v1/")
    monkeypatch.setenv("LLM_API_KEY", "test-secret-never-returned")
    monkeypatch.setenv("LLM_MODEL", "qwen3.8-27b")
    config = factory_codex.configuration()
    assert config["configured"] is True
    assert config["model"] == "qwen3.8-27b"
    assert config["wire_api"] == "chat/completions"
    assert "_base_url" not in factory_codex.status()
    seen = {}

    class Response:
        status_code = 200
        def json(self):
            return {"model": "qwen3.8-27b", "choices": [{"message": {
                "content": '{"marker":"TENSORPLATFORM_GPT_OK"}'}}],
                "usage": {"prompt_tokens": 8, "completion_tokens": 4, "secret": 1}}

    def post(url, **kwargs):
        seen.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(factory_codex, "_post_with_deadline", post)
    result = factory_codex.generate("probe", factory_codex.PROBE_SCHEMA)
    assert result["data"] == {"marker": "TENSORPLATFORM_GPT_OK"}
    assert result["usage"] == {"prompt_tokens": 8, "completion_tokens": 4}
    assert seen["url"] == "http://model-gateway.local/v1/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer test-secret-never-returned"
    assert seen["json"]["response_format"] == {"type": "json_object"}
    assert "tools" not in seen["json"]
    assert "JSON Schema" in seen["json"]["messages"][0]["content"]
    assert "test-secret-never-returned" not in str(result)


def test_openai_compatible_retries_transient_upstream_failure_within_deadline(monkeypatch):
    monkeypatch.setenv("FACTORY_MODEL_BACKEND", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "http://model-gateway.local/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "qwen3.8-27b")
    class Response:
        def __init__(self, status_code): self.status_code = status_code
        def json(self):
            return {"choices": [{"message": {"content": '{"marker":"TENSORPLATFORM_GPT_OK"}'}}]}
    responses = iter([Response(500), Response(200)])
    calls = []
    monkeypatch.setattr(factory_codex, "_post_with_deadline", lambda *a, **k: calls.append(k) or next(responses))
    monkeypatch.setattr(factory_codex.time, "sleep", lambda _: None)
    result = factory_codex.generate("probe", factory_codex.PROBE_SCHEMA)
    assert result["data"] == {"marker": "TENSORPLATFORM_GPT_OK"}
    assert len(calls) == 2
    assert calls[0]["json"] == calls[1]["json"]


def test_openai_compatible_does_not_retry_auth_or_bad_request(monkeypatch):
    monkeypatch.setenv("FACTORY_MODEL_BACKEND", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "http://model-gateway.local/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "qwen3.8-27b")
    class Response:
        status_code = 401
    calls = []
    monkeypatch.setattr(factory_codex, "_post_with_deadline", lambda *a, **k: calls.append(1) or Response())
    with pytest.raises(HTTPException) as error:
        factory_codex.generate("probe", factory_codex.PROBE_SCHEMA)
    assert error.value.status_code == 502
    assert len(calls) == 1


def test_openai_compatible_backend_rejects_schema_violation(monkeypatch):
    monkeypatch.setenv("FACTORY_MODEL_BACKEND", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "http://model-gateway.local/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "qwen3.8-27b")
    class Response:
        status_code = 200
        def json(self):
            return {"choices": [{"message": {"content": '{"extra":true}'}}]}
    monkeypatch.setattr(factory_codex, "_post_with_deadline", lambda *a, **k: Response())
    with pytest.raises(HTTPException) as error:
        factory_codex.generate("probe", factory_codex.PROBE_SCHEMA)
    assert error.value.status_code == 502
    assert "Schema" in error.value.detail


@pytest.mark.parametrize('payload', [[], {'choices': [[]]}, {'choices': [{'message': []}]}])
def test_malformed_provider_envelopes_return_bounded_error(monkeypatch, payload):
    class Response:
        status_code = 200
        def json(self): return payload
    monkeypatch.setattr(factory_codex, '_post_with_deadline', lambda *a, **k: Response())
    with pytest.raises(HTTPException) as error:
        factory_codex._generate_openai_compatible(
            {'_base_url': 'http://unused', 'model': 'test'}, 'probe',
            factory_codex.PROBE_SCHEMA, 1)
    assert error.value.status_code == 502


def test_provider_deadline_cancels_slow_response(monkeypatch):
    import asyncio
    import time
    class SlowClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kwargs): await asyncio.sleep(5)
    monkeypatch.setattr(factory_codex.httpx, 'AsyncClient', lambda **k: SlowClient())
    start = time.monotonic()
    with pytest.raises(factory_codex.httpx.TimeoutException):
        factory_codex._post_with_deadline('http://unused', timeout=0.05)
    assert time.monotonic() - start < 1


def test_hybrid_platform_keeps_one_gpt_and_routes_qwen_to_chat_completions(monkeypatch):
    monkeypatch.setenv("FACTORY_MODEL_BACKEND", "hybrid")
    monkeypatch.delenv("FACTORY_ALLOWED_MODELS", raising=False)
    monkeypatch.setenv("FACTORY_GPT_MODEL", "gpt-6.1-sol")
    monkeypatch.setenv("FACTORY_QWEN_MODEL", "qwen3.8-27b")
    monkeypatch.setenv("LLM_BASE_URL", "http://qwen.internal/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("CODEX_HOME", "/nonexistent-codex-home")
    assert factory_codex.allowed_models() == ["gpt-6.1-sol", "qwen3.8-27b"]
    config = factory_codex.configuration()
    assert config["model"] == "gpt-6.1-sol"
    assert config["qwen_model"] == "qwen3.8-27b"
    assert config["_qwen"]["configured"] is True
    public = factory_codex.status()
    assert "_qwen" not in public and "_codex" not in public
    assert "test-secret" not in str(public)
    calls = []
    monkeypatch.setattr(factory_codex, "_generate_openai_compatible",
                        lambda cfg, prompt, schema, timeout: calls.append(cfg["model"]) or {
                            "model": cfg["model"], "data": {"marker": "QWEN_OK"}, "usage": {}})
    result = factory_codex.generate("probe", factory_codex.PROBE_SCHEMA, model="qwen3.8-27b")
    assert result["model"] == "qwen3.8-27b"
    assert calls == ["qwen3.8-27b"]


def test_hybrid_configuration_requires_only_one_gpt_allowlisted(monkeypatch, tmp_path):
    codex_home = tmp_path / "codex"
    codex_home.mkdir()
    (codex_home / "config.toml").write_text('model = "gpt-6.1-sol"\n')
    (codex_home / "auth.json").write_text("{}")
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    monkeypatch.setattr(factory_codex.shutil, "which", lambda _: "/usr/bin/codex")
    monkeypatch.setenv("FACTORY_MODEL_BACKEND", "hybrid")
    monkeypatch.setenv("FACTORY_ALLOWED_MODELS", "gpt-6.1-sol,qwen3.8-27b")
    monkeypatch.setenv("FACTORY_GPT_MODEL", "gpt-6.1-sol")
    monkeypatch.setenv("FACTORY_QWEN_MODEL", "qwen3.8-27b")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_BASE_URL", "http://qwen.internal/v1")
    status = factory_codex.status()
    assert status["models"] == ["gpt-6.1-sol", "qwen3.8-27b"]
    assert status["provider_status"]["qwen"]["configured"] is False
    assert "LLM_API_KEY" in status["provider_status"]["qwen"]["missing"]
    assert status["configured"] is True  # GPT remains usable independently.


def test_codex_failure_and_busy_are_bounded_and_do_not_echo_secrets(monkeypatch):
    monkeypatch.setattr(factory_codex, "configuration", lambda: {
        "configured": True, "model": "test", "_binary": "/test/codex", "_provider_id": "test", "_provider": {}})

    def fail(*args, **kwargs):
        raise OSError("sensitive-provider-credential")

    monkeypatch.setattr(factory_codex.subprocess, "Popen", fail)
    with pytest.raises(HTTPException) as error:
        factory_codex.generate("prompt", factory_codex.PROBE_SCHEMA)
    assert error.value.status_code == 502
    assert "sensitive" not in error.value.detail
    assert factory_codex._CALL_LOCK.acquire(blocking=False)
    try:
        with pytest.raises(HTTPException) as error:
            factory_codex.generate("prompt", factory_codex.PROBE_SCHEMA)
        assert error.value.status_code == 429
    finally:
        factory_codex._CALL_LOCK.release()


def test_timeout_terminates_the_entire_model_process_group(monkeypatch):
    monkeypatch.setattr(factory_codex, "configuration", lambda: {
        "configured": True, "model": "test", "_binary": "/test/codex", "_provider_id": "test", "_provider": {}})
    killed = []

    class Process:
        pid = 987654

        def __init__(self, *args, **kwargs):
            pass

        def communicate(self, input, timeout):
            raise subprocess.TimeoutExpired("codex", timeout)

        def wait(self):
            killed.append("reaped")

    monkeypatch.setattr(factory_codex.subprocess, "Popen", Process)
    monkeypatch.setattr(factory_codex.os, "killpg", lambda pid, sig: killed.append((pid, sig)))
    with pytest.raises(HTTPException) as error:
        factory_codex.generate("prompt", factory_codex.PROBE_SCHEMA)
    assert error.value.status_code == 504
    assert killed == [(987654, factory_codex.signal.SIGKILL), "reaped"]
    assert not factory_codex._CALL_LOCK.locked()


def test_native_mcp_activity_is_still_rejected(monkeypatch):
    monkeypatch.setattr(factory_codex, 'configuration', lambda: {
        'configured': True, 'model': 'test', '_binary': '/test/codex',
        '_provider_id': 'test', '_provider': {}})
    class Process:
        returncode = 0
        def __init__(self, command, **kw):
            self.output = Path(command[command.index('--output-last-message') + 1])
            self.events = kw['stdout']
        def communicate(self, input, timeout):
            self.output.write_text('{"marker":"OK"}')
            self.events.write(json.dumps({'type': 'item.completed', 'item': {
                'type': 'mcp_tool_call', 'tool': 'list_mcp_resources'}}) + '\n')
            self.events.write(json.dumps({'type': 'turn.completed'}) + '\n')
    monkeypatch.setattr(factory_codex.subprocess, 'Popen', Process)
    with pytest.raises(HTTPException, match='工具活动'):
        factory_codex.generate('prompt', factory_codex.PROBE_SCHEMA)
