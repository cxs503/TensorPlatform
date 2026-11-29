"""Test-only PostgreSQL cluster on loopback TCP when Unix sockets are unavailable.

No external DSN is accepted. The caller supplies a new directory inside its
temporary test runtime; this helper initializes the cluster itself, generates a
short-lived password, listens only on 127.0.0.1, and disables Unix sockets.
"""
from __future__ import annotations

import atexit
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import time
from urllib.parse import quote

import psycopg2


class TemporaryTcpPostgres:
    def __init__(self, data_dir: Path, *, binaries: Path):
        self.data_dir = Path(data_dir)
        if self.data_dir.exists():
            raise ValueError("test PostgreSQL requires a new, nonexistent cluster directory")
        self.username = "factory_test"
        self.password = secrets.token_urlsafe(32)
        self.process: subprocess.Popen | None = None
        self.log = None
        password_file = self.data_dir.parent / "postgres-init-password"
        # Mode 0600 is established at creation, before any password is written.
        descriptor = os.open(password_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "w") as file:
                file.write(self.password)
            initialized = subprocess.run(
                [str(binaries / "initdb"), "-D", str(self.data_dir),
                 "--username=" + self.username, "--auth-local=reject",
                 "--auth-host=scram-sha-256", "--pwfile", str(password_file),
                 "--no-locale", "-E", "UTF8"],
                capture_output=True, text=True, timeout=30,
            )
            if initialized.returncode:
                raise RuntimeError("temporary PostgreSQL initialization failed: " + initialized.stderr)
        finally:
            password_file.unlink(missing_ok=True)

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reservation:
            reservation.bind(("127.0.0.1", 0))
            self.port = reservation.getsockname()[1]
        self.log_path = self.data_dir.parent / "postgres-tcp.log"
        self.log = self.log_path.open("w+")
        try:
            self.process = subprocess.Popen(
                [str(binaries / "postgres"), "-D", str(self.data_dir),
                 "-h", "127.0.0.1", "-p", str(self.port), "-k", ""],
                stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
            )
            # pytest_sessionfinish is not guaranteed if conftest import fails.
            atexit.register(self.cleanup)
            self._wait_until_ready()
        except BaseException:
            self.cleanup()
            raise

    def _wait_until_ready(self) -> None:
        deadline = time.monotonic() + 15
        while self.process is not None and self.process.poll() is None:
            try:
                connection = psycopg2.connect(
                    host="127.0.0.1", port=self.port, dbname="postgres",
                    user=self.username, password=self.password, connect_timeout=1,
                )
                try:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT 1")
                        assert cursor.fetchone() == (1,)
                finally:
                    connection.close()
                return
            except psycopg2.OperationalError:
                if time.monotonic() >= deadline:
                    break
                time.sleep(0.05)
        self.log.flush()
        raise RuntimeError("temporary loopback PostgreSQL did not start: "
                           + self.log_path.read_text()[-3000:])

    def get_uri(self) -> str:
        return (f"postgresql://{self.username}:{quote(self.password, safe='')}"
                f"@127.0.0.1:{self.port}/postgres")

    def cleanup(self) -> None:
        process = self.process
        if process is not None and process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                # The group belongs only to this new temporary postmaster.
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
        if self.log is not None and not self.log.closed:
            self.log.close()
        atexit.unregister(self.cleanup)
