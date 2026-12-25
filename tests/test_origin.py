"""Which origins the WebSocket accepts. Starts the bridge; needs no audio device, only the port free."""
import asyncio
import subprocess
import sys
from pathlib import Path

import pytest
import websockets

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bridge  # noqa: E402

URL = f"ws://{bridge.HOST}:{bridge.PORT}"


@pytest.fixture(scope="module")
def server():
    proc = subprocess.Popen([sys.executable, "bridge.py"], cwd=ROOT)
    try:
        yield proc
    finally:
        proc.kill()
        proc.wait()


async def handshake(origin):
    for _ in range(40):
        try:
            async with websockets.connect(URL, origin=origin, open_timeout=2):
                return True
        except websockets.InvalidStatus as e:
            assert e.response.status_code == 403
            return False
        except OSError:
            await asyncio.sleep(0.25)  # still starting
    pytest.fail("the bridge did not start")


@pytest.mark.parametrize("origin, accepted", [
    ("https://xpui.app.spotify.com", True),
    (None, True),  # test_client.py and other local programs send no Origin
    ("https://evil.example", False),
    ("https://xpui.app.spotify.com.evil.example", False),
    ("http://localhost:3000", False),
    ("null", False),  # sandboxed iframes and file:// pages
])
def test_only_spotify_and_local_programs_can_connect(server, origin, accepted):
    assert asyncio.run(handshake(origin)) is accepted
    assert server.poll() is None
