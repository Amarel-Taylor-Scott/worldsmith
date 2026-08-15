"""Palette floors, swept across 200 seeds per theme (the house guarantee).

A seed may roll any color inside its theme bands, so the floors have to hold
for EVERY seed, not just a lucky one: caption ink >= 7:1 on its backdrop,
kicker >= 4.5:1, the waterline separations, and fog anchored to the sky.
"""

import re

import pytest

from worldsmith.palette import (BIOME_KEYS, CAPTION_FLOOR, FEATURE_KEYS,
                                KICKER_FLOOR, WATER_ROCK_FLOOR,
                                WATER_SHORE_FLOOR, build_palette, contrast,
                                hex_to_rgb, luminance, mix)
from worldsmith.prng import Rng
from worldsmith.themes import THEMES

SEEDS = range(200)
HEX_RE = re.compile(r"^#[0-9a-f]{6}$")


def _palettes(theme_name):
    th = THEMES[theme_name]
    for seed in SEEDS:
        yield seed, build_palette(th, Rng(seed).sub("palette"))


@pytest.mark.parametrize("theme_name", list(THEMES))
def test_caption_floors(theme_name):
    for seed, p in _palettes(theme_name):
        cap = p["caption"]
        assert contrast(cap["ink"], cap["backdrop"]) >= CAPTION_FLOOR, \
            f"{theme_name} seed {seed}: ink unreadable"
        assert contrast(cap["kicker"], cap["backdrop"]) >= KICKER_FLOOR, \
            f"{theme_name} seed {seed}: kicker unreadable"


@pytest.mark.parametrize("theme_name", list(THEMES))
def test_waterline_separation(theme_name):
    for seed, p in _palettes(theme_name):
        w = p["water"]
        b = p["biomes"]
        assert contrast(w["shallow"], b["sand"]) >= WATER_SHORE_FLOOR, \
            f"{theme_name} seed {seed}: waterline vanishes against sand"
        assert contrast(w["shallow"], b["rock"]) >= WATER_ROCK_FLOOR, \
            f"{theme_name} seed {seed}: waterline vanishes against rock"
        assert contrast(w["deep"], w["shallow"]) >= 1.15


@pytest.mark.parametrize("theme_name", list(THEMES))
def test_every_color_is_valid_hex(theme_name):
    for seed, p in _palettes(theme_name):
        colors = [p["sky_top"], p["sky_bot"], p["fog"],
                  p["water"]["deep"], p["water"]["shallow"], p["water"]["crest"],
                  p["caption"]["ink"], p["caption"]["kicker"], p["caption"]["backdrop"]]
        colors += [p["biomes"][k] for k in BIOME_KEYS]
        colors += [p["features"][k] for k in FEATURE_KEYS]
        for c in colors:
            assert HEX_RE.match(c), f"{theme_name} seed {seed}: bad hex {c!r}"


@pytest.mark.parametrize("theme_name", list(THEMES))
def test_fog_is_anchored_to_sky(theme_name):
    """Fog must be a mix of the sky colors — terrain fades INTO its own sky."""
    for seed, p in _palettes(theme_name):
        expected = mix(p["sky_bot"], p["sky_top"], 0.30)
        assert p["fog"] == expected, f"{theme_name} seed {seed}"


@pytest.mark.parametrize("theme_name", list(THEMES))
def test_light_parameters_in_range(theme_name):
    for seed, p in _palettes(theme_name):
        assert 0.0 < p["fog_density"] < 0.05
        assert 0.0 < p["ambient"] < 0.6
        assert 0.3 < p["sun_strength"] <= 1.0
        assert 0.5 <= p["side_shade"] <= 0.8
        assert 0 < p["sun_elev"] < 80
        assert 0.0 < p["jitter"] < 0.12
        assert 0.5 <= p["water"]["alpha"] <= 1.0


def test_same_seed_same_palette_different_seed_differs():
    th = THEMES["alpine"]
    a = build_palette(th, Rng(5).sub("palette"))
    b = build_palette(th, Rng(5).sub("palette"))
    c = build_palette(th, Rng(6).sub("palette"))
    assert a == b
    assert a != c


def test_peak_reads_against_rock_in_alpine():
    """Snowcaps exist to be seen: alpine peak vs rock must separate."""
    th = THEMES["alpine"]
    for seed in range(120):
        p = build_palette(th, Rng(seed).sub("palette"))
        assert contrast(p["biomes"]["peak"], p["biomes"]["rock"]) >= 1.8, seed


def test_color_helpers():
    assert hex_to_rgb("#ff8000") == (255, 128, 0)
    assert luminance("#ffffff") > luminance("#000000")
    assert contrast("#ffffff", "#000000") == pytest.approx(21.0, abs=0.1)
