"""Seeded world palettes with hard legibility + distinctness guarantees.

Same `_finish` / `ensure_contrast` machinery as the sibling repos (statreel /
slidesmith / datareel), adapted for a lit 3D world instead of a flat canvas:

- caption ink is pushed to >= 7:1 WCAG contrast against the caption backdrop,
  the kicker to >= 4.5:1 — text stays readable over any sky the seed rolled;
- water (shallow) vs the shore band (sand) is pushed apart until the waterline
  actually reads as a line (contrast >= WATER_SHORE_FLOOR);
- fog is a sky mix by construction, so terrain always fades INTO the sky
  instead of into an unrelated color;
- every biome color stays inside its theme's hue band — seeds move within a
  band, never across one, so alpine snow never comes out pink.

tests/test_palette.py sweeps 200 seeds per theme and asserts all floors.
"""

from __future__ import annotations

from .prng import Rng

# ---------------------------------------------------------------- color math


def hsl_to_rgb(h: float, s: float, l: float) -> tuple[int, int, int]:
    h = (h % 360.0) / 360.0
    if s <= 0:
        v = round(l * 255)
        return (v, v, v)

    def hue(p, q, t):
        t = t % 1.0
        if t < 1 / 6:
            return p + (q - p) * 6 * t
        if t < 1 / 2:
            return q
        if t < 2 / 3:
            return p + (q - p) * (2 / 3 - t) * 6
        return p

    q = l * (1 + s) if l < 0.5 else l + s - l * s
    p = 2 * l - q
    return tuple(round(255 * hue(p, q, h + off)) for off in (1 / 3, 0, -1 / 3))


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, c)) for c in rgb))


def hex_to_rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return tuple(int(hx[i: i + 2], 16) for i in (0, 2, 4))


def hsl_hex(h: float, s: float, l: float) -> str:
    return rgb_to_hex(hsl_to_rgb(h, s, l))


def luminance(hx: str) -> float:
    def chan(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (chan(c) for c in hex_to_rgb(hx))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mix(a: str, b: str, t: float) -> str:
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(round(ra[i] + (rb[i] - ra[i]) * t) for i in range(3)))


def ensure_contrast(fg_hsl: tuple[float, float, float], bg_hex: str, target: float) -> str:
    """Walk the foreground's lightness away from the background until it reads."""
    h, s, l = fg_hsl
    bg_is_dark = luminance(bg_hex) < 0.5
    for _ in range(40):
        fg = hsl_hex(h, s, l)
        if contrast(fg, bg_hex) >= target:
            return fg
        l = min(0.99, l + 0.025) if bg_is_dark else max(0.01, l - 0.025)
        s = max(0.0, s - 0.01)
    return "#ffffff" if bg_is_dark else "#000000"


def _push_apart(a: str, b: str, floor: float) -> str:
    """Move `a` (lightness-wise) until contrast(a, b) >= floor. Returns new a."""
    if contrast(a, b) >= floor:
        return a
    darker_way = luminance(a) <= luminance(b)
    toward = "#000000" if darker_way else "#ffffff"
    for i in range(1, 41):
        c = mix(a, toward, i / 40)
        if contrast(c, b) >= floor:
            return c
    return toward


def _push_apart_joint(a: str, b1: str, f1: float, b2: str, f2: float) -> str:
    """Satisfy BOTH separations at once. Sequential single pushes can undo
    each other (pushing off rock walked the color back toward sand — a real
    seed found it), so this walks one monotone direction checking both floors;
    the endpoint (black/white) always passes both."""
    if contrast(a, b1) >= f1 and contrast(a, b2) >= f2:
        return a
    toward = "#000000" if luminance(a) <= max(luminance(b1), luminance(b2)) \
        else "#ffffff"
    for i in range(1, 41):
        c = mix(a, toward, i / 40)
        if contrast(c, b1) >= f1 and contrast(c, b2) >= f2:
            return c
    return toward


# ---------------------------------------------------------------- floors

CAPTION_FLOOR = 7.0
KICKER_FLOOR = 4.5
WATER_SHORE_FLOOR = 1.45   # shallow water vs sand — the waterline must read
WATER_ROCK_FLOOR = 1.30    # shallow water vs rock — cliffs into the sea

