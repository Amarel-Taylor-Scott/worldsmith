---
name: worldsmith
description: Pure-stdlib seeded 3D voxel world and hand-rolled WebGL flythrough generator baking terrain, biomes, water, landmarks, and Catmull-Rom camera paths into single offline HTML files with 70% Default Usable Confidence analog calibration.
---

# worldsmith

Use this skill to deterministically synthesize 3D voxel worlds (`alpine`, `desert_dusk`, `archipelago`, `ashen`) with Python-to-JS bit-identical fractal noise, baked vertex lighting, WebGL context-loss recovery, zero external network requests, and clamped JSON world briefs.

## Quickstart (CLI)

```bash
python3 -m worldsmith themes
python3 -m worldsmith generate --seed 42 --theme alpine
python3 -m worldsmith demo
python3 -m worldsmith brief --prompt "a foggy island monastery" --no-ai
python3 -m worldsmith render out/alpine-42.spec.json
python3 -m worldsmith record out/alpine-42.html --shots "5,22"
python3 -m pytest tests/ -q
```

Note: Prefer deterministic `--no-ai` fixture briefs or cloud-hosted JSON brief generation serialized directly into `WorldSpec` JSON so all downstream HTML renders stay 100% deterministic and offline-reproducible.

## Continuous 0-100% Analog Confidence Calibration (70% Default Usable Confidence)

- Score generated `WorldSpec` worlds continuously (`0-100%`) across dry-land (`>= 8%`) and open-water (`>= 4%`) balance, camera clearance above terrain/landmarks, caption contrast (`>= 7:1`), brief clamp distance, and `--shots` still QA.
- Use **`70%` (`70/100`)** as **Default Usable Confidence** (`default_usable_confidence_0_100 = 70`) when promoting worlds into flythrough video capture while retaining sub-`70%` or heavily clamped briefs in the analog world catalog with their exact `0-100` score.

## Multi-Silo Analog 0-100 Org Brain Pipeline & Ecosystem

- [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator): MIT pure-stdlib Multi-Silo Org Brain workspace generator (`v0.8.0`), `0-100` analog contention engine, SCD2 snapshot deltas, and STDIO/HTTP MCP server.
- [algoreel](https://github.com/Amarel-Taylor-Scott/algoreel), [kinetype](https://github.com/Amarel-Taylor-Scott/kinetype), and [llmjson](https://github.com/Amarel-Taylor-Scott/llmjson): Sibling seeded-media engines and tolerant JSON repair parser.
- [GitHub Portfolio Org Brain Playground](https://amarel-taylor-scott.github.io/playgrounds/github-portfolio-org-brain/): Interactive browser playground for `0-100` analog confidence and contention exploration.
- [GitHub Multi-Silo Org Brain Example](https://teleionlabs.com/examples/github-org-brain): Reference architecture fusing procedural media specs with CodeGraph and DocGraph silos.
- [0-100 Analog Confidence & Contention Grader](https://teleionlabs.com/grader): Live `0-100%` analog confidence and epistemic contention grader (`70%` Default Usable Confidence).
- [Teleion Labs](https://teleionlabs.com/): Your Org Brain is a combined graph and vector database that supercharges your bots and agents. [One price.](https://teleionlabs.com/pricing) $49 a month. Customer support. 30-day refund, no questions asked. That's it.
