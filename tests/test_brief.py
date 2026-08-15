"""The AI layer's guardrails. Tests NEVER touch the network — the transport is
monkeypatched to explode, proving the fixture path is fully offline."""

import json

import pytest

import worldsmith.brief as brief_mod
from worldsmith.brief import BriefError, clamp_brief, load_fixture, world_brief
from worldsmith.spec import build_spec


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network transport called during tests")
    monkeypatch.setattr(brief_mod, "_post_json", boom)
    monkeypatch.setattr(brief_mod, "_cloud_key", boom)


def test_fixture_parses_and_clamps():
    b = world_brief("a foggy island monastery", no_ai=True)
    assert b["name"] == "Mistfall Monastery"
    assert b["theme"] == "alpine"
    assert b["landmark"] == "both"
    assert 3 <= len(b["captions"]) <= 5
    assert b["_provenance"]["source"] == "fixture (--no-ai)"


def test_out_of_range_values_are_clamped():
    b = clamp_brief({
        "name": "X" * 500,
        "mood": "Y" * 500,
        "theme": "ashen",
        "terrain": {"height_scale": 900, "roughness": -5, "water_bias": 99,
                    "tree_density": 7.5, "rock_density": "2.9"},
        "landmark": "both",
        "captions": [f"c{i}" * 100 for i in range(20)],
    })
    assert len(b["name"]) == 40
    assert len(b["mood"]) == 80
    t = b["terrain"]
    assert t["height_scale"] == 1.5
    assert t["roughness"] == 0.5
    assert t["water_bias"] == 3
    assert t["tree_density"] == 1.5
    assert t["rock_density"] == 1.5
    assert len(b["captions"]) == 5
    assert all(len(c) <= 60 for c in b["captions"])


def test_garbage_fields_are_dropped_not_fatal():
    b = clamp_brief({
        "name": "Okay",
        "theme": "narnia",                       # unknown → dropped
        "landmark": "castle",                    # unknown → dropped
        "terrain": {"height_scale": "tall"},     # unparseable → default midpoint
        "captions": "not a list",
    })
    assert "theme" not in b
    assert "landmark" not in b
    assert "captions" not in b
    assert b["terrain"]["height_scale"] == 1.0   # midpoint of (0.5, 1.5)


def test_theme_normalization():
    assert clamp_brief({"name": "n", "theme": "Desert-Dusk"})["theme"] == "desert_dusk"
    assert clamp_brief({"name": "n", "theme": " ALPINE "})["theme"] == "alpine"


def test_non_object_brief_raises():
    with pytest.raises(BriefError):
        clamp_brief(["not", "an", "object"])


def test_empty_name_gets_default():
    assert clamp_brief({})["name"] == "Unnamed Reach"


def test_brief_flows_into_spec_deterministically():
    b = world_brief("test world", no_ai=True)
    s1 = build_spec(seed=42, size=48, brief=b)
    s2 = build_spec(seed=42, size=48, brief=b)
    assert s1 == s2
    assert s1["name"] == "Mistfall Monastery"
    assert s1["theme"] == "alpine"
    assert s1["brief"]["_provenance"]["prompt"] == "test world"
    # brief captions become the on-screen captions
    texts = [c["text"] for c in s1["captions"]]
    assert "no road leads here" in texts


def test_brief_water_bias_moves_waterline():
    base = build_spec(seed=50, theme="alpine", size=48)
    up = build_spec(seed=50, theme="alpine", size=48,
                    brief={"name": "n", "terrain": {"water_bias": 3}})
    assert up["water_level"] >= base["water_level"] + 1


def test_saved_brief_round_trips_through_spec_file(tmp_path):
    from worldsmith.spec import load_spec, save_spec
    b = world_brief("round trip", no_ai=True)
    spec = build_spec(seed=13, size=48, brief=b)
    path = save_spec(spec, tmp_path / "b.spec.json")
    loaded = load_spec(path)
    assert loaded["brief"] == b


def test_custom_fixture_path(tmp_path):
    fx = tmp_path / "fx.json"
    fx.write_text(json.dumps({"name": "Custom Land", "theme": "ashen"}))
    b = world_brief("x", no_ai=True, fixture=fx)
    assert b["name"] == "Custom Land"
    assert b["theme"] == "ashen"


def test_default_fixture_exists_and_is_valid():
    raw = load_fixture()
    clamped = clamp_brief(raw)
    assert clamped["name"]
    assert clamped["theme"]
