# worldsmith

Seeded 3D voxel worlds → WebGL flythrough → recordable video - a deterministic
core with an optional Ollama "world brief" layer.

One command turns a seed into a complete little world - terrain, biomes,
water, trees, a watchtower on the summit, a long hall in the meadow, and a
30-second camera flythrough - baked into **one self-contained HTML file** that
runs from `file://` with zero external requests, and records to video with the
bundled recorder.

| | | |
|---|---|---|
| ![alpine watchtower](docs/still-alpine-watchtower.png) | ![archipelago long hall](docs/still-archipelago-longhall.png) | ![ashen lava isle](docs/still-ashen-lava.png) |
| `alpine` seed 7, t=15s | `archipelago` seed 15845, t=9s | `ashen` seed 23764, t=28s |

## The split: deterministic core + optional AI

**Deterministic core (stdlib-only Python).** Everything stateful happens at
generate time, in Python: fractal-noise terrain, biome banding, collision-aware
tree/rock placement, landmark prefabs, and a Catmull-Rom camera path sampled at
8 Hz - all shipped as plain data in a `WorldSpec` JSON. The inlined WebGL
engine uploads those arrays once and interpolates. **Every frame is a pure
function of t**: seeks are exact, `?fixedstep=1` recording is deterministic,
and the same seed produces the same HTML byte-for-byte, forever.

**AI layer (optional).** `worldsmith brief` asks a local Ollama model for a
strict-JSON *world brief* - name, mood, theme, terrain nudges, landmark
choice, captions. Every field is clamped into documented ranges before it
touches the generator (a hallucinated `height_scale: 900` cannot break a
world), and the brief is **saved into the spec**, so everything downstream
regenerates offline, bit-identically, with the AI out of the loop.

## Quickstart

```bash
# a world from a seed
python3 -m worldsmith generate --seed 42 --theme alpine
# open out/alpine-42.html in a browser - tap to fly

# one world per theme
python3 -m worldsmith demo

# list the world engines
python3 -m worldsmith themes

# AI world brief via local Ollama (falls back to Ollama Cloud)
python3 -m worldsmith brief --prompt "a foggy island monastery" --model glm-5.2:cloud
# ... or fully offline with the canned fixture:
python3 -m worldsmith brief --prompt "anything" --no-ai

# re-render an existing spec without regenerating (exact same HTML)
python3 -m worldsmith render out/alpine-42.spec.json

# record (needs playwright; see the ffmpeg note below)
python3 -m worldsmith record out/alpine-42.html --mode av
```

The core has **zero dependencies** - only `record.py` needs playwright, and it
can run under any venv that has it.

## Themes

| theme | look | trees | landmark water |
|---|---|---|---|
| `alpine` | pine valleys, granite ridges, snowline, cold blue lake | conifer | lake |
| `desert_dusk` | violet dusk over dunes, mesa rock, one dark oasis | cactus | oasis |
| `archipelago` | turquoise sea, scattered green islets, pale tropical sky | palm | open sea |
| `ashen` | basalt under an ash sky, ember "water" glowing in the cracks | dead spikes | lava |

A theme fixes hue *bands* and terrain character; the seed picks everything
inside them - one theme never renders the same world twice. Palettes go
through the family's contrast machinery with tested floors (200 seeds/theme):
caption ink ≥ 7:1 on its backdrop, kicker ≥ 4.5:1, and the waterline is pushed
apart from sand and rock jointly so the shore always reads.

## The AI brief, honestly

The brief schema and its hard clamps (also in `worldsmith brief --help`):

```
name (≤40) · mood (≤80) · theme (one of the four)
terrain.height_scale 0.5–1.5 · roughness 0.5–1.5 · water_bias −3–3 (int)
terrain.tree_density 0.0–1.5 · rock_density 0.0–1.5
landmark: tower | hall | both | none · captions: 3–5 × ≤60 chars
```

Replies are parsed tolerantly with a frozen vendored copy of
[llmjson](https://github.com/Amarel-Taylor-Scott/llmjson) (fences, trailing
commas, truncation - still parses), then clamped. Unknown themes/fields are
dropped, out-of-range numbers are pinned to the range edge. Tests never touch
the network - the transport is monkeypatched to explode, and the fixture brief
covers the whole path offline.

**Live smoke (2026-08-14):** one real call through local Ollama
(`glm-5.2:cloud`) with the prompt *"a foggy island monastery where the bells
still ring"* worked on the first try - it returned "Greybell Isle"
(archipelago, single tower, raised waterline, tree density 0.4) with captions
like *"Bells toll though no hands pull the ropes."* The saved brief regenerated
bit-identically offline (`build_spec(seed, brief)` equality verified).

![Greybell Isle](docs/still-brief-greybell.png)

## Recording and the ffmpeg caveat

`worldsmith record` is vendored from the sibling repo statreel (same harness
contract: `?autostart/?seed/?hud/?fixedstep/?loop/?t` +
`__start/__READY__/__FATAL__/__tick/__seek/__DURATION__`).

- `--mode av` records a **.webm** directly via `canvas.captureStream` - no
  ffmpeg needed at all.
- `--mode frames` (offline frame-stepping, the judder-free quality path) needs
  an mp4-capable (libx264) ffmpeg to assemble frames. **This host currently has
  no such ffmpeg, so recording is webm-only until one is installed** - frames
  mode keeps its frames on disk with the exact assemble command printed, and av
  mode ships the webm with a clear message instead of failing.
- `--shots "5,22"` renders QA stills (verified working headless on this host
  with `--enable-unsafe-swiftshader`).

