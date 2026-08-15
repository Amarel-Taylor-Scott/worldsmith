"""Seeded world generation — everything stateful happens HERE, at generate time.

The output is pure data: a quantized heightmap, a biome map, an explicit voxel
list for every tree/rock/landmark, and a camera path sampled at a fixed dt.
The JS engine never rolls a die that changes geometry — it uploads these arrays
once and interpolates, so every frame is a pure function of (spec, t).

Guarantees (all pinned by tests):
- land fraction >= MIN_LAND and water fraction >= MIN_WATER for every seed;
- features never overlap (occupancy grid), never stand in water, never on
  steep cliffs;
- landmarks stand on land, on a platform, inside the central region;
- the camera never clips terrain (cleared by CAM_MARGIN over a neighborhood
  max) and never teleports (per-sample step is bounded).
"""

from __future__ import annotations

import math

from .noise import fbm2
from .prng import Rng

H_MAX = 24            # tallest terrain column, in voxels
MIN_LAND = 0.08       # every world keeps at least this fraction of dry land
MIN_WATER = 0.04      # ... and at least this fraction of open water
CAM_MARGIN = 3.2      # camera clearance over the local solid max (terrain + features)
CAM_DT = 0.125        # camera path sample spacing (s)
SLOPE_ROCK = 3        # neighbor drop that reads as cliff → rock biome

# Biome codes (spec ships ints; the engine maps code → palette color).
SEABED, SAND, GRASS, SCRUB, FOREST, ROCK, PEAK = range(7)

# Feature color slots — index into spec.feature_colors (resolved from palette).
TRUNK, CANOPY, CANOPY2, BOULDER, WALL, ROOF, GLOW = range(7)
FEATURE_COLOR_KEYS = ("trunk", "canopy", "canopy2", "boulder", "wall", "roof", "glow")


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _smoothstep(e0, e1, x):
    t = _clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- terrain

def build_terrain(rng: Rng, size: int, tp: dict) -> dict:
    """Heightmap + moisture → quantized columns with land/water guarantees."""
    seed = rng.sub("height").seed
    mseed = rng.sub("moisture").seed
    iseed = rng.sub("islands").seed
    freq = 3.1 * tp.get("roughness", 1.0) ** 0.35
    gain = _clamp(0.5 * tp.get("roughness", 1.0), 0.32, 0.62)
    falloff = tp.get("island_falloff", 1.5)
    arch = tp.get("archipelago", 0.0)
    hscale = _clamp(tp.get("height_scale", 1.0), 0.35, 1.6)
    water = int(_clamp(tp.get("water_level", 5), 2, 10))

    half = size / 2.0
    heights = [0] * (size * size)
    moisture = [0.0] * (size * size)
    for z in range(size):
        for x in range(size):
            nx, nz = x / size * freq, z / size * freq
            base = fbm2(nx, nz, seed, 5, 2.0, gain)
            shaped = base ** 1.35
            dx, dz = (x - half) / half, (z - half) / half
            d = math.sqrt(dx * dx + dz * dz)
            mask = _clamp(1.0 - d ** falloff, 0.0, 1.0)
            if arch > 0.0:
                field = fbm2(nx * 0.9 + 53.7, nz * 0.9 + 11.3, iseed, 3, 2.0, 0.5)
                blobs = 0.30 + 0.70 * _smoothstep(0.42, 0.60, field)
                mask *= (1.0 - arch) + arch * blobs
            h = shaped * mask * hscale * (H_MAX - 1) * 1.35
            heights[z * size + x] = int(_clamp(round(h), 0, H_MAX))
            moisture[z * size + x] = fbm2(nx * 1.4 + 17.9, nz * 1.4 + 71.2, mseed, 4, 2.0, 0.5)

    # Land/water guarantees: a world with no shore is a bug, not a mood.
    n = size * size
    for _ in range(H_MAX):
        land = sum(1 for h in heights if h > water)
        if land / n >= MIN_LAND:
            break
        heights = [min(H_MAX, h + 1) for h in heights]
    for _ in range(8):
        wet = sum(1 for h in heights if h < water)
        if wet / n >= MIN_WATER:
            break
        water += 1
    water = int(_clamp(water, 2, 12))

    return {"size": size, "heights": heights, "moisture": moisture,
            "water_level": water}


