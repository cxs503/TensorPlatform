"""GitHub Exchange 包测试夹具。"""

from __future__ import annotations

import json
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any

import pytest


class FakeGitHubHandler(BaseHTTPRequestHandler):
    """Fake GitHub API handler for testing."""

    # Class-level state shared across instances
    state: dict[str, Any] = {
        "issues": {},
        "pulls": {},
        "comments": [],
        "labels": set(),
        "rate_limit_remaining": 5000,
        "rate_limit_reset": int(time.time()) + 3600,
        "etag_store": {},
        "conditional_requests": 0,
        "truncated_calls": 0,
        "request_count": 0,
        "blocked_merge": False,
    }

    def log_message(self, format, *args):
        """Suppress log output."""
        pass

    def _send_json(self, status: int, data: dict):
        if status == 200:
            etag = f"\"{hash(json.dumps(data, sort_keys=True))}\""
            # GitHub 语义：If-None-Match 命中 → 304 Not Modified（零配额消耗）
            if_none_match = self.headers.get("If-None-Match")
            if if_none_match and if_none_match == self.state["etag_store"].get(self.path):
                self.state["conditional_requests"] = self.state.get("conditional_requests", 0) + 1
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("X-RateLimit-Remaining", str(self.state["rate_limit_remaining"]))
                self.send_header("X-RateLimit-Reset", str(self.state["rate_limit_reset"]))
                self.end_headers()
                return
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if status == 200:
            etag = f"\"{hash(json.dumps(data, sort_keys=True))}\""
            self.send_header("ETag", etag)
            self.state["etag_store"][self.path] = etag
        self.send_header("X-RateLimit-Remaining", str(self.state["rate_limit_remaining"]))
        self.send_header("X-RateLimit-Reset", str(self.state["rate_limit_reset"]))
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _send_truncated_json(self, data: dict):
        """故意发送长度大于实际体的响应（模拟 GitHub 大响应体截断 → IncompleteRead）。"""
        raw = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw) + 64))
        self.send_header("X-RateLimit-Remaining", str(self.state["rate_limit_remaining"]))
        self.end_headers()
        self.wfile.write(raw[: len(raw) // 2])
        self.wfile.flush()

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length:
            return json.loads(self.rfile.read(length).decode())
        return {}

    def do_GET(self):
        self.state["request_count"] += 1

        if self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues?"):
            # Return issues with exchange labels
            issues = []
            for num, issue in self.state["issues"].items():
                if "exchange:" in str(issue.get("labels", [])):
                    issues.append(issue)
            self._send_json(200, issues)

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues/"):
            # Return single issue
            parts = self.path.split("/")
            if len(parts) >= 6 and parts[5].isdigit():
                issue_num = int(parts[5])
                if issue_num in self.state["issues"]:
                    issue = self.state["issues"][issue_num].copy()
                    # Convert labels to GitHub API format
                    if "labels" in issue:
                        issue["labels"] = [{"name": l} for l in issue["labels"]]
                    self._send_json(200, issue)
                    return
            self._send_json(404, {"message": "Not found"})

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/pulls/"):
            parts = self.path.split("/")
            if len(parts) >= 6 and parts[5].isdigit():
                pr_num = int(parts[5])
                if pr_num in self.state["pulls"]:
                    self._send_json(200, self.state["pulls"][pr_num])
                    return
            self._send_json(404, {"message": "Not found"})

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues/comments?"):
            self._send_json(200, self.state["comments"])

        elif self.path == "/truncated":
            # 第一次请求发送截断响应体，第二次正常
            self.state["truncated_calls"] = self.state.get("truncated_calls", 0) + 1
            if self.state["truncated_calls"] == 1:
                self._send_truncated_json({"value": "x" * 500})
            else:
                self._send_json(200, {"value": "ok"})

        elif self.path == "/rate_limit":
            self._send_json(200, {
                "resources": {
                    "core": {
                        "remaining": self.state["rate_limit_remaining"],
                        "limit": 5000,
                        "reset": self.state["rate_limit_reset"],
                    }
                }
            })

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/labels"):
            # List labels
            self._send_json(200, [{"name": l} for l in self.state["labels"]])

        else:
            self._send_json(404, {"message": "Not found"})

    def do_POST(self):
        self.state["request_count"] += 1
        body = self._read_body()

        if self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues"):
            # Create issue
            issue_num = max(self.state["issues"].keys(), default=0) + 1
            issue = {
                "number": issue_num,
                "body": body.get("body", ""),
                "labels": body.get("labels", []),
                "state": "open",
            }
            self.state["issues"][issue_num] = issue
            self._send_json(201, issue)

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues/") and "/comments" in self.path:
            # Add comment
            comment = {
                "body": body.get("body", ""),
                "issue_url": self.path,
            }
            self.state["comments"].append(comment)
            self._send_json(201, comment)

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/labels"):
            # Create label
            label_name = body.get("name", "")
            self.state["labels"].add(label_name)
            self._send_json(201, {"name": label_name})

        else:
            self._send_json(404, {"message": "Not found"})

    def do_PUT(self):
        self.state["request_count"] += 1
        body = self._read_body()

        if self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues/") and "/labels" in self.path:
            # Add labels to issue
            parts = self.path.split("/")
            if len(parts) >= 6 and parts[5].isdigit():
                issue_num = int(parts[5])
                if issue_num in self.state["issues"]:
                    current_labels = self.state["issues"][issue_num].get("labels", [])
                    new_labels = body.get("labels", [])
                    for l in new_labels:
                        if l not in current_labels:
                            current_labels.append(l)
                    self.state["issues"][issue_num]["labels"] = current_labels
                    self._send_json(200, {"labels": current_labels})
                    return
            self._send_json(404, {"message": "Not found"})

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/issues/"):
            # Update issue
            parts = self.path.split("/")
            if len(parts) >= 6 and parts[5].isdigit():
                issue_num = int(parts[5])
                if issue_num in self.state["issues"]:
                    if "body" in body:
                        self.state["issues"][issue_num]["body"] = body["body"]
                    if "labels" in body:
                        self.state["issues"][issue_num]["labels"] = body["labels"]
                    self._send_json(200, self.state["issues"][issue_num])
                    return
            self._send_json(404, {"message": "Not found"})

        elif self.path.startswith("/repos/TensorPlatform/TensorArchitect/pulls/") and "/merge" in self.path:
            # FORBIDDEN: merge
            self.state["blocked_merge"] = True
            self._send_json(403, {"message": "Merge forbidden by policy"})

        else:
            self._send_json(404, {"message": "Not found"})

    def do_DELETE(self):
        self.state["request_count"] += 1
        # Handle label removal: /repos/.../issues/{num}/labels/{label}
        if "/issues/" in self.path and "/labels/" in self.path:
            parts = self.path.split("/")
            if len(parts) >= 8 and parts[5].isdigit():
                issue_num = int(parts[5])
                label_name = parts[7] if len(parts) > 7 else ""
                if issue_num in self.state["issues"]:
                    labels = self.state["issues"][issue_num].get("labels", [])
                    # Remove the label (handle both string and dict formats)
                    new_labels = []
                    for l in labels:
                        if isinstance(l, dict):
                            if l.get("name") != label_name:
                                new_labels.append(l)
                        else:
                            if l != label_name:
                                new_labels.append(l)
                    self.state["issues"][issue_num]["labels"] = new_labels
        self._send_json(200, {})


class FakeTPHandler(BaseHTTPRequestHandler):
    """Fake TensorPlatform API handler."""

    state: dict[str, Any] = {
        "verification_requests": [],
        "verification_results": {},
    }

    def log_message(self, format, *args):
        pass

    def _send_json(self, status: int, data: dict):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode()) if length else {}

        if self.path.startswith("/api/v1/verification"):
            # Submit verification
            run_id = f"cj{len(self.state['verification_requests']) + 1000}"
            req = {
                "run_id": run_id,
                "pr_number": body.get("pr_number"),
                "head_sha": body.get("head_sha"),
                "repro_command": body.get("repro_command"),
            }
            self.state["verification_requests"].append(req)
            self._send_json(201, req)

        elif self.path.startswith("/api/v1/verification/") and "/result" in self.path:
            # Get verification result
            parts = self.path.split("/")
            run_id = parts[-2] if len(parts) > 0 else ""
            if run_id in self.state["verification_results"]:
                self._send_json(200, self.state["verification_results"][run_id])
            else:
                self._send_json(404, {"message": "Not found"})

        else:
            self._send_json(404, {"message": "Not found"})

    def do_GET(self):
        if self.path.startswith("/api/v1/verification/") and "/result" in self.path:
            parts = self.path.split("/")
            run_id = parts[-2] if len(parts) > 0 else ""
            if run_id in self.state["verification_results"]:
                self._send_json(200, self.state["verification_results"][run_id])
            else:
                self._send_json(404, {"message": "Not found"})
        else:
            self._send_json(404, {"message": "Not found"})


@pytest.fixture
def fake_github_server(tmp_path: Path) -> tuple[str, dict]:
    """Start fake GitHub server."""
    server = HTTPServer(("127.0.0.1", 0), FakeGitHubHandler)
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"

    # Reset state
    FakeGitHubHandler.state = {
        "issues": {},
        "pulls": {},
        "comments": [],
        "labels": set(),
        "rate_limit_remaining": 5000,
        "rate_limit_reset": int(time.time()) + 3600,
        "etag_store": {},
        "conditional_requests": 0,
        "truncated_calls": 0,
        "request_count": 0,
        "blocked_merge": False,
    }

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield base_url, FakeGitHubHandler.state

    server.shutdown()


@pytest.fixture
def fake_tp_server(tmp_path: Path) -> tuple[str, dict]:
    """Start fake TensorPlatform API server."""
    server = HTTPServer(("127.0.0.1", 0), FakeTPHandler)
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"

    FakeTPHandler.state = {
        "verification_requests": [],
        "verification_results": {},
    }

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield base_url, FakeTPHandler.state

    server.shutdown()


@pytest.fixture
def token_file(tmp_path: Path) -> str:
    """Create a token file."""
    token_path = tmp_path / "github_token"
    token_path.write_text("ghp_fakeToken1234567890abcdef")
    return str(token_path)


@pytest.fixture
def etag_db(tmp_path: Path) -> str:
    """Create etag db path."""
    return str(tmp_path / "test_etags.db")


@pytest.fixture
def mapping_path(tmp_path: Path) -> str:
    """Create mapping path."""
    return str(tmp_path / "test_mapping.json")
