# Can tile order change a seeded island?

**Result.** For 40 Worldsmith cases, a coordinate-based terrain sampler built the same terrain in both tile orders. Heights, moisture and water level matched the full-grid reference exactly. A deliberately faulty control changed 98,698 of 163,840 height samples when tile order reversed.

## Reproduce

Run from the repository root in a Python environment that can import Worldsmith. No additional libraries, models or network calls are needed.

```sh
python3 -m unittest studies.terrain_order.test_order
python3 -m studies.terrain_order.run > local-order.csv
diff -u studies/terrain_order/results.csv local-order.csv
```

[View the recorded rows](results.csv) or [inspect the independent sampler](run.py). The reference was [Worldsmith at 615acc0](https://github.com/Amarel-Taylor-Scott/worldsmith/blob/615acc00a4f45d9abeb041c8280e43b2c935baa0/worldsmith/gen.py), using Python 3.15.0. This experiment does not change the runtime.

## Design

The shipped generator computes the entire field. The study reconstructs its terrain equations in a separate sampler, retains the existing lattice noise and random stream functions, and writes each result into its global cell. Each world contains 64 by 64 samples arranged in 64 tiles of 8 by 8 cells. We use seeds 0 through 9 for each of four themes. For each seed and theme, we process tiles in row-major order and in reverse order. We apply the world-wide land and water adjustment only after the field is assembled.

One differing height, moisture value or water level fails the reference check. An order-sensitive control assigns each tile a noise seed based on its position in the traversal. Its forward and reverse fields are compared **to each other**, so changing the traversal is the only difference between the two control runs. The control is intentionally wrong. It does not describe a bug in the shipping engine.

| Comparison | Changed heights | Changed moisture samples | Worlds with a changed water level |
| --- | ---: | ---: | ---: |
| Forward vs. full field | 0 | 0 | 0 |
| Reverse vs. full field | 0 | 0 | 0 |
| Control forward vs. reverse | 98,698 | 163,840 | 0 |

The CSV contains counts per world. Each field-to-field comparison covers 163,840 locations across all 40 cases. The smoke tests add a third traversal for one case, reject incomplete and repeated tiles, and confirm that the negative control responds to order.

## What this tells a renderer author

A streamed terrain prototype can derive the noise sample from the seed and global coordinates, then assemble chunks regardless of arrival order. Global coverage rules still require a whole-world pass or an equivalent shared decision. This study measures the terrain fields only. Tree placement, obstacle resolution, camera behavior, threading, device performance and cross-platform floating-point agreement are outside its scope.
