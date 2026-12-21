# Attribution and Prior Art

`worldsmith` is an MIT-licensed, pure-stdlib Python and raw-WebGL procedural 3D world generator maintained by Taylor Scott Amarel (`@Amarel-Taylor-Scott`).

## Technical Foundations and Vendored Components

- **Fractal Value Noise and Catmull-Rom Splines**: Implements deterministic lattice noise (`hash2`/`vnoise2`/`fbm2`) pinned bit-for-bit across Python and JavaScript plus smooth Catmull-Rom flythrough camera paths with terrain and feature clearance checks.
- **Hand-Rolled WebGL Rendering**: Uses zero external JS libraries (no Three.js CDN) with baked vertex lighting, per-fragment fog, sine-wave water shaders, and `webglcontextrestored` recovery.
- **Vendored Components**: Includes a frozen copy of [llmjson](https://github.com/Amarel-Taylor-Scott/llmjson) (`worldsmith/_vendor/`) for tolerant JSON brief parsing and the standalone Playwright recorder contract shared across the seeded-media family (`algoreel`, `kinetype`, `statreel`, `slidesmith`).

## Ecosystem Links

- Local Multi-Silo Org Brain generator (`v0.8.0`): [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator)
- Free Teleion Labs Multi-Silo Org Brain and 0-100 Org Grader: [teleionlabs.com](https://teleionlabs.com/) | [app.teleionlabs.com/grader](https://app.teleionlabs.com/grader)

## License

MIT License. See [LICENSE](LICENSE).
