# Extracted from loop-engine/devserver.py — boots the app under test for the gate.
# Origin: the orchestrator started one server per git worktree; here only
# BackendServer is used, to serve `/api/*` + the frontend same-origin so capture()
# and functional_test() exercise the real app. Controls: app process lifecycle.
"""Static dev server lifecycle — one per worktree, on its own port.

Serves a directory with `python -m http.server`. Static files are re-read per
request, so no rebuild/restart is needed after the coder edits files.
"""
from __future__ import annotations

import socket
import subprocess
import sys
import time
from pathlib import Path


class DevServer:
    def __init__(self, root: Path, port: int):
        self.root = Path(root)
        self.port = port
        self._proc: subprocess.Popen | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self, ready_timeout: float = 10.0) -> "DevServer":
        self.root.mkdir(parents=True, exist_ok=True)
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(self.port), "--bind", "127.0.0.1"],
            cwd=str(self.root),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not self._wait_ready(ready_timeout):
            self.stop()
            raise RuntimeError(f"Dev server failed to bind on port {self.port}")
        return self

    def _wait_ready(self, timeout: float) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._proc and self._proc.poll() is not None:
                return False
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.25)
                if sock.connect_ex(("127.0.0.1", self.port)) == 0:
                    return True
            time.sleep(0.1)
        return False

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None

    def __enter__(self) -> "DevServer":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()


class BackendServer:
    """Runs the FastAPI backend (uvicorn) that serves `/api/*` AND the static
    frontend from one origin.

    Capturing the backend-served app means the page is same-origin with its API,
    so `fetch('/api/...')` succeeds (no failed requests, no console errors) and
    `tester.functional_test` has real endpoints to hit. Best-effort: `start()`
    raises if uvicorn is missing or the server never becomes healthy, and callers
    are expected to degrade to a frontend-only gate.
    """

    def __init__(
        self,
        backend_dir: Path,
        module: str = "app.main:app",
        host: str = "127.0.0.1",
        port: int = 8100,
    ):
        self.backend_dir = Path(backend_dir)
        self.module = module
        self.host = host
        self.port = port
        self._proc: subprocess.Popen | None = None

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    @property
    def health_url(self) -> str:
        return f"http://{self.host}:{self.port}/api/health"

    def start(self, ready_timeout: float = 30.0) -> "BackendServer":
        if not self.backend_dir.exists():
            raise RuntimeError(f"Backend dir not found: {self.backend_dir}")
        self._proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", self.module,
                "--host", self.host, "--port", str(self.port),
                "--log-level", "warning",
            ],
            cwd=str(self.backend_dir),  # uvicorn adds cwd to sys.path → `app.main` resolves
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not self._wait_health(ready_timeout):
            self.stop()
            raise RuntimeError(f"Backend failed to become healthy on port {self.port}")
        return self

    def _wait_health(self, timeout: float) -> bool:
        import urllib.request as _req

        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._proc and self._proc.poll() is not None:
                return False  # process exited (e.g. uvicorn/fastapi not installed)
            try:
                with _req.urlopen(self.health_url, timeout=0.5) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                pass
            time.sleep(0.25)
        return False

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None

    def __enter__(self) -> "BackendServer":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()
