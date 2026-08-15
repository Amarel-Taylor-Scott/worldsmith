# CLAUDE.md — agent notes for worldsmith

Purpose: seeded 3D voxel worlds (terrain/biomes/features/landmarks + sampled
camera flythrough) → ONE self-contained WebGL HTML → video via the bundled
recorder. Sibling of `../statreel`, `../physicsreel`, `../slidesmith`,
`../web_animation` (same harness contract and recording technique).

## Hard conventions

- **Nothing random happens in JS per frame.** Python generates the world at
  build time and ships arrays; the engine uploads once and interpolates.
  Every frame is a pure function of t — moving generation into JS breaks
  exact seeking and deterministic recording.
- The lattice noise is ONE function written twice: `noise.py` and
  `engine.js :: hash2/vnoise2/fbm2`. `tests/test_noise.py` runs the JS under
  node and requires EXACT float64 equality. Any change must land on both
  sides in the same operation order.
- Combine hash coordinates by ADDITION, not xor — the xor form collided on
  the (a,−a)/(−a,a) antidiagonal (the spread test caught it once already).
- Everything visible renders into the single WebGL canvas (captions are
  canvas textures) — canvas-only capture must see the full frame. DOM is
  boot/HUD chrome only, hidden by `?hud=0`.
- Fog distance is computed PER FRAGMENT from world position. Interpolating
  distance per-vertex across the huge ocean-floor quad painted a hard fog
  seam at the world edge — that bug shipped once; don't reintroduce it.
- The camera clearance pass checks terrain AND feature tops
  (`gen._ground_max(tops=...)`) — cameras must never fly through a canopy or
  the tower. `tests/test_camera.py` pins it.
- Palettes keep their floors (`tests/test_palette.py`, 200 seeds/theme):
  caption ink ≥ 7:1, kicker ≥ 4.5:1, waterline vs sand ≥ 1.45 and vs rock
  ≥ 1.30 — pushed JOINTLY (sequential pushes undid each other on a real seed).
- Output HTML makes ZERO external requests (system fonts only) and escapes
  `<` in the embedded spec JSON.
- Python core is stdlib-only. Only `record.py` imports playwright (lazily).
  `_vendor/llmjson` is a frozen copy — port fixes from upstream, don't fork.
- Brief clamps are the documented contract (`spec.BRIEF_CLAMPS`); tests
  monkeypatch the transport to explode, so no test may touch the network.

## Environment facts (this host)

- Playwright lives in `/home/username/code_projects/repos/image_gen_v1/.venv` and
  drives system `google-chrome`; headless WebGL needs
  `--enable-unsafe-swiftshader` (record.py passes it).
- **WebGL contexts get lost under this host's memory pressure** — the engine
  rebuilds on `webglcontextrestored`; QA scripts should retry a seek after
  ~700 ms when `gl.isContextLost()`.
- No mp4-capable ffmpeg here: recording is webm-only (`--mode av`) until one
  is installed; frames mode keeps frames + prints the assemble command.
- One Chrome at a time — host RAM is tight. QA stills and recording are serial.

## Verifying work (always, before declaring a change done)

```bash
python3 -m pytest tests/ -q          # 160 tests, all must pass
node --check worldsmith/engine.js
python3 -m worldsmith demo --seed 7 --out out/demo
PY=/home/username/code_projects/repos/image_gen_v1/.venv/bin/python
$PY worldsmith/record.py out/demo/alpine-7.html --shots "2,15,28" --size 960x540
```

Then LOOK at the shots — console clean ≠ looks right. Check: terrain relief
reads, the waterline is a line, trees/landmarks present and grounded, camera
above the canopy, captions legible over the sky, no black frame, no fog seam
at the world edge, and the world edge invisible under water.