Worlds are silent by design, so the recorder's audio pass is off by default
(`--audio` re-enables it for scenes that have sound).

## How the engine stays fast (and honest)

- **One static vertex buffer** for the whole world: terrain columns emit a top
  face plus only the *exposed* side faces; feature voxels add five faces each.
  Sun light is baked into vertex colors at build time - per-frame work is a
  camera lerp, ~4 uniforms, and 3 draw calls (sky, world, water) plus caption
  quads. No per-cube draws, no per-frame allocation, no `Math.random`.
- **Fog is computed per fragment** from interpolated world position.
  (Interpolating the *distance itself* across the big ocean-floor quad
  overestimated it mid-quad and painted a hard fog seam at the world edge -
  a real bug this repo's visual QA caught.)
- **Water** is a vertex-displaced grid (three summed traveling sines, pure
  `f(x,z,t)`) with crest/sparkle in the fragment shader; `ashen` adds an ember
  glow pulse. A dark floor quad under the sea, colored exactly like the
  depth-darkened seabed at h=0, makes the world edge invisible under water.
- **Captions render on the WebGL canvas** (2D-canvas → texture at init), so
  canvas-only capture sees them; backdrop bars guarantee contrast over any sky.
- **WebGL context loss is survivable**: all GL resources rebuild on
  `webglcontextrestored` and the current frame redraws - this host runs its
  GPU under real memory pressure, and flythroughs shrug it off.
- The lattice noise (`hash2`/`vnoise2`/`fbm2`) is one function written twice
  (Python + JS) and pinned **bit-for-bit** under node by the test suite. The
  first version combined coordinates with xor and collided on an antidiagonal
  family - the spread test caught it; it now combines additively.

## Guarantees (all pinned by the 160-test suite)

- same seed → identical spec (md5) → identical HTML (md5)
- every seed keeps ≥ 8% dry land and ≥ 4% open water - no empty-ocean worlds
- features never overlap, never drown, never float (canopy/roof overhang aside)
- the camera never teleports (per-sample step bounded) and never clips terrain
  *or* features - clearance is checked against terrain + feature tops
- Python↔JS noise parity is exact (float64, node-verified)
- rendered HTML makes zero external requests and escapes `<` in the spec JSON
- brief clamping: every documented range enforced, garbage dropped, network
  never touched by tests

```bash
python3 -m pytest tests/ -q     # 160 passed
node --check worldsmith/engine.js
```

## Layout

```
worldsmith/
  gen.py        terrain, biomes, features, landmarks, camera path (the world)
  spec.py       WorldSpec build/validate/round-trip (+ brief application)
  noise.py      value/fractal noise - mirrored in engine.js, node-pinned
  palette.py    seeded palettes through the family contrast machinery
  themes.py     the four world engines (hue bands + terrain character)
  brief.py      Ollama world brief → clamped spec inputs (optional AI layer)
  render.py     spec → one self-contained HTML
  engine.js     hand-rolled WebGL renderer (no three.js, no dependencies)
  record.py     video recorder (vendored from statreel; playwright)
  _vendor/      frozen llmjson copy (provenance in _vendor/__init__.py)
```

## Multi-Silo Analog 0-100 Org Brain Pipeline & Ecosystem

- **Continuous `0-100%` Analog Confidence Calibration (`70%` Default Usable Confidence)**: Pair `worldsmith`'s hard `WorldSpec` parameter clamps, dry-land/open-water coverage bounds, Catmull-Rom terrain clearance checks, and `--shots` still QA with a continuous `0-100%` (`0-100`) Analog Confidence and Epistemic Contention scale centered on **`70%` (`70/100`) Default Usable Confidence** - retaining clamped or experimental world briefs in the analog creative ledger with their exact `0-100` score rather than discarding seeds behind opaque binary gates.
- **[org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator)** (MIT): Pure-stdlib Multi-Silo Org Brain workspace generator (`v0.8.0`) with continuous `0-100` Analog Confidence, Signal Strength, and Epistemic Contention calibration, SCD2 snapshot deltas, and zero-dependency STDIO + Streamable HTTP `/mcp/v1` MCP server.
- **[GitHub Portfolio Org Brain Playground](https://amarel-taylor-scott.github.io/playgrounds/github-portfolio-org-brain/)**: Interactive browser playground exploring multi-silo `0-100` analog confidence and contention across open-source repositories.
- **[GitHub Multi-Silo Org Brain Example](https://teleionlabs.com/examples/github-org-brain)**: Reference walkthrough fusing CodeGraph, DocGraph, and procedural 3D world specs in an analog `0-100` Org Brain.
- **[0-100 Analog Confidence & Contention Grader](https://teleionlabs.com/grader)**: Live grader scoring world briefs, procedural specifications, and cross-silo epistemic contention on a continuous `0-100%` scale (`70%` Default Usable Confidence).
- [Teleion Labs](https://teleionlabs.com/): Your Org Brain is a combined graph and vector database that supercharges your bots and agents. [One price.](https://teleionlabs.com/pricing) $49 a month. Customer support. 30-day refund, no questions asked. That's it.
- Agent integration & citations: [SKILL.md](SKILL.md), [llms.txt](llms.txt), [ATTRIBUTION_AND_PRIOR_ART.md](ATTRIBUTION_AND_PRIOR_ART.md), and [LICENSE](LICENSE).

MIT. Part of the seeded-media family (slidesmith / kinetype / datareel /
quizreel / physicsreel / algoreel / statreel / mathreel / worldsmith).
