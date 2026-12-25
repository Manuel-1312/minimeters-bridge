"""DSP calibration. Needs no audio device."""
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge  # noqa: E402


@pytest.mark.parametrize("fs", [44100, 48000, 88200, 96000, 192000])
def test_minus_20_dbfs_tone_reads_minus_20_lufs(fs):
    dsp = bridge.Dsp(fs, 2)
    t = np.arange(fs * 4) / fs
    s = (0.1 * np.sin(2 * np.pi * 997 * t)).astype(np.float32)
    dsp.push(np.stack([s, s], 1).tobytes())
    dsp.ingest(dsp.pull())
    f = np.frombuffer(dsp.frame(time.time()), np.float32)
    assert len(f) == bridge.FRAME_FLOATS
    assert f[2] == pytest.approx(-20, abs=0.05)  # LUFS M
    assert f[6] == pytest.approx(-20, abs=0.05)  # true peak
    assert f[12] == pytest.approx(997, abs=1)  # peak Hz


def test_k_weighting_matches_the_bs1770_table_at_48k():
    table = [
        [1.53512485958697, -2.69169618940638, 1.19839281085285, 1.0, -1.69065929318241, 0.73248077421585],
        [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621],
    ]
    assert np.allclose(bridge.k_weighting(48000), table, rtol=0, atol=1e-7)
