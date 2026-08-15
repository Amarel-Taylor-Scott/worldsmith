"""The lattice noise is ONE function written twice (noise.py / engine.js).

The heightmap ships in the spec, but the engine still derives per-column color
jitter from this noise — if the two copies drift, the same seed renders two
different worlds. This extracts the JS functions and runs them under node
against the Python reference over a grid that includes negative and fractional
coordinates. Exact float64 equality is required: both sides perform the same
operations in the same order.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from worldsmith.noise import fbm2, hash2, value_noise2

ENGINE = Path(__file__).parent.parent / "worldsmith" / "engine.js"

DRIVER = r"""
const input = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const out = { hash: [], vnoise: [], fbm: [] };
for (const [ix, iz, seed] of input.hash) out.hash.push(hash2(ix, iz, seed));
for (const [x, z, seed] of input.vnoise) out.vnoise.push(vnoise2(x, z, seed));
for (const [x, z, seed, oct] of input.fbm) out.fbm.push(fbm2(x, z, seed, oct, 2.0, 0.5));
console.log(JSON.stringify(out));
"""


def _extract(name: str) -> str:
    src = ENGINE.read_text(encoding="utf-8")
    start = src.index(f"function {name}(")
    depth, i = 0, start
    while True:
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[start:i + 1]
        i += 1


HASH_JOBS = [(ix, iz, seed)
             for ix in (-7, -1, 0, 1, 13, 4096, -4096)
             for iz in (-3, 0, 2, 999)
             for seed in (0, 42, 0xDEADBEEF, 4294967295)]
VN_JOBS = [(x, z, seed)
           for x in (-2.75, -0.5, 0.0, 0.25, 3.9, 17.001)
           for z in (-1.25, 0.0, 2.5, 9.75)
           for seed in (7, 123456789)]
FBM_JOBS = [(x, z, seed, octaves)
            for x in (-1.3, 0.0, 2.7, 11.11)
            for z in (0.6, 5.4)
            for seed in (42, 987654321)
            for octaves in (1, 3, 5)]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_noise_matches_python_exactly(tmp_path):
    script = tmp_path / "driver.js"
    script.write_text(
        _extract("hash2") + "\n" + _extract("vnoise2") + "\n" + _extract("fbm2")
        + "\n" + DRIVER, encoding="utf-8")
    payload = tmp_path / "jobs.json"
    payload.write_text(json.dumps(
        {"hash": HASH_JOBS, "vnoise": VN_JOBS, "fbm": FBM_JOBS}), encoding="utf-8")
    proc = subprocess.run(["node", str(script), str(payload)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    got = json.loads(proc.stdout)

    for (ix, iz, seed), js in zip(HASH_JOBS, got["hash"]):
        assert js == hash2(ix, iz, seed), f"hash2({ix},{iz},{seed})"
    for (x, z, seed), js in zip(VN_JOBS, got["vnoise"]):
        assert js == value_noise2(x, z, seed), f"vnoise2({x},{z},{seed})"
    for (x, z, seed, octaves), js in zip(FBM_JOBS, got["fbm"]):
        assert js == fbm2(x, z, seed, octaves, 2.0, 0.5), f"fbm2({x},{z},{seed},{octaves})"


def test_hash2_range_and_determinism():
    vals = [hash2(ix, iz, 42) for ix in range(-20, 20) for iz in range(-20, 20)]
    assert all(0.0 <= v < 1.0 for v in vals)
    assert hash2(3, 5, 42) == hash2(3, 5, 42)
    assert hash2(3, 5, 42) != hash2(5, 3, 42)
    # decent spread — a broken hash collapses to few values
    assert len({round(v, 6) for v in vals}) > len(vals) * 0.98


def test_value_noise_is_smooth():
    seed = 99
    prev = value_noise2(0.0, 0.5, seed)
    for i in range(1, 200):
        cur = value_noise2(i * 0.02, 0.5, seed)
        assert abs(cur - prev) < 0.08, "value noise jumped — not interpolating"
        prev = cur


def test_value_noise_hits_lattice_values():
    seed = 7
    assert value_noise2(4.0, 9.0, seed) == hash2(4, 9, seed)
    assert value_noise2(-3.0, 2.0, seed) == hash2(-3, 2, seed)


def test_fbm_range_and_octave_detail():
    seed = 4242
    # step small enough that the high octaves actually resolve (0.03 * 2^4 < 0.5)
    vals1 = [fbm2(x * 0.03, 7.7, seed, 1) for x in range(400)]
    vals5 = [fbm2(x * 0.03, 7.7, seed, 5) for x in range(400)]
    assert all(0.0 <= v < 1.0 for v in vals1 + vals5)

    def roughness(vs):
        return sum(abs(b - a) for a, b in zip(vs, vs[1:]))

    # more octaves → measurably more high-frequency detail on the same path
    # (empirically ~1.2x with smoothstep value noise at gain 0.5)
    assert roughness(vals5) > roughness(vals1) * 1.1


def test_fbm_seed_sensitivity():
    a = [fbm2(x * 0.1, 3.3, 1, 4) for x in range(50)]
    b = [fbm2(x * 0.1, 3.3, 2, 4) for x in range(50)]
    assert a != b
