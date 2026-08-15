"""The world engines. A theme fixes the family — hue bands for every biome and
feature, sky/fog character, and the terrain's shape (how tall, how rough, how
much of it drowns). The seed picks everything inside those bands, so one theme
never renders the same world twice.

Band format: (hue_lo, hue_hi, sat_lo, sat_hi, light_lo, light_hi) — seeds move
within a band, never across one (the palette test pins the floors).

Terrain params are the documented clamps the AI brief may steer within:
  height_scale  0.5–1.5   overall relief multiplier
  roughness     0.5–1.5   fbm detail gain multiplier
  water_bias    -3–3      raises/lowers the waterline (voxels)
  tree_density  0.0–1.5   feature multiplier
  rock_density  0.0–1.5   feature multiplier
"""

from __future__ import annotations

THEMES: dict[str, dict] = {
    "alpine": {
        "label": "Alpine Vale",
        "tagline": "pine valleys, granite ridges, snowline, a cold blue lake",
        "mode": "dark_text_bg",
        "terrain": {"height_scale": 1.15, "roughness": 1.0, "water_level": 5,
                    "island_falloff": 1.6, "archipelago": 0.0,
                    "tree_density": 1.0, "rock_density": 0.8, "snowline": 0.72},
        "tree_kind": "conifer",
        "sun_elev": (30, 50), "sun_azim": (30, 140),
        "fog_density": (0.008, 0.0115),
        "bands": {
            "sky_top": (205, 225, 0.45, 0.65, 0.38, 0.52),
            "sky_bot": (195, 215, 0.35, 0.55, 0.70, 0.82),
            "seabed":  (200, 215, 0.25, 0.40, 0.22, 0.30),
            "sand":    (42, 55, 0.28, 0.42, 0.62, 0.72),
            "grass":   (95, 125, 0.32, 0.48, 0.38, 0.50),
            "scrub":   (75, 95, 0.28, 0.42, 0.34, 0.44),
            "forest":  (110, 140, 0.30, 0.45, 0.26, 0.36),
            "rock":    (210, 230, 0.06, 0.14, 0.42, 0.54),
            "peak":    (200, 220, 0.06, 0.16, 0.88, 0.96),
            "water_deep":    (210, 228, 0.55, 0.75, 0.20, 0.30),
            "water_shallow": (190, 205, 0.50, 0.70, 0.42, 0.55),
            "trunk":   (24, 34, 0.35, 0.50, 0.24, 0.32),
            "canopy":  (115, 145, 0.35, 0.50, 0.28, 0.38),
            "canopy2": (100, 125, 0.32, 0.48, 0.36, 0.46),
            "boulder": (215, 235, 0.05, 0.12, 0.36, 0.48),
            "wall":    (35, 48, 0.20, 0.34, 0.60, 0.72),
            "roof":    (5, 20, 0.40, 0.58, 0.34, 0.44),
            "glow":    (38, 50, 0.85, 1.0, 0.68, 0.78),
            "ink_hue": (205, 225), "kicker_hue": (190, 210),
        },
    },
    "desert_dusk": {
        "label": "Desert Dusk",
        "tagline": "violet dusk over dunes, mesa rock, one dark oasis",
        "mode": "dark_text_bg",
        "terrain": {"height_scale": 0.75, "roughness": 0.8, "water_level": 4,
                    "island_falloff": 1.3, "archipelago": 0.0,
                    "tree_density": 0.45, "rock_density": 1.1, "snowline": 2.0},
        "tree_kind": "cactus",
        "sun_elev": (10, 22), "sun_azim": (95, 165),
        "fog_density": (0.012, 0.018),
        "horizon_glow": 0.5,
        "water_alpha": (0.82, 0.90),
        "bands": {
            "sky_top": (262, 285, 0.42, 0.60, 0.24, 0.34),
            "sky_bot": (18, 34, 0.70, 0.90, 0.58, 0.70),
            "seabed":  (255, 270, 0.20, 0.32, 0.18, 0.26),
            "sand":    (30, 42, 0.48, 0.64, 0.58, 0.70),
            "grass":   (40, 55, 0.35, 0.50, 0.48, 0.58),
            "scrub":   (22, 36, 0.42, 0.56, 0.44, 0.54),
            "forest":  (80, 105, 0.22, 0.36, 0.30, 0.40),
            "rock":    (14, 26, 0.38, 0.54, 0.36, 0.46),
            "peak":    (20, 32, 0.30, 0.44, 0.60, 0.72),
            "water_deep":    (255, 275, 0.40, 0.58, 0.16, 0.24),
            "water_shallow": (275, 300, 0.35, 0.52, 0.34, 0.46),
            "trunk":   (95, 115, 0.30, 0.44, 0.28, 0.36),
            "canopy":  (95, 120, 0.38, 0.52, 0.34, 0.44),
            "canopy2": (85, 110, 0.34, 0.48, 0.42, 0.52),
            "boulder": (16, 28, 0.30, 0.44, 0.30, 0.42),
            "wall":    (32, 44, 0.34, 0.48, 0.56, 0.68),
            "roof":    (355, 372, 0.42, 0.58, 0.30, 0.40),
            "glow":    (35, 48, 0.88, 1.0, 0.66, 0.76),
            "ink_hue": (28, 44), "kicker_hue": (18, 34),
        },
    },
    "archipelago": {
        "label": "Archipelago",
        "tagline": "turquoise sea, scattered green islets, pale tropical sky",
        "mode": "dark_text_bg",
        "terrain": {"height_scale": 0.85, "roughness": 1.1, "water_level": 7,
                    "island_falloff": 1.9, "archipelago": 1.0,
                    "tree_density": 1.2, "rock_density": 0.6, "snowline": 2.0},
        "tree_kind": "palm",
        "sun_elev": (38, 58), "sun_azim": (25, 120),
        "fog_density": (0.007, 0.012),
        "water_alpha": (0.76, 0.84),
        "bands": {
            "sky_top": (200, 218, 0.55, 0.75, 0.52, 0.64),
            "sky_bot": (185, 205, 0.40, 0.60, 0.78, 0.88),
            "seabed":  (180, 195, 0.35, 0.50, 0.30, 0.40),
            "sand":    (44, 56, 0.42, 0.58, 0.74, 0.84),
            "grass":   (100, 135, 0.40, 0.56, 0.40, 0.52),
            "scrub":   (85, 110, 0.36, 0.50, 0.36, 0.46),
            "forest":  (120, 150, 0.38, 0.54, 0.26, 0.36),
            "rock":    (30, 45, 0.12, 0.24, 0.44, 0.56),
            "peak":    (95, 120, 0.20, 0.34, 0.46, 0.58),
            "water_deep":    (205, 222, 0.60, 0.80, 0.26, 0.36),
            "water_shallow": (172, 188, 0.55, 0.75, 0.46, 0.58),
            "trunk":   (28, 38, 0.35, 0.50, 0.32, 0.42),
            "canopy":  (95, 125, 0.45, 0.60, 0.34, 0.44),
            "canopy2": (75, 100, 0.40, 0.56, 0.42, 0.52),
            "boulder": (35, 50, 0.10, 0.20, 0.40, 0.52),
            "wall":    (40, 52, 0.28, 0.42, 0.68, 0.80),
            "roof":    (185, 205, 0.35, 0.50, 0.32, 0.42),
            "glow":    (42, 54, 0.85, 1.0, 0.70, 0.80),
            "ink_hue": (190, 210), "kicker_hue": (172, 192),
        },
    },
    "ashen": {
        "label": "Ashen Reach",
        "tagline": "basalt under an ash sky, ember water glowing in the cracks",
        "mode": "dark_text_bg",
        "terrain": {"height_scale": 1.05, "roughness": 1.25, "water_level": 4,
                    "island_falloff": 1.5, "archipelago": 0.0,
                    "tree_density": 0.35, "rock_density": 1.3, "snowline": 0.85},
        "tree_kind": "spike",
        "sun_elev": (14, 28), "sun_azim": (150, 220),
        "fog_density": (0.011, 0.015),
        "sun_strength": (0.65, 0.85),
        "ambient": (0.34, 0.42),
        "horizon_glow": 0.35,
        "crest_mix": 0.35,
        "water_glow": 1.0,
        "water_alpha": (0.90, 0.96),
        "bands": {
            "sky_top": (250, 270, 0.10, 0.20, 0.16, 0.24),
            "sky_bot": (18, 32, 0.30, 0.46, 0.34, 0.44),
            "seabed":  (12, 22, 0.35, 0.50, 0.14, 0.20),
            "sand":    (24, 34, 0.10, 0.20, 0.36, 0.46),
            "grass":   (32, 48, 0.14, 0.24, 0.30, 0.40),
            "scrub":   (18, 30, 0.12, 0.22, 0.26, 0.36),
            "forest":  (10, 24, 0.10, 0.20, 0.20, 0.30),
            "rock":    (255, 275, 0.04, 0.10, 0.24, 0.34),
            "peak":    (255, 275, 0.03, 0.08, 0.44, 0.56),
            "water_deep":    (8, 18, 0.85, 1.0, 0.30, 0.40),
            "water_shallow": (26, 40, 0.90, 1.0, 0.50, 0.60),
            "trunk":   (255, 275, 0.04, 0.10, 0.14, 0.20),
            "canopy":  (250, 270, 0.04, 0.10, 0.18, 0.26),
            "canopy2": (10, 22, 0.30, 0.44, 0.22, 0.30),
            "boulder": (250, 270, 0.04, 0.10, 0.20, 0.30),
            "wall":    (250, 270, 0.05, 0.12, 0.30, 0.40),
            "roof":    (8, 20, 0.40, 0.55, 0.24, 0.32),
            "glow":    (24, 36, 0.95, 1.0, 0.58, 0.68),
            "ink_hue": (25, 40), "kicker_hue": (18, 32),
        },
    },
}


def theme_names() -> list[str]:
    return list(THEMES)
