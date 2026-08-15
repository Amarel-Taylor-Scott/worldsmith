"""Static engine guarantees: parses under node, deterministic-frame discipline
(no per-frame randomness), context-loss resilience, performance conventions."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ENGINE = Path(__file__).parent.parent / "worldsmith" / "engine.js"
SRC = ENGINE.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_engine_parses_under_node():
    proc = subprocess.run(["node", "--check", str(ENGINE)],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_no_math_random():
    """Every frame is a pure function of t — Math.random would break exact
    seeking and deterministic recording."""
    assert "Math.random" not in SRC


def test_no_date_now_in_frame_path():
    # performance.now only drives the realtime rAF clock, never frame content
    assert "Date.now" not in SRC


def test_context_loss_resilience_wired():
    assert "webglcontextlost" in SRC
    assert "webglcontextrestored" in SRC
    assert "preventDefault" in SRC


def test_preserve_drawing_buffer_follows_fixedstep():
    assert re.search(r"preserveDrawingBuffer:\s*FIXED", SRC)


def test_harness_hooks_defined():
    for hook in ("window.__start", "window.__tick", "window.__seek",
                 "window.__DURATION__", "window.__READY__"):
        assert hook in SRC


def test_noise_functions_exist_for_parity():
    for fn in ("function hash2(", "function vnoise2(", "function fbm2("):
        assert fn in SRC


def test_single_static_world_buffer():
    """The world uploads ONCE (STATIC_DRAW); per-frame work is uniforms only."""
    assert SRC.count("gl.STATIC_DRAW") >= 3
    assert "DYNAMIC_DRAW" not in SRC
    # no buffer re-upload inside renderFrame
    render = SRC[SRC.index("function renderFrame"):SRC.index("function drawCaptions")]
    assert "bufferData" not in render
