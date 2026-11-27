"""Test setup: isolated data dir and a live server on a free port (persona browsers need the demo apps)."""
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

with socket.socket() as _s:
    _s.bind(("127.0.0.1", 0))
    PORT = _s.getsockname()[1]
os.environ.update(DATA_DIR=tempfile.mkdtemp(prefix="pp-test-"), PORT=str(PORT), SELF_URL=f"http://127.0.0.1:{PORT}",
                  APP_PASSWORD="", OPENAI_API_KEY="", LOG_LEVEL="WARNING")


@pytest.fixture(scope="session")
def live_server():
    import uvicorn

    from app.server import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{PORT}"
    server.should_exit = True


@pytest.fixture
def persona():
    def make(**traits):
        base = {"vision": "typical", "input": "mouse", "dexterity": "typical", "language": "native", "tech": "medium", "patience": 10}
        return {"id": "t", "name": "Test Person", "traits": {**base, **traits}, "emulation": {"zoom": traits.pop("zoom", 1)}}
    return make
