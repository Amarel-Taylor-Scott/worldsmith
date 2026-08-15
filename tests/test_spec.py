"""WorldSpec: same seed → byte-identical spec; JSON round-trip; validation."""

import hashlib
import json

import pytest

from worldsmith.spec import (DUR_MAX, DUR_MIN, build_spec, load_spec,
                             save_spec, spec_summary, validate_spec)
from worldsmith.themes import THEMES


def _md5(spec):
    return hashlib.md5(json.dumps(spec, sort_keys=True).encode()).hexdigest()


def test_same_seed_same_spec_md5():
    a = build_spec(seed=42, theme="alpine", size=64)
    b = build_spec(seed=42, theme="alpine", size=64)
    assert _md5(a) == _md5(b)


def test_different_seed_differs():
    a = build_spec(seed=1, theme="alpine", size=64)
    b = build_spec(seed=2, theme="alpine", size=64)
    assert _md5(a) != _md5(b)


def test_auto_theme_is_seeded():
    a = build_spec(seed=1000, size=64)
    b = build_spec(seed=1000, size=64)
    assert a["theme"] == b["theme"]
    themes = {build_spec(seed=s, size=48)["theme"] for s in range(12)}
    assert len(themes) >= 2, "auto theme never varies"


@pytest.mark.parametrize("theme", list(THEMES))
def test_spec_validates_for_every_theme(theme):
    spec = build_spec(seed=9, theme=theme, size=64)
    assert validate_spec(spec) == []
    assert spec["theme"] == theme
    assert spec["duration"] >= DUR_MIN


def test_json_round_trip(tmp_path):
    spec = build_spec(seed=77, theme="ashen", size=64)
    path = save_spec(spec, tmp_path / "w.spec.json")
    loaded = load_spec(path)
    assert loaded == spec
    assert _md5(loaded) == _md5(spec)


def test_duration_clamped():
    lo = build_spec(seed=3, theme="alpine", size=48, duration=5)
    hi = build_spec(seed=3, theme="alpine", size=48, duration=500)
    assert lo["duration"] == DUR_MIN
    assert hi["duration"] == DUR_MAX


def test_size_clamped():
    small = build_spec(seed=3, theme="alpine", size=8)
    assert small["size"] == 48
    big = build_spec(seed=3, theme="alpine", size=500)
    assert big["size"] == 128


def test_unknown_theme_rejected():
    with pytest.raises(ValueError, match="unknown theme"):
        build_spec(seed=1, theme="atlantis")


def test_validate_catches_corruption():
    spec = build_spec(seed=5, theme="alpine", size=48)
    bad = json.loads(json.dumps(spec))
    bad["terrain"]["heights"] = bad["terrain"]["heights"][:-3]
    assert any("heights" in e for e in validate_spec(bad))
    bad2 = json.loads(json.dumps(spec))
    del bad2["camera"]
    assert any("camera" in e for e in validate_spec(bad2))
    bad3 = json.loads(json.dumps(spec))
    bad3["captions"] = []
    assert any("captions" in e for e in validate_spec(bad3))


def test_captions_windows_inside_duration():
    spec = build_spec(seed=8, theme="desert_dusk", size=64)
    for c in spec["captions"]:
        assert 0 <= c["t0"] < c["t1"] <= spec["duration"]
    # sequential, non-overlapping windows
    for a, b in zip(spec["captions"], spec["captions"][1:]):
        assert a["t1"] <= b["t0"] + 1e-9
    assert spec["captions"][0]["big"] is True


def test_feature_colors_resolved_from_palette():
    spec = build_spec(seed=12, theme="archipelago", size=48)
    assert len(spec["features"]["colors"]) == 7
    assert all(c.startswith("#") for c in spec["features"]["colors"])


def test_summary_mentions_the_essentials():
    spec = build_spec(seed=99, theme="alpine", size=48)
    s = spec_summary(spec)
    assert "seed=99" in s and "alpine" in s and "duration" in s
