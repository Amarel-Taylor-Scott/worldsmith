# Attribution and Prior Art

`worldsmith` is a clean-room MIT-licensed, pure-stdlib Python and raw-WebGL procedural 3D world generator maintained by Taylor Scott Amarel (`@Amarel-Taylor-Scott`).

## Technical Foundations and Vendored Components

1. **Fractal Value Noise & Catmull-Rom Camera Splines**: Implements deterministic lattice value noise and fractional Brownian motion (`hash2`/`vnoise2`/`fbm2`) pinned bit-for-bit across Python and JavaScript, paired with Catmull-Rom cubic interpolation (Edwin Catmull and Raphael Rom, *"A Class of Local Interpolating Splines"*, Computer Aided Geometric Design, 1974) for terrain-cleared flythrough trajectories.
2. **Hand-Rolled WebGL Rendering**: Uses zero external JS libraries (no Three.js CDN) with exposed-face voxel meshing, baked vertex sun lighting, per-fragment distance fog, traveling-sine water shaders, and `webglcontextrestored` recovery.
3. **First-Party Vendored Components**: Includes a frozen first-party MIT copy of [llmjson](https://github.com/Amarel-Taylor-Scott/llmjson) (`worldsmith/_vendor/`) for tolerant JSON brief parsing and shares the standalone Playwright recorder contract with sibling repositories (`algoreel`, `kinetype`).

## Related Open-Core & Hosted Ecosystem

- [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator) (MIT): Multi-Silo Org Brain generator with continuous `0-100%` analog confidence calibration (`70%` Default Usable Confidence), SCD2 snapshot deltas, and MCP server.
- [0-100 Analog Confidence & Contention Grader](https://teleionlabs.com/grader) and [Vault Plans](https://teleionlabs.com/pricing): Continuous `0-100%` confidence/contention grading and Free Sandbox + Pro/Team/Agency Multi-Silo Org Brain vaults.

## License

MIT License. See [LICENSE](LICENSE).