def build_biomes(rng: Rng, terrain: dict, tp: dict) -> list[int]:
    size = terrain["size"]
    hs = terrain["heights"]
    ms = terrain["moisture"]
    water = terrain["water_level"]
    snowline = tp.get("snowline", 0.75)
    rockline = rng.sub("rockline").uniform(0.52, 0.62)
    span = max(1, H_MAX - water)

    out = [0] * (size * size)
    for z in range(size):
        for x in range(size):
            i = z * size + x
            h = hs[i]
            if h < water:
                out[i] = SAND if (water - h) <= 1 else SEABED
                continue
            if h <= water + 1:
                out[i] = SAND
                continue
            # cliffs read as rock regardless of height
            drop = 0
            for ddx, ddz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx2, nz2 = x + ddx, z + ddz
                if 0 <= nx2 < size and 0 <= nz2 < size:
                    drop = max(drop, h - hs[nz2 * size + nx2])
            rel = (h - water) / span
            if rel >= snowline:
                out[i] = PEAK
            elif drop >= SLOPE_ROCK or rel >= rockline:
                out[i] = ROCK
            else:
                m = ms[i]
                out[i] = FOREST if m > 0.60 else (GRASS if m > 0.40 else SCRUB)
    return out


# ---------------------------------------------------------------- prefabs

def _tree_voxels(kind: str, rng: Rng) -> list[tuple[int, int, int, int]]:
    """Voxels relative to the trunk base cell (dy=0 sits ON the terrain top)."""
    v = []
    if kind == "conifer":
        h = rng.rand_int(2, 3)
        for y in range(h):
            v.append((0, y, 0, TRUNK))
        layers = [(2, 0), (1, 1), (1, 2), (0, 3)]
        for r, dy in layers:
            y = h + dy
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if abs(dx) + abs(dz) <= r:
                        v.append((dx, y, dz, CANOPY if (dx + dz) % 2 == 0 else CANOPY2))
    elif kind == "palm":
        h = rng.rand_int(4, 6)
        lean = rng.choice([(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)])
        for y in range(h):
            ox = lean[0] if y >= h - 2 else 0
            oz = lean[1] if y >= h - 2 else 0
            v.append((ox, y, oz, TRUNK))
        cx, cz = lean
        v.append((cx, h, cz, CANOPY))
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            v.append((cx + dx, h, cz + dz, CANOPY))
            v.append((cx + dx * 2, h - 1, cz + dz * 2, CANOPY2))
    elif kind == "cactus":
        h = rng.rand_int(3, 4)
        for y in range(h):
            v.append((0, y, 0, CANOPY))
        if rng.chance(0.7):
            side = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            ay = rng.rand_int(1, h - 2) if h > 2 else 1
            v.append((side[0], ay, side[1], CANOPY2))
            v.append((side[0], ay + 1, side[1], CANOPY2))
    else:  # "spike" — dead snag
        h = rng.rand_int(1, 3)
        for y in range(h):
            v.append((0, y, 0, TRUNK))
        if h >= 2 and rng.chance(0.5):
            side = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            v.append((side[0], h - 1, side[1], CANOPY))
    return v


def _rock_voxels(rng: Rng) -> list[tuple[int, int, int, int]]:
    v = [(0, 0, 0, BOULDER)]
    if rng.chance(0.45):
        side = rng.choice([(1, 0), (0, 1), (-1, 0), (0, -1)])
        v.append((side[0], 0, side[1], BOULDER))
    if rng.chance(0.3):
        v.append((0, 1, 0, BOULDER))
    return v


