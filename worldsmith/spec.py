"""Seed + theme (+ optional AI brief) → the full deterministic WorldSpec.

By the time this returns, the world has already happened: gen.py rolled the
terrain, placed every tree, and flew the camera. The spec bundles that with
the palette and captions. Same spec → same video, frame for frame.

The brief (worldsmith brief) never touches geometry directly — it only nudges
the documented terrain clamps and supplies names/captions, and it is SAVED
into the spec, so a spec that came from an AI brief regenerates bit-identically
offline forever.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from . import __version__
from .gen import (CAM_DT, FEATURE_COLOR_KEYS, H_MAX, build_biomes, build_camera,
                  build_terrain, place_features, world_name)
from .palette import build_palette
from .prng import Rng
from .themes import THEMES

DUR_MIN, DUR_MAX = 20.0, 60.0
SIZE_MIN, SIZE_MAX = 48, 128
DEFAULT_SIZE = 96
DEFAULT_DURATION = 30.0

# Documented clamps for brief-steerable terrain parameters (multipliers apply
# to the theme's own base value, then the absolute clamp applies).
BRIEF_CLAMPS = {
    "height_scale": (0.5, 1.5),
    "roughness": (0.5, 1.5),
    "water_bias": (-3, 3),
    "tree_density": (0.0, 1.5),
    "rock_density": (0.0, 1.5),
}
LANDMARK_CHOICES = ("tower", "hall", "both", "none")


def new_seed() -> int:
    return int.from_bytes(os.urandom(4), "big")


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _terrain_params(theme: dict, brief: dict | None) -> dict:
    tp = dict(theme["terrain"])
    tp.setdefault("landmark", "both")
    if not brief:
        return tp
    ov = brief.get("terrain", {}) or {}
    for key in ("height_scale", "roughness", "tree_density", "rock_density"):
        if key in ov:
            lo, hi = BRIEF_CLAMPS[key]
            tp[key] = _clamp(float(ov[key]), lo, hi)
    if "water_bias" in ov:
        lo, hi = BRIEF_CLAMPS["water_bias"]
        tp["water_level"] = tp.get("water_level", 5) + int(_clamp(int(ov["water_bias"]), lo, hi))
    lm = brief.get("landmark")
    if lm in LANDMARK_CHOICES:
        tp["landmark"] = lm
    return tp


def _captions(rng: Rng, name: str, theme: dict, seed: int, landmarks: list,
              duration: float, brief: dict | None) -> list[dict]:
    if brief and brief.get("captions"):
        texts = [str(c)[:64] for c in brief["captions"][:5]]
    else:
        # Ordered to follow the camera: the approach targets the SECOND
        # landmark (~ the 2nd caption window), the close orbit circles the
        # first (~ the 3rd window) — so each label shows over its subject.
        texts = [name]
        if len(landmarks) > 1:
            texts.append(landmarks[1]["label"])
        if landmarks:
            texts.append(landmarks[0]["label"])
        texts.append(theme["tagline"])
        texts.append(f"seed {seed}")
    texts = texts[:5]
    if len(texts) < 3:
        texts += [f"seed {seed}", theme["label"]][: 3 - len(texts)]

    out = []
    lead = 0.8
    tail = 1.2
    slot = (duration - lead - tail) / len(texts)
    for i, text in enumerate(texts):
        t0 = lead + i * slot
        t1 = t0 + min(slot - 0.5, 5.2)
        kicker = theme["label"].upper() if i == 0 else ""
        out.append({"text": text, "kicker": kicker,
                    "t0": round(t0, 2), "t1": round(t1, 2),
                    "big": i == 0})
    return out


# ---------------------------------------------------------------- build

def build_spec(seed: int | None = None, theme: str | None = None,
               size: int = DEFAULT_SIZE, duration: float = DEFAULT_DURATION,
               brief: dict | None = None) -> dict:
    seed = new_seed() if seed is None else int(seed) & 0xFFFFFFFF
    rng = Rng(seed)

    theme_name = theme or (brief or {}).get("theme") or rng.sub("theme").choice(list(THEMES))
    if theme_name not in THEMES:
        raise ValueError(f"unknown theme {theme_name!r} (have: {', '.join(THEMES)})")
    th = THEMES[theme_name]

    size = int(_clamp(int(size), SIZE_MIN, SIZE_MAX))
    duration = float(_clamp(float(duration), DUR_MIN, DUR_MAX))

    tp = _terrain_params(th, brief)
    r_world = rng.sub("world")
    terrain = build_terrain(r_world, size, tp)
    biomes = build_biomes(r_world, terrain, tp)
    features = place_features(r_world, terrain, biomes, tp, th["tree_kind"])
    camera = build_camera(r_world, terrain, features["landmarks"], duration,
                          tops=features["tops"])
    palette = build_palette(th, rng.sub("palette"))

    name = (brief or {}).get("name") or world_name(rng, theme_name)
    name = str(name)[:40]
    mood = str((brief or {}).get("mood") or th["tagline"])[:80]

    spec = {
        "worldsmith": __version__,
        "seed": seed,
        "theme": theme_name,
        "name": name,
        "mood": mood,
        "size": size,
        "height_max": H_MAX,
        "water_level": terrain["water_level"],
        "duration": duration,
        "palette": palette,
        "terrain": {"heights": terrain["heights"], "biomes": biomes},
        "features": {
            "voxels": features["voxels"],
            "colors": [palette["features"][k] for k in FEATURE_COLOR_KEYS],
            "counts": features["counts"],
        },
        "landmarks": features["landmarks"],
        "camera": camera,
        "captions": _captions(rng.sub("captions"), name, th, seed,
                              features["landmarks"], duration, brief),
    }
    if brief:
        spec["brief"] = brief
    errors = validate_spec(spec)
    if errors:
        raise ValueError("generated an invalid spec (bug):\n  " + "\n  ".join(errors))
    return spec


# ---------------------------------------------------------------- validate

REQUIRED_KEYS = ("worldsmith", "seed", "theme", "name", "size", "height_max",
                 "water_level", "duration", "palette", "terrain", "features",
                 "camera", "captions")


def validate_spec(spec: dict) -> list[str]:
    errs = []
    for k in REQUIRED_KEYS:
        if k not in spec:
            errs.append(f"missing key: {k}")
    if errs:
        return errs
    size = spec["size"]
    n = size * size
    t = spec["terrain"]
    if len(t.get("heights", [])) != n:
        errs.append(f"terrain.heights must have {n} entries")
    if len(t.get("biomes", [])) != n:
        errs.append(f"terrain.biomes must have {n} entries")
    if not (DUR_MIN <= spec["duration"] <= DUR_MAX):
        errs.append(f"duration must be within [{DUR_MIN}, {DUR_MAX}]")
    if not (0 < spec["water_level"] < spec["height_max"]):
        errs.append("water_level must sit inside the height range")
    cam = spec["camera"]
    if len(cam.get("pos", [])) < 2 or len(cam.get("pos", [])) != len(cam.get("tgt", [])):
        errs.append("camera.pos/tgt must be equal-length sampled paths (>= 2)")
    expected = int(round(spec["duration"] / cam.get("dt", CAM_DT))) + 1
    if cam.get("pos") and abs(len(cam["pos"]) - expected) > 1:
        errs.append(f"camera path length {len(cam['pos'])} does not cover duration "
                    f"(expected ~{expected})")
    if not (2 <= len(spec["captions"]) <= 6):
        errs.append("captions must have 2..6 entries")
    for c in spec["captions"]:
        if not (0 <= c["t0"] < c["t1"] <= spec["duration"] + 0.01):
            errs.append(f"caption window out of range: {c}")
    if len(spec["features"].get("colors", [])) != len(FEATURE_COLOR_KEYS):
        errs.append("features.colors must map every feature color slot")
    for vx in spec["features"].get("voxels", [])[:200000]:
        if len(vx) != 4:
            errs.append(f"bad feature voxel: {vx}")
            break
    return errs


# ---------------------------------------------------------------- io

def save_spec(spec: dict, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    return path


def load_spec(path: str | Path) -> dict:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = validate_spec(spec)
    if errors:
        raise ValueError(f"invalid spec {path}:\n  " + "\n  ".join(errors))
    return spec


def spec_summary(spec: dict) -> str:
    f = spec["features"]["counts"]
    lms = ", ".join(l["kind"] for l in spec.get("landmarks", [])) or "none"
    return (f"{spec['name']!r} — theme={spec['theme']} seed={spec['seed']} "
            f"size={spec['size']}² water={spec['water_level']} "
            f"trees={f['trees']} rocks={f['rocks']} landmarks={lms} "
            f"duration={spec['duration']:.0f}s")
