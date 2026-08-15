"""Camera-path guarantees: no teleports, no terrain/feature clipping, always
looking at something real, and full coverage of the duration."""

import math

import pytest

from worldsmith.gen import CAM_DT, CAM_MARGIN, _ground_max
from worldsmith.spec import build_spec
from worldsmith.themes import THEMES


def _spec(seed, theme="alpine", duration=30.0):
    return build_spec(seed=seed, theme=theme, size=64, duration=duration)


def _step(a, b):
    return math.dist(a, b)


@pytest.mark.parametrize("seed", [1, 7, 42, 1234])
def test_no_teleports(seed):
    spec = _spec(seed)
    pos = spec["camera"]["pos"]
    steps = [_step(a, b) for a, b in zip(pos, pos[1:])]
    # 64-world flythrough at 8 samples/s — anything over 3 units/sample is a jump
    assert max(steps) < 3.0, f"seed {seed}: max step {max(steps):.2f}"
    # and the camera actually moves (a frozen camera is a broken flythrough)
    assert sum(steps) > spec["size"] * 1.5


@pytest.mark.parametrize("seed", [3, 9, 77])
@pytest.mark.parametrize("theme", list(THEMES))
def test_camera_never_clips_solid(seed, theme):
    spec = _spec(seed, theme)
    terrain = {"size": spec["size"], "heights": spec["terrain"]["heights"]}
    # rebuild the feature-top map from the shipped voxels
    tops = [0] * (spec["size"] * spec["size"])
    for x, y, z, _c in spec["features"]["voxels"]:
        i = z * spec["size"] + x
        tops[i] = max(tops[i], y + 1)
    for p in spec["camera"]["pos"]:
        solid = _ground_max(terrain, p[0], p[2], r=1, tops=tops)
        assert p[1] >= solid + 1.0, \
            f"{theme}/{seed}: camera at y={p[1]:.2f} inside solid top {solid:.2f}"


def test_camera_covers_duration():
    spec = _spec(5, duration=30.0)
    cam = spec["camera"]
    assert cam["dt"] == CAM_DT
    expected = int(round(30.0 / CAM_DT)) + 1
    assert abs(len(cam["pos"]) - expected) <= 1
    assert len(cam["pos"]) == len(cam["tgt"])


def test_camera_always_looks_at_something():
    spec = _spec(21)
    for p, q in zip(spec["camera"]["pos"], spec["camera"]["tgt"]):
        d = _step(p, q)
        assert d > 2.0, f"target degenerate: {d:.3f} units from eye"


def test_fov_sane():
    for seed in (2, 8, 99):
        spec = _spec(seed)
        assert 40 <= spec["camera"]["fov"] <= 70


def test_margin_constant_is_positive():
    assert CAM_MARGIN >= 2.0