def _tower_voxels(rng: Rng) -> list[tuple[int, int, int, int]]:
    """Tapered ring-shell watchtower with a glowing lamp room (lighthouse crib)."""
    v = []
    height = rng.rand_int(9, 12)
    for y in range(height):
        r = 2 if y < height - 3 else 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                ring = max(abs(dx), abs(dz))
                if ring == r:
                    band = WALL if (y // 3) % 2 == 0 else ROOF
                    v.append((dx, y, dz, band))
    for dx in range(-1, 2):        # lamp room: glass ring
        for dz in range(-1, 2):
            if max(abs(dx), abs(dz)) == 1:
                v.append((dx, height, dz, GLOW))
    for dx in range(-1, 2):        # cap
        for dz in range(-1, 2):
            v.append((dx, height + 1, dz, ROOF))
    v.append((0, height + 2, 0, ROOF))
    return v


def _hall_voxels(rng: Rng) -> list[tuple[int, int, int, int]]:
    """Gabled long-hall with lit windows."""
    w, d = 7, 5
    hh = rng.rand_int(3, 4)
    v = []
    for y in range(hh):
        for dx in range(w):
            for dz in range(d):
                edge = dx in (0, w - 1) or dz in (0, d - 1)
                if not edge:
                    continue
                x = dx - (w - 1) // 2
                z = dz - (d - 1) // 2
                door = (y <= 1 and dz == 0 and dx == (w - 1) // 2)
                if door:
                    continue
                win = (y == 1 and ((dz in (0, d - 1) and dx % 2 == 1)
                                   or (dx in (0, w - 1) and dz == (d - 1) // 2)))
                v.append((x, y, z, GLOW if win else WALL))
    for lvl in range((d + 1) // 2 + 1):   # gable roof along x
        z0, z1 = lvl - (d - 1) // 2 - 1, (d - 1) // 2 - lvl + 1
        if z0 > z1:
            break
        for dx in range(-1, w + 1):
            x = dx - (w - 1) // 2
            for z in {z0, z1}:            # set: the ridge row (z0 == z1) once
                v.append((x, hh + lvl, z, ROOF))
    return v


# ---------------------------------------------------------------- placement

class _Occupancy:
    def __init__(self, size: int):
        self.size = size
        self.taken = set()

    def free(self, x: int, z: int, r: int) -> bool:
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if (x + dx, z + dz) in self.taken:
                    return False
        return True

    def claim(self, x: int, z: int, r: int):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                self.taken.add((x + dx, z + dz))


def _slope_at(terrain: dict, x: int, z: int) -> int:
    size, hs = terrain["size"], terrain["heights"]
    h = hs[z * size + x]
    worst = 0
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, nz = x + dx, z + dz
        if 0 <= nx < size and 0 <= nz < size:
            worst = max(worst, abs(h - hs[nz * size + nx]))
    return worst


def place_features(rng: Rng, terrain: dict, biomes: list[int], tp: dict,
                   tree_kind: str) -> dict:
    """Seeded, collision-aware placement. Returns voxels + landmark records."""
    size, hs = terrain["size"], terrain["heights"]
    water = terrain["water_level"]
    occ = _Occupancy(size)
    voxels: list[list[int]] = []
    landmarks: list[dict] = []
    tops = [0] * (size * size)     # tallest feature top per cell (camera clearance)

    land_cells = [(x, z) for z in range(size) for x in range(size)
                  if hs[z * size + x] > water + 1]

    def stamp(px, pz, base_y, shape, clearance):
        occ.claim(px, pz, clearance)
        for dx, dy, dz, ci in shape:
            x, y, z = px + dx, base_y + dy, pz + dz
            if 0 <= x < size and 0 <= z < size and 0 <= y < H_MAX + 16:
                voxels.append([x, y, z, ci])
                i = z * size + x
                tops[i] = max(tops[i], y + 1)

    # -- landmarks first (they claim the best ground) --------------------
    lo, hi = int(size * 0.20), int(size * 0.80)
    central = [(x, z) for (x, z) in land_cells if lo <= x <= hi and lo <= z <= hi]
    r_lm = rng.sub("landmarks")
    want = tp.get("landmark", "both")

    if want in ("tower", "both") and central:
        best = max(central, key=lambda c: (hs[c[1] * size + c[0]], -_slope_at(terrain, *c)))
        x, z = best
        base = hs[z * size + x]
        shape = _tower_voxels(r_lm.sub("tower"))
        for dx in range(-2, 3):        # platform so the shell never floats
            for dz in range(-2, 3):
                xx, zz = x + dx, z + dz
                if 0 <= xx < size and 0 <= zz < size:
                    for y in range(hs[zz * size + xx], base + 1):
                        voxels.append([xx, y, zz, WALL])
        stamp(x, z, base + 1, shape, 4)   # atop the plinth (platform top = base+1)
        landmarks.append({"kind": "tower", "x": x, "z": z, "y": base,
                          "label": "the watchtower"})

    if want in ("hall", "both") and central:
        flat = [(x, z) for (x, z) in central
                if _slope_at(terrain, x, z) <= 1 and occ.free(x, z, 6)
                and biomes[z * size + x] in (GRASS, SCRUB, SAND, FOREST)]
        if flat:
            x, z = max(flat, key=lambda c: hs[c[1] * size + c[0]] * 100
                       - (abs(c[0] - size // 2) + abs(c[1] - size // 2)))
            base = hs[z * size + x]
            shape = _hall_voxels(r_lm.sub("hall"))
            for dx in range(-4, 5):
                for dz in range(-3, 4):
                    xx, zz = x + dx, z + dz
                    if 0 <= xx < size and 0 <= zz < size:
                        for y in range(hs[zz * size + xx], base + 1):
                            voxels.append([xx, y, zz, WALL])
            stamp(x, z, base + 1, shape, 5)
            landmarks.append({"kind": "hall", "x": x, "z": z, "y": base,
                              "label": "the long hall"})

    # -- trees ------------------------------------------------------------
    r_tree = rng.sub("trees")
    tree_biomes = {GRASS, FOREST} if tree_kind in ("conifer", "palm") else {GRASS, SCRUB, SAND}
    density = _clamp(tp.get("tree_density", 1.0), 0.0, 1.5)
    want_trees = int(len(land_cells) * 0.030 * density)
    tries = want_trees * 14
    placed = 0
    for _ in range(tries):
        if placed >= want_trees or not land_cells:
            break
        x, z = r_tree.choice(land_cells)
        i = z * size + x
        if biomes[i] not in tree_biomes or _slope_at(terrain, x, z) > 2:
            continue
        if not occ.free(x, z, 2):
            continue
        # cube bottoms sit AT the surface height (engine: cube spans [y, y+1])
        stamp(x, z, hs[i], _tree_voxels(tree_kind, r_tree.sub(f"t{placed}")), 2)
        placed += 1

    # -- rocks ------------------------------------------------------------
    r_rock = rng.sub("rocks")
    density = _clamp(tp.get("rock_density", 1.0), 0.0, 1.5)
    want_rocks = int(len(land_cells) * 0.012 * density)
    placed_r = 0
    for _ in range(want_rocks * 10):
        if placed_r >= want_rocks or not land_cells:
            break
        x, z = r_rock.choice(land_cells)
        i = z * size + x
        if biomes[i] not in (ROCK, SCRUB, SAND, GRASS, PEAK) or not occ.free(x, z, 1):
            continue
        stamp(x, z, hs[i], _rock_voxels(r_rock.sub(f"r{placed_r}")), 1)
        placed_r += 1

    return {"voxels": voxels, "landmarks": landmarks, "tops": tops,
            "counts": {"trees": placed, "rocks": placed_r}}


# ---------------------------------------------------------------- camera

def _ground_max(terrain: dict, x: float, z: float, r: int = 2,
                tops: list[int] | None = None) -> float:
    """Solid top around a world position — Chebyshev-max over terrain AND
    feature voxels (trees, the tower...) so blocky columns can't poke through
    a bilinear underestimate and the camera never flies through a canopy."""
    size, hs = terrain["size"], terrain["heights"]
    cx, cz = int(round(x)), int(round(z))
    worst = 0
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            xx, zz = cx + dx, cz + dz
            if 0 <= xx < size and 0 <= zz < size:
                i = zz * size + xx
                worst = max(worst, hs[i], tops[i] if tops else 0)
    return float(worst)


def _catmull_rom(pts: list[tuple], u: float) -> tuple:
    """u in [0,1] across the whole chain (endpoint-clamped)."""
    n = len(pts) - 1
    f = _clamp(u, 0.0, 1.0) * n
    i = min(n - 1, int(f))
    t = f - i
    p0 = pts[max(0, i - 1)]
    p1 = pts[i]
    p2 = pts[i + 1]
    p3 = pts[min(n, i + 2)]
    out = []
    for k in range(3):
        a = 2 * p1[k]
        b = p2[k] - p0[k]
        c = 2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]
        d = -p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]
        out.append(0.5 * (a + b * t + c * t * t + d * t * t * t))
    return tuple(out)


def build_camera(rng: Rng, terrain: dict, landmarks: list[dict],
                 duration: float, tops: list[int] | None = None) -> dict:
    """Orbit-descend-approach flythrough, sampled at CAM_DT, terrain-cleared."""
    size = terrain["size"]
    water = terrain["water_level"]
    half = size / 2.0
    r_cam = rng.sub("camera")

    if landmarks:
        lm = landmarks[0]
        focus = (float(lm["x"]), float(lm["y"] + 4), float(lm["z"]))
    else:
        hs = terrain["heights"]
        i = max(range(size * size), key=lambda k: hs[k])
        focus = (float(i % size), float(hs[i] + 3), float(i // size))
    second = landmarks[1] if len(landmarks) > 1 else None
    focus2 = (float(second["x"]), float(second["y"] + 3), float(second["z"])) if second \
        else (half, float(water + 2), half)

    a0 = r_cam.uniform(0, math.tau)
    swing = r_cam.uniform(1.9, 2.6) * (1 if r_cam.chance(0.5) else -1)
    r_far = size * 0.78
    r_mid = size * 0.52
    r_near = size * 0.30
    hi_y = H_MAX * 1.9 + r_cam.uniform(4, 9)
    mid_y = H_MAX * 1.15
    low_y = water + r_cam.uniform(4.5, 6.5)

    def ring(cx, cz, r, ang, y):
        return (cx + math.cos(ang) * r, y, cz + math.sin(ang) * r)

    cx, cz = half, half
    fa = math.atan2(focus[2] - cz, focus[0] - cx)
    pos_pts = [
        ring(cx, cz, r_far, a0, hi_y),
        ring(cx, cz, r_far * 0.92, a0 + swing * 0.30, hi_y * 0.82),
        ring(cx, cz, r_mid, a0 + swing * 0.55, mid_y),
        ring(cx, cz, r_near * 1.25, a0 + swing * 0.75, low_y),
        ring(focus[0], focus[2], size * 0.21, a0 + swing * 0.95, focus[1] + 8.0),
        ring(focus[0], focus[2], size * 0.26, a0 + swing * 1.25, focus[1] + 13.0),
        ring(cx, cz, r_mid * 1.1, fa + 0.5, mid_y * 1.15),
        ring(cx, cz, r_far * 0.95, fa + 0.9, hi_y * 0.94),
    ]
    center = (cx, float(water + 3), cz)
    tgt_pts = [center, center,
               (focus2[0], focus2[1], focus2[2]),
               (focus2[0] * 0.4 + focus[0] * 0.6, (focus2[1] + focus[1]) / 2,
                focus2[2] * 0.4 + focus[2] * 0.6),
               focus, focus, focus, center]

    steps = max(2, int(round(duration / CAM_DT)) + 1)
    pos, tgt = [], []
    for i in range(steps):
        u = i / (steps - 1)
        u_s = _smoothstep(0.0, 1.0, u) * 0.25 + u * 0.75   # ease the ends
        p = list(_catmull_rom(pos_pts, u_s))
        q = list(_catmull_rom(tgt_pts, u_s))
        pos.append(p)
        tgt.append(q)

    # Terrain clearance: lift, smooth, then hard re-clamp (smoothing must never
    # push the camera back under a ridge).
    for p in pos:
        p[1] = max(p[1], _ground_max(terrain, p[0], p[2], tops=tops) + CAM_MARGIN,
                   water + 2.0)
    ys = [p[1] for p in pos]
    win = 7
    sm = []
    for i in range(len(ys)):
        lo = max(0, i - win)
        hi = min(len(ys), i + win + 1)
        sm.append(sum(ys[lo:hi]) / (hi - lo))
    for i, p in enumerate(pos):
        p[1] = max(sm[i], _ground_max(terrain, p[0], p[2], tops=tops) + CAM_MARGIN * 0.85,
                   water + 2.0)

    rnd = lambda v: round(v, 3)
    return {
        "fov": round(r_cam.sub("fov").uniform(50, 58), 2),
        "dt": CAM_DT,
        "pos": [[rnd(p[0]), rnd(p[1]), rnd(p[2])] for p in pos],
        "tgt": [[rnd(q[0]), rnd(q[1]), rnd(q[2])] for q in tgt],
    }


# ---------------------------------------------------------------- names

NAME_SYLLABLES = {
    "alpine": (["Kar", "Bren", "Hol", "Var", "Tarn", "Sten", "Gral", "Nor"],
               ["dal", "fell", "mark", "vik", "heim", "grat", "moor", "berg"],
               ["Vale", "Reach", "Hold", "Pass"]),
    "desert_dusk": (["Az", "Mir", "Qas", "Zeh", "Sol", "Nar", "Kha", "Dun"],
                    ["rah", "keth", "sun", "mar", "zir", "dan", "sal", "bar"],
                    ["Dunes", "Expanse", "Mesa", "Waste"]),
    "archipelago": (["Ko", "Ma", "Tala", "Vai", "Oro", "Nau", "Pel", "Isa"],
                    ["ru", "lani", "tao", "moa", "kai", "nui", "reva", "lo"],
                    ["Isles", "Atoll", "Shoals", "Cays"]),
    "ashen": (["Vor", "Mor", "Khag", "Dreth", "Ash", "Gor", "Ulm", "Skel"],
              ["gath", "drum", "veth", "khar", "grim", "dur", "noth", "rak"],
              ["Reach", "Scar", "Wastes", "Maw"]),
}


def world_name(rng: Rng, theme: str) -> str:
    a, b, c = NAME_SYLLABLES.get(theme, NAME_SYLLABLES["alpine"])
    r = rng.sub("name")
    stem = r.choice(a) + r.choice(b)
    if r.chance(0.55):
        return f"{stem} {r.choice(c)}"
    return f"The {r.choice(c)} of {stem}"
