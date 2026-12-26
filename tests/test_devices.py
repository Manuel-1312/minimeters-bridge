"""Capture device choice and lost captures on macOS/Linux. Needs no audio device."""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge  # noqa: E402

PULSE = ["pulse", "Default Source", "hdmi.monitor", "Analog.monitor", "mic"]


def pick(monkeypatch, names, sink="", want=None):
    monkeypatch.setattr(bridge, "input_devices", lambda: [(i, {"name": n}) for i, n in enumerate(names)])
    monkeypatch.setattr(bridge.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=sink))
    return names[bridge.pick_device(want)]


def test_the_monitor_of_the_default_output_is_picked(monkeypatch):
    assert pick(monkeypatch, PULSE, "Analog\n") == "Analog.monitor"


def test_any_monitor_is_picked_when_the_default_output_is_unknown(monkeypatch):
    assert pick(monkeypatch, PULSE) == "hdmi.monitor"


def test_a_microphone_is_never_picked_by_itself(monkeypatch):
    with pytest.raises(RuntimeError):
        pick(monkeypatch, ["pulse", "Default Source", "mic"], "Analog\n")


def test_a_capture_without_data_is_not_alive():
    cap = bridge.SdCapture(None)
    cap.stream = SimpleNamespace(active=True)
    cap.last_data = time.monotonic()
    assert cap.alive()
    cap.last_data -= bridge.STALL
    assert not cap.alive()


@pytest.mark.parametrize("opened_with, now, changed", [
    ("a.monitor", "a.monitor", False),
    ("a.monitor", "b.monitor", True),
    ("a.monitor", ".monitor", False),  # pactl failed: nothing to follow
    (None, "b.monitor", False),  # chosen with -d, or not a monitor
])
def test_the_default_output_is_followed_only_if_it_was_picked(monkeypatch, opened_with, now, changed):
    cap = bridge.SdCapture(None)
    cap.default = opened_with
    monkeypatch.setattr(bridge, "pulse_monitor", lambda: now)
    assert cap.default_changed() is changed
