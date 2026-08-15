"""Seeded value/fractal noise — ONE function written twice (here and engine.js).

Python is the authority: the heightmap and moisture field are generated here at
generate time and shipped in the spec. The engine re-uses the same lattice hash
only for per-column color jitter and water sparkle, so the picture stays a pure
function of (seed, t). tests/test_noise.py extracts the JS functions and runs
them under node against these — every operation below is written in the exact
order the JS performs it, on float64, so parity is exact.
"""

from __future__ import annotations

import math

_M = 0xFFFFFFFF


def hash2(ix: int, iz: int, seed: int) -> float:
    """Integer lattice → [0,1). Mirrors engine.js :: hash2 (Math.imul + >>>).

    The three terms combine by ADDITION, not xor — the xor form collided on
    the (a,-a)/(-a,a) antidiagonal family (caught by test_noise's spread
    check), addition breaks that symmetry before the avalanche rounds.
    """
    h = ((ix * 0x27D4EB2D) + (iz * 0x165667B1) + (seed * 0x9E3779B9)) & _M
    h ^= h >> 15
    h = (h * 0x2C1B3C6D) & _M
    h ^= h >> 12
    h = (h * 0x297A2D39) & _M
    h ^= h >> 15
    return h / 4294967296


def _smooth(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def _floor(v: float) -> int:
    return math.floor(v)


def value_noise2(x: float, z: float, seed: int) -> float:
    """Smoothly interpolated lattice noise in [0,1). Mirrors engine.js :: vnoise2."""
    x0 = _floor(x)
    z0 = _floor(z)
    fx = x - x0
    fz = z - z0
    ux = _smooth(fx)
    uz = _smooth(fz)
    a = hash2(x0, z0, seed)
    b = hash2(x0 + 1, z0, seed)
    c = hash2(x0, z0 + 1, seed)
    d = hash2(x0 + 1, z0 + 1, seed)
    top = a + (b - a) * ux
    bot = c + (d - c) * ux
    return top + (bot - top) * uz


def fbm2(x: float, z: float, seed: int, octaves: int = 4,
         lacunarity: float = 2.0, gain: float = 0.5) -> float:
    """Fractal sum of value noise, normalized to [0,1). Mirrors engine.js :: fbm2."""
    amp = 1.0
    freq = 1.0
    total = 0.0
    norm = 0.0
    for o in range(octaves):
        total += value_noise2(x * freq, z * freq, seed + o * 1013) * amp
        norm += amp
        amp *= gain
        freq *= lacunarity
    return total / norm
