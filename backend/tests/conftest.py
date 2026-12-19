"""Test environment: isolated database/files under a temp VAR_DIR, APP_ENV=test, and a REAL uvicorn server on the
test port (9123) plus a real worker process, so API tests go over HTTP against SQLite exactly as in production.
Nothing here talks to the dev database (var/dev) or the dev ports."""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
TEST_PORT = int(os.environ.get("TEST_API_PORT", "9123"))
_VAR = Path(tempfile.mkdtemp(prefix="jg-test-"))

os.environ.update({
    "APP_ENV": "test",
    "API_PORT": str(TEST_PORT),
    "VAR_DIR": str(_VAR),
    "RATE_LIMIT_PER_MIN": "100000",
    "SPEECH_RATE_LIMIT_PER_MIN": "1000",
    "ADMIN_TOKEN": "test-admin-token",
    "WORKER_API_BASE": f"http://127.0.0.1:{TEST_PORT}",
})
sys.path.insert(0, str(BACKEND))


def _wait(url: str, proc: subprocess.Popen, seconds: float = 60) -> None:
    import httpx
    t0 = time.time()
    while time.time() - t0 < seconds:
        if proc.poll() is not None:
            raise RuntimeError(f"process exited early with {proc.returncode}")
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.3)
    raise RuntimeError(f"{url} not ready after {seconds}s")


@pytest.fixture(scope="session")
def var_dir() -> Path:
    return _VAR


@pytest.fixture(scope="session")
def server():
    """Real API process on the test port."""
    import socket
    with socket.socket() as sk:
        if sk.connect_ex(("127.0.0.1", TEST_PORT)) == 0:
            pytest.exit(f"port {TEST_PORT} is already in use (is `scripts/start.sh test` running? stop it with "
                        f"`scripts/stop.sh test`); refusing to run against a database that is not this test's", returncode=3)
    log = open(_VAR / "api.log", "wb")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(TEST_PORT)],
                            cwd=BACKEND, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
    try:
        _wait(f"http://127.0.0.1:{TEST_PORT}/api/v1/health", proc)
        yield f"http://127.0.0.1:{TEST_PORT}"
    finally:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


@pytest.fixture(scope="session")
def worker(server):
    log = open(_VAR / "worker.log", "wb")
    proc = subprocess.Popen([sys.executable, "-m", "app.worker"], cwd=BACKEND, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
    time.sleep(1.0)
    try:
        yield proc
    finally:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


@pytest.fixture(scope="session")
def http(server):
    import httpx
    with httpx.Client(base_url=server, timeout=120) as c:
        yield c


@pytest.fixture()
def conn(server):
    """Direct connection to the same test database (server has already migrated and seeded it)."""
    from app.db import connect
    c = connect()
    yield c
    c.close()


@pytest.fixture(scope="session")
def demo(http):
    r = http.post("/api/v1/judge/demos", json={"label": "pytest"})
    assert r.status_code == 201, r.text
    d = r.json()
    return {"id": d["id"], "token": d["token"], "h": {"X-Demo-Token": d["token"]}}


def say_wav(text: str, voice: str, path: Path) -> bytes:
    """Real speech audio produced by the macOS speech synthesizer (used as microphone input for ASR tests)."""
    aiff = path.with_suffix(".aiff")
    subprocess.run(["say", "-v", voice, "-o", str(aiff), text], check=True, timeout=60)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", str(aiff), str(path)], check=True, timeout=60)
    aiff.unlink(missing_ok=True)
    return path.read_bytes()


def pytest_sessionfinish(session, exitstatus):
    if os.environ.get("KEEP_TEST_VAR") != "1":
        shutil.rmtree(_VAR, ignore_errors=True)
