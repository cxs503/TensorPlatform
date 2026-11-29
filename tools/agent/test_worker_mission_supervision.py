"""Mission supervision regressions using the production worker and native loop.

The optional OpenHands imports are interface stubs; no SDK execution or model
quality is claimed. HTTP/clock fault injection exercises the real worker
methods. Native cancellation and commit fencing use real child processes/Git.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shlex
import subprocess
import sys
import threading
import time
from types import ModuleType, SimpleNamespace
import urllib.error

from pydantic import BaseModel
import pytest


HERE = Path(__file__).resolve().parent


class ToolDefinitionStub:
    name = "test-tool"

    def __init_subclass__(cls, **kwargs):
        cls.name = cls.__name__

    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class TerminalExecutorStub:
    def __init__(self, **kwargs):
        self.arguments = kwargs
        self.calls = []

    def initialize(self, *args, **kwargs):
        self.calls.append(("initialize", args, kwargs))

    def close(self):
        self.calls.append(("close",))

    def __call__(self, *args, **kwargs):
        self.calls.append(("call", args, kwargs))
        return "terminal result"


@pytest.fixture
def worker(monkeypatch):
    """Import the whole production module without its optional SDK runtime."""
    modules = {name: ModuleType(name) for name in (
        "openhands", "openhands.sdk", "openhands.sdk.tool",
        "openhands.sdk.event", "openhands.tools", "openhands.tools.file_editor",
        "openhands.tools.terminal")}
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    sdk = modules["openhands.sdk"]
    sdk.Action = sdk.Observation = BaseModel
    for name in ("Agent", "Conversation", "LLM", "TextContent", "Tool"):
        setattr(sdk, name, SimpleNamespace)
    tool = modules["openhands.sdk.tool"]
    tool.ToolDefinition = ToolDefinitionStub
    tool.ToolExecutor = object
    tool.register_tool = lambda *_args: None
    modules["openhands.sdk.event"].Event = object
    modules["openhands.tools.file_editor"].FileEditorTool = SimpleNamespace(name="editor")
    modules["openhands.tools.terminal"].TerminalExecutor = TerminalExecutorStub
    modules["openhands.tools.terminal"].TerminalTool = SimpleNamespace(name="terminal")
    spec = importlib.util.spec_from_file_location("supervision_worker", HERE / "tensor_agent.py")
    module = importlib.util.module_from_spec(spec)
    # Import-time daemon environment sanitization is real production behavior;
    # restore the test process immediately so it cannot alter another suite.
    environment = dict(os.environ)
    try:
        spec.loader.exec_module(module)
    finally:
        os.environ.clear()
        os.environ.update(environment)
    monkeypatch.setitem(sys.modules, "tensor_agent", module)
    monkeypatch.syspath_prepend(str(HERE))
    monkeypatch.setitem(sys.modules, "litellm", ModuleType("litellm"))
    native_spec = importlib.util.spec_from_file_location("supervision_native", HERE / "native_harness.py")
    native = importlib.util.module_from_spec(native_spec)
    native_spec.loader.exec_module(native)
    module.native_for_test = native
    return module


class Clock:
    now = 0.0

    def __init__(self):
        self.now = 0.0
        self.on_sleep = None

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        if self.on_sleep:
            self.on_sleep(seconds)

    strftime = staticmethod(time.strftime)


class FakeEvent:
    def __init__(self, clock):
        self.clock = clock
        self.flag = False

    def wait(self, seconds):
        if not self.flag:
            self.clock.now += seconds
        return self.flag

    def set(self):
        self.flag = True

    def is_set(self):
        return self.flag


class NoStartThread:
    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def start(self):
        pass


class Conversation:
    def __init__(self, on_run=None):
        self.pauses = 0
        self.runs = 0
        self.messages = []
        self.on_run = on_run

    def pause(self):
        self.pauses += 1

    def send_message(self, message):
        self.messages.append(message)

    def set_token_callbacks(self, callbacks):
        pass

    def run(self):
        self.runs += 1
        if self.on_run:
            self.on_run()


def claim():
    return {"mission": {"id": 17, "repo": "TensorPlatform", "goal": "bounded test work",
                        "claim_token": "00000000-0000-0000-0000-000000000017",
                        "budget": {"max_wall_seconds": 600, "max_tool_calls": 20}},
            "session_id": 23}


def watched(worker, monkeypatch, responses):
    clock = Clock()
    monkeypatch.setattr(worker, "time", clock)
    monkeypatch.setattr(worker, "threading", SimpleNamespace(
        Event=threading.Event, Lock=threading.Lock, Thread=NoStartThread))
    calls = []

    def api(method, path, body=None, **kwargs):
        calls.append((method, path, body, kwargs))
        result = next(responses)
        return result(runner, clock) if callable(result) else result

    runner = worker.MissionRunner(SimpleNamespace(api=api), claim())
    runner._watch_done = FakeEvent(clock)
    runner.bridge = SimpleNamespace(action_count=0)
    runner.bridge_state = SimpleNamespace(stop_reason=None, cancel_event=runner.cancel_event)
    runner.conversation = Conversation()
    return runner, clock, calls


@pytest.mark.parametrize("code", [401, 403, 404, 409])
def test_rejected_heartbeat_pauses_local_execution(worker, monkeypatch, code):
    runner, _clock, calls = watched(worker, monkeypatch, iter([(code, {})]))
    runner.watch()
    assert len(calls) == 1
    assert runner.stop_reason == "claim_lost"
    assert runner._skip_completion
    assert runner.cancel_event.is_set()
    assert runner.bridge_state.stop_reason == "claim_lost"
    assert runner.conversation.pauses == 1


def test_stop_response_pauses_local_execution(worker, monkeypatch):
    runner, _clock, _calls = watched(worker, monkeypatch, iter([(200, {"action": "stop"})]))
    runner.watch()
    assert runner.stop_reason == "owner_stopped"
    assert runner._skip_completion and runner.conversation.pauses == 1


def test_transient_errors_recover_without_revoking_claim(worker, monkeypatch):
    def end(runner, clock):
        runner._watch_done.set()
        return 0, {}

    runner, _clock, calls = watched(worker, monkeypatch, iter([
        (0, {}), (503, {}), (200, {"action": "continue"}), end]))
    runner.watch()
    assert len(calls) == 4
    assert runner._heartbeat_confirmed_at == 45
    assert runner.stop_reason is None
    assert not runner.cancel_event.is_set()
    assert runner.conversation.pauses == 0


@pytest.mark.parametrize("late_code", [0, 200])
def test_outage_deadline_includes_request_duration(worker, monkeypatch, late_code):
    def late(_runner, clock):
        clock.now += 130
        return late_code, {"action": "continue"}

    runner, clock, calls = watched(worker, monkeypatch, iter([late]))
    runner.watch()
    assert calls[0][3]["deadline"] == 120
    assert clock.now == 145
    assert runner.stop_reason == "heartbeat_unavailable"
    assert runner._skip_completion and runner.conversation.pauses == 1
    assert runner._heartbeat_confirmed_at == 0


def test_grace_configuration_cannot_outlive_server_lease(worker, monkeypatch):
    monkeypatch.setenv("TENSOR_HEARTBEAT_GRACE_SECONDS", "99999")
    runner = worker.MissionRunner(SimpleNamespace(), claim())
    assert runner.heartbeat_grace == 180 < 240


def test_old_watcher_cannot_pause_next_mission(worker, monkeypatch):
    runner, _clock, _calls = watched(worker, monkeypatch, iter([(403, {})]))
    next_conversation = Conversation()
    next_bridge = SimpleNamespace(conversation=next_conversation,
                                  cancel_event=threading.Event(), stop_reason=None)
    worker.BRIDGE = next_bridge
    runner.watch()
    assert runner.conversation.pauses == 1
    assert next_conversation.pauses == 0
    assert not next_bridge.cancel_event.is_set()


@pytest.mark.parametrize("response", [(403, {}), (409, {}), (0, {}), (200, {})])
def test_start_must_be_confirmed_before_worktree_or_model(worker, monkeypatch, response):
    calls = []
    def api(method, path, body=None, **kwargs):
        calls.append(path)
        return response
    monkeypatch.setattr(worker, "prep_worktree", lambda *_a, **_k: pytest.fail("worktree touched"))
    runner = worker.MissionRunner(SimpleNamespace(api=api), claim())
    runner.run()
    assert calls == ["/tensor/missions/17/start"]
    assert runner.stop_reason == "start_unconfirmed"
    assert runner.finished and runner._watch_done.is_set()


def run_with_conversation(worker, monkeypatch, tmp_path, on_run):
    clock = Clock()
    monkeypatch.setattr(worker, "time", clock)
    monkeypatch.setattr(worker, "threading", SimpleNamespace(
        Event=threading.Event, Lock=threading.Lock, Thread=NoStartThread))
    calls, cleanup, memories = [], [], []
    def api(method, path, body=None, **kwargs):
        calls.append(path)
        return 200, {"status": "running"}
    events = SimpleNamespace(action_count=0, emit=lambda *_a: None, close=lambda: None)
    monkeypatch.setattr(worker, "EventBridge", lambda *_a: events)
    monkeypatch.setattr(worker, "STATE_ROOT", str(tmp_path))
    monkeypatch.setattr(worker, "prep_worktree", lambda *_a, **_k: str(tmp_path))
    monkeypatch.setattr(worker, "prep_co_worktrees", lambda *_a, **_k: {})
    monkeypatch.setattr(worker, "worktree_head", lambda _path: "a" * 40)
    monkeypatch.setattr(worker, "build_memory_block", lambda *_a: "")
    monkeypatch.setattr(worker, "build_llm", lambda *_a: None)
    monkeypatch.setattr(worker, "reclaim_mission_space", lambda mid: cleanup.append(mid))
    monkeypatch.setattr(worker, "append_memory", lambda *a, **k: memories.append(a))
    runner = worker.MissionRunner(SimpleNamespace(api=api), claim())
    conversation = Conversation(lambda: on_run(runner))
    monkeypatch.setattr(worker, "Conversation", lambda **_k: conversation)
    return runner, conversation, clock, calls, cleanup, memories


@pytest.mark.parametrize("reason", ["claim_lost", "owner_stopped", "heartbeat_unavailable"])
def test_stopped_run_never_completes_or_cleans_reused_workspace(worker, monkeypatch, tmp_path, reason):
    runner, conversation, _clock, calls, cleanup, memories = run_with_conversation(
        worker, monkeypatch, tmp_path, lambda r: r._stop_local(reason, control_lost=True))
    runner.run()
    assert conversation.runs == 1 and conversation.pauses == 1
    assert calls == ["/tensor/missions/17/start"]
    assert cleanup == [] and memories == []
    assert runner._watch_done.is_set()


def test_stop_during_abort_backoff_does_not_restart_model(worker, monkeypatch, tmp_path):
    def crash(_runner):
        raise TimeoutError("injected model timeout")
    runner, conversation, clock, calls, cleanup, _memories = run_with_conversation(
        worker, monkeypatch, tmp_path, crash)
    clock.on_sleep = lambda seconds: runner._stop_local("claim_lost", control_lost=True) if seconds == 10 else None
    runner.run()
    assert conversation.runs == 1
    assert len(conversation.messages) == 1
    assert calls == ["/tensor/missions/17/start"] and cleanup == []


def test_platform_request_deadline_bounds_relogin_and_second_request(worker, monkeypatch):
    clock = Clock()
    monkeypatch.setattr(worker, "time", clock)
    api = worker.PlatformAPI()
    api.token = "test-only"
    timeouts = []
    def unauthorized(request, timeout):
        timeouts.append(timeout)
        clock.now += 8
        raise urllib.error.HTTPError(request.full_url, 401, "test", {}, None)
    monkeypatch.setattr(worker.urllib.request, "urlopen", unauthorized)
    def late_login(timeout, *, deadline=None):
        assert timeout == 2
        clock.now += 3
        api.token = "test-only-refreshed"
    monkeypatch.setattr(api, "login", late_login)
    code, _body = api.api("POST", "/heartbeat", {}, deadline=10)
    assert code == 0
    assert timeouts == [5]


@pytest.mark.parametrize("code", [401, 403])
def test_rejected_relogin_remains_explicit_auth_failure(worker, monkeypatch, code):
    api = worker.PlatformAPI()
    def denied(timeout, *, deadline=None):
        raise urllib.error.HTTPError("https://example.invalid/auth/login", code, "test", {}, None)
    monkeypatch.setattr(api, "login", denied)
    status, body = api.api("POST", "/heartbeat", {})
    assert status == code
    assert body == {"detail": "platform authentication rejected"}


def test_heartbeat_response_slow_stream_obeys_total_deadline(worker):
    class SlowBody(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "1000")
            self.end_headers()
            try:
                for _ in range(50):
                    self.wfile.write(b" ")
                    self.wfile.flush()
                    time.sleep(.02)
            except (BrokenPipeError, ConnectionResetError):
                pass

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowBody)
    except PermissionError:
        pytest.skip("local TCP listener unavailable; slow-body integration not run")
    server.daemon_threads = True
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    api = worker.PlatformAPI()
    api.base = f"http://127.0.0.1:{server.server_port}"
    api.token = "test-only"
    started = time.monotonic()
    try:
        code, _body = api.api("POST", "/heartbeat", {}, deadline=started + .15)
        assert code == 0
        assert time.monotonic() - started < .5
    finally:
        server.shutdown()
        server.server_close()
        serving.join(timeout=2)


def test_terminal_guard_preserves_arguments_and_lifecycle(worker):
    executor = worker._SupervisedTerminalExecutor(working_dir="test-workspace")
    executor.initialize("initial-state", example=True)
    assert executor("action", "conversation", flag=True) == "terminal result"
    worker.BRIDGE = SimpleNamespace(stop_reason="claim_lost", cancel_event=threading.Event())
    with pytest.raises(worker.MissionInterrupted):
        executor("forbidden-action", "other-conversation")
    executor.close()
    assert executor.arguments == {"working_dir": "test-workspace"}
    assert executor.calls == [
        ("initialize", ("initial-state",), {"example": True}),
        ("call", ("action", "conversation"), {"flag": True}), ("close",)]


def test_old_tool_instances_cannot_use_next_mission_bridge(worker):
    worker.BRIDGE = SimpleNamespace(stop_reason=None, cancel_event=threading.Event())
    invoked = []
    bridge_tool = worker._FnExecutor(lambda action: invoked.append(action))
    terminal = worker._SupervisedTerminalExecutor(working_dir="old-workspace")
    worker.BRIDGE = SimpleNamespace(stop_reason=None, cancel_event=threading.Event())
    with pytest.raises(worker.MissionInterrupted, match="earlier mission"):
        bridge_tool("stale commit")
    with pytest.raises(worker.MissionInterrupted, match="earlier mission"):
        terminal("stale command")
    assert invoked == [] and terminal.calls == []


@pytest.mark.parametrize("completion_code", [0, 403, 409])
def test_unconfirmed_completion_does_not_clean_or_claim_terminal_memory(worker, monkeypatch, tmp_path, completion_code):
    runner, _conversation, _clock, calls, cleanup, memories = run_with_conversation(
        worker, monkeypatch, tmp_path, lambda _r: None)
    def api(method, path, body=None, **kwargs):
        calls.append(path)
        return (completion_code, {}) if path.endswith("/complete") else (200, {"status": "running"})
    runner.api.api = api
    runner.run()
    assert calls == ["/tensor/missions/17/start", "/tensor/missions/17/complete"]
    assert cleanup == [] and memories == []


def test_native_normal_command_remains_usable(worker, tmp_path):
    native = worker.native_for_test
    harness = object.__new__(native.NativeHarness)
    harness.stop_event = threading.Event()
    harness.r = SimpleNamespace(t0=time.monotonic(), max_wall=60, max_tools=10,
                                stop_reason=None, bridge=SimpleNamespace(action_count=0))
    harness.workspace = str(tmp_path)
    harness._delivery_mode = False
    assert harness._exec("terminal", {"command": "printf supervised"}) == "exit=0\nsupervised"


def test_existing_native_delivery_and_compaction_regressions(worker, monkeypatch):
    monkeypatch.setitem(sys.modules, "native_harness", worker.native_for_test)
    monkeypatch.setattr(worker.native_for_test, "threading", SimpleNamespace(
        Event=threading.Event, Thread=NoStartThread))
    spec = importlib.util.spec_from_file_location("existing_native_regressions", HERE / "test_harness_thicken.py")
    existing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(existing)
    assert existing.main() == 0


def test_stop_between_stage_and_commit_prevents_new_commit(worker, monkeypatch, tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True,
                              capture_output=True, text=True).stdout.strip()
    git("init")
    git("config", "user.name", "supervision-test")
    git("config", "user.email", "supervision@example.invalid")
    (tmp_path / "data.txt").write_text("before")
    git("add", ".")
    git("commit", "-m", "baseline")
    head = git("rev-parse", "HEAD")
    (tmp_path / "data.txt").write_text("candidate")
    stopped = threading.Event()
    worker.BRIDGE = SimpleNamespace(worktree=str(tmp_path), cancel_event=stopped,
                                   stop_reason=None, tool_calls=0)
    original = worker._git
    def stage_then_stop(args):
        result = original(args)
        if args[0] == "add":
            stopped.set()
        return result
    monkeypatch.setattr(worker, "_git", stage_then_stop)
    with pytest.raises(worker.MissionInterrupted):
        worker.do_commit(worker.CommitAction(message="must never commit"))
    assert git("rev-parse", "HEAD") == head
    assert git("diff", "--cached", "--name-only") == "data.txt"


def test_native_stop_kills_owned_command_descendants_only(worker, tmp_path):
    native = worker.native_for_test
    harness = object.__new__(native.NativeHarness)
    harness.stop_event = threading.Event()
    harness.r = SimpleNamespace(t0=time.monotonic(), max_wall=60, max_tools=10,
                                stop_reason=None, bridge=SimpleNamespace(action_count=0))
    harness.workspace = str(tmp_path)
    harness._delivery_mode = False
    ready, forbidden, survivor = (tmp_path / name for name in ("ready", "forbidden", "survivor"))
    program = (
        "import os,signal,time; from pathlib import Path; "
        "child=os.fork(); "
        "signal.signal(signal.SIGTERM,signal.SIG_IGN) if child==0 else None; "
        "Path('ready').write_text(str(os.getpid())) if child==0 else None; "
        "time.sleep(1.5 if child==0 else 10); "
        "Path('forbidden').write_text('late side effect')"
    )
    unrelated = subprocess.Popen([sys.executable, "-c",
        "import time; from pathlib import Path; time.sleep(.6); Path('survivor').write_text('alive')"],
        cwd=tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(harness._exec, "terminal", {
                "command": shlex.join([sys.executable, "-c", program]), "timeout": 10})
            deadline = time.monotonic() + 5
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            assert ready.exists(), "native command did not start"
            harness.pause()
            with pytest.raises(native._Paused):
                future.result(timeout=3)
        assert unrelated.wait(timeout=3) == 0
        time.sleep(1.0)
        assert survivor.read_text() == "alive"
        assert not forbidden.exists()
        with pytest.raises(native._Paused):
            harness._exec("terminal", {"command": "touch forbidden"})
        assert not forbidden.exists()
    finally:
        if unrelated.poll() is None:
            unrelated.kill()
            unrelated.wait()
