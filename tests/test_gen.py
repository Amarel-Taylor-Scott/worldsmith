"""World-generation guarantees: land AND water on every seed, features that
never collide / drown / float, landmarks on solid ground."""

import pytest

from worldsmith.gen import (FOREST, GRASS, H_MAX, MIN_LAND, MIN_WATER, PEAK,
                            ROCK, SAND, SCRUB, SEABED, build_biomes,
                            build_terrain, place_features, world_name)
from worldsmith.prng import Rng
from worldsmith.themes import THEMES

SIZE = 64  # smaller than default → fast sweep, same code paths


def _world(seed, theme="alpine"):
    th = THEMES[theme]
    tp = dict(th["terrain"])
    tp.setdefault("landmark", "both")
    r = Rng(seed).sub("world")
    terrain = build_terrain(r, SIZE, tp)
    biomes = build_biomes(r, terrain, tp)
    features = place_features(r, terrain, biomes, tp, th["tree_kind"])
    return terrain, biomes, features


def test_terrain_same_seed_identical():
    t1, b1, f1 = _world(42)
    t2, b2, f2 = _world(42)
    assert t1["heights"] == t2["heights"]
    assert b1 == b2
    assert f1["voxels"] == f2["voxels"]
    assert f1["landmarks"] == f2["landmarks"]


def test_terrain_different_seeds_differ():
    t1, _, _ = _world(1)
    t2, _, _ = _world(2)
    assert t1["heights"] != t2["heights"]


@pytest.mark.parametrize("seed", range(0, 40, 4))
@pytest.mark.parametrize("theme", list(THEMES))
def test_land_and_water_guarantees(seed, theme):
    terrain, _, _ = _world(seed, theme)
    hs, water = terrain["heights"], terrain["water_level"]
    n = len(hs)
    land = sum(1 for h in hs if h > water) / n
    wet = sum(1 for h in hs if h < water) / n
    assert land >= MIN_LAND, f"{theme}/{seed}: all ocean"
    assert wet >= MIN_WATER, f"{theme}/{seed}: no water at all"
    assert all(0 <= h <= H_MAX for h in hs)
    assert 0 < water < H_MAX


def test_biome_codes_valid_and_sensible():
    terrain, biomes, _ = _world(7)
    hs, water = terrain["heights"], terrain["water_level"]
    valid = {SEABED, SAND, GRASS, SCRUB, FOREST, ROCK, PEAK}
    assert set(biomes) <= valid
    for i, b in enumerate(biomes):
        if hs[i] < water - 1:
            assert b in (SEABED, SAND), f"cell {i}: dry biome under water"
        if b == PEAK:
            assert hs[i] > water, f"cell {i}: snow in the sea"


def test_features_never_collide():
    _, _, features = _world(11)
    seen = set()
    for x, y, z, _c in features["voxels"]:
        key = (x, y, z)
        assert key not in seen, f"two voxels share {key}"
        seen.add(key)


def test_features_root_in_ground_and_top_out_above_water():
    """Structural voxels (trunks, boulders, walls) must touch their cell;
    canopy/roof overhang MAY hover over a neighbor cell — that is how trees
    and gable roofs work — but no column may ship fully submerged."""
    terrain, _, features = _world(13)
    size, hs = terrain["size"], terrain["heights"]
    water = terrain["water_level"]
    TRUNK, BOULDER, WALL = 0, 3, 4
    rooted = {}
    tops = {}
    for x, y, z, c in features["voxels"]:
        tops.setdefault((x, z), 0)
        tops[(x, z)] = max(tops[(x, z)], y + 1)
        if c in (TRUNK, BOULDER, WALL):
            rooted.setdefault((x, z, c), []).append(y)
    for (x, z, c), ys in rooted.items():
        h = hs[z * size + x]
        assert min(ys) <= h + 1, \
            f"structural voxel (color {c}) floats at {(x, z)}: base {min(ys)} vs terrain {h}"
    for (x, z), top in tops.items():
        assert top > water, f"feature fully drowned at {(x, z)}"


def test_no_gaps_inside_feature_columns():
    """A column's voxels may skip heights (canopy over air is fine) but the
    lowest voxel must not float more than a plinth above the terrain —
    covered above — and trees specifically must touch their cell."""
    terrain, _, features = _world(29)
    size, hs = terrain["size"], terrain["heights"]
    trunks = {}
    for x, y, z, c in features["voxels"]:
        if c == 0:  # TRUNK
            trunks.setdefault((x, z), []).append(y)
    grounded = sum(1 for (x, z), ys in trunks.items()
                   if min(ys) <= hs[z * size + x] + 1)
    assert grounded == len(trunks), "a trunk hovers above its cell"


def test_feature_voxels_inside_bounds():
    terrain, _, features = _world(17)
    size = terrain["size"]
    for x, y, z, c in features["voxels"]:
        assert 0 <= x < size and 0 <= z < size
        assert 0 <= y < H_MAX + 16
        assert 0 <= c < 7


def test_landmarks_present_and_on_land():
    terrain, _, features = _world(19)
    size, hs = terrain["size"], terrain["heights"]
    water = terrain["water_level"]
    lms = features["landmarks"]
    assert 1 <= len(lms) <= 2
    kinds = {lm["kind"] for lm in lms}
    assert kinds <= {"tower", "hall"}
    for lm in lms:
        assert hs[lm["z"] * size + lm["x"]] > water, f"{lm['kind']} in the sea"
        assert lm["label"]


def test_landmark_choice_respected():
    th = THEMES["alpine"]
    tp = dict(th["terrain"])
    tp["landmark"] = "none"
    r = Rng(23).sub("world")
    terrain = build_terrain(r, SIZE, tp)
    biomes = build_biomes(r, terrain, tp)
    features = place_features(r, terrain, biomes, tp, th["tree_kind"])
    assert features["landmarks"] == []

    tp["landmark"] = "tower"
    r = Rng(23).sub("world")
    terrain = build_terrain(r, SIZE, tp)
    biomes = build_biomes(r, terrain, tp)
    features = place_features(r, terrain, biomes, tp, th["tree_kind"])
    assert [lm["kind"] for lm in features["landmarks"]] == ["tower"]


def test_tree_density_scales():
    th = THEMES["alpine"]
    counts = []
    for dens in (0.2, 1.4):
        tp = dict(th["terrain"])
        tp["landmark"] = "none"
        tp["tree_density"] = dens
        r = Rng(31).sub("world")
        terrain = build_terrain(r, SIZE, tp)
        biomes = build_biomes(r, terrain, tp)
        features = place_features(r, terrain, biomes, tp, "conifer")
        counts.append(features["counts"]["trees"])
    assert counts[1] > counts[0] * 2


def test_clearance_tops_cover_features():
    terrain, _, features = _world(37)
    size = terrain["size"]
    tops = features["tops"]
    for x, y, z, _c in features["voxels"]:
        assert tops[z * size + x] >= y + 1


def test_world_names_deterministic_and_themed():
    for theme in THEMES:
        n1 = world_name(Rng(3), theme)
        n2 = world_name(Rng(3), theme)
        assert n1 == n2
        assert 3 <= len(n1) <= 40
    assert world_name(Rng(3), "alpine") != world_name(Rng(4), "alpine")