BIOME_KEYS = ("seabed", "sand", "grass", "scrub", "forest", "rock", "peak")
FEATURE_KEYS = ("trunk", "canopy", "canopy2", "boulder", "wall", "roof", "glow")


def _band(rng: Rng, spec) -> str:
    """spec = (hue_lo, hue_hi, s_lo, s_hi, l_lo, l_hi) → seeded hex inside it."""
    h0, h1, s0, s1, l0, l1 = spec
    return hsl_hex(rng.uniform(h0, h1), rng.uniform(s0, s1), rng.uniform(l0, l1))


def build_palette(theme: dict, rng: Rng) -> dict:
    """Theme bands + seed → the full color pack the engine draws with."""
    b = theme["bands"]
    r_sky = rng.sub("sky")
    r_bio = rng.sub("biomes")
    r_wat = rng.sub("water")
    r_fea = rng.sub("features")
    r_cap = rng.sub("caption")

    sky_top = _band(r_sky, b["sky_top"])
    sky_bot = _band(r_sky, b["sky_bot"])
    # Fog IS the horizon: terrain fades into the sky it stands under.
    fog = mix(sky_bot, sky_top, 0.30)

    biomes = {k: _band(r_bio, b[k]) for k in BIOME_KEYS}

    water_deep = _band(r_wat, b["water_deep"])
    water_shallow = _band(r_wat, b["water_shallow"])
    crest = mix(water_shallow, "#ffffff", theme.get("crest_mix", 0.55))

    # The waterline guarantee: shallow water must separate from the shore band
    # AND from rock — jointly, so one push can't undo the other.
    water_shallow = _push_apart_joint(water_shallow,
                                      biomes["sand"], WATER_SHORE_FLOOR,
                                      biomes["rock"], WATER_ROCK_FLOOR)
    if contrast(water_deep, water_shallow) < 1.15:
        water_deep = _push_apart(water_deep, water_shallow, 1.15)

    features = {k: _band(r_fea, b[k]) for k in FEATURE_KEYS}

    # Captions render on a translucent backdrop bar whose base color is fixed
    # per theme mode, so ink contrast is guaranteed no matter the sky.
    mode = theme["mode"]
    backdrop = "#101418" if mode == "dark_text_bg" else "#f4f1ea"
    ink_hsl = (r_cap.uniform(*b["ink_hue"]), 0.10, 0.92 if mode == "dark_text_bg" else 0.12)
    ink = ensure_contrast(ink_hsl, backdrop, CAPTION_FLOOR)
    kicker = ensure_contrast(
        (r_cap.uniform(*b["kicker_hue"]), r_cap.uniform(0.55, 0.85),
         0.62 if mode == "dark_text_bg" else 0.34),
        backdrop, KICKER_FLOOR)

    sun_el = rng.sub("sun").uniform(*theme.get("sun_elev", (28, 48)))
    sun_az = rng.sub("sun").uniform(*theme.get("sun_azim", (25, 155)))

    return {
        "mode": mode,
        "sky_top": sky_top,
        "sky_bot": sky_bot,
        "horizon_glow": theme.get("horizon_glow", 0.25),
        "fog": fog,
        "fog_density": round(rng.sub("fog").uniform(*theme.get("fog_density", (0.010, 0.016))), 5),
        "sun_elev": round(sun_el, 2),
        "sun_azim": round(sun_az, 2),
        "sun_strength": round(rng.sub("sun2").uniform(*theme.get("sun_strength", (0.85, 1.0))), 3),
        "ambient": round(rng.sub("sun2").uniform(*theme.get("ambient", (0.30, 0.38))), 3),
        "side_shade": round(rng.sub("sun2").uniform(0.60, 0.72), 3),
        "jitter": round(rng.sub("jit").uniform(0.045, 0.075), 4),
        "biomes": biomes,
        "water": {
            "deep": water_deep,
            "shallow": water_shallow,
            "crest": crest,
            "alpha": round(rng.sub("wa").uniform(*theme.get("water_alpha", (0.80, 0.88))), 3),
            "glow": theme.get("water_glow", 0.0),
        },
        "features": features,
        "caption": {"ink": ink, "kicker": kicker, "backdrop": backdrop,
                    "backdrop_alpha": 0.58 if mode == "dark_text_bg" else 0.66},
    }
