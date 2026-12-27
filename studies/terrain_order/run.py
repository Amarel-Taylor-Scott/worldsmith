"""Check a chunked interpretation of the terrain equations against build_terrain.

Run at the root of a Worldsmith checkout with python3 -m studies.terrain_order.run.
No changes are made to the generator or to its input data.
"""
import csv
import math
import sys
from itertools import product

from worldsmith.gen import H_MAX, MIN_LAND, MIN_WATER, build_terrain
from worldsmith.noise import fbm2
from worldsmith.prng import Rng
from worldsmith.themes import THEMES

SIZE = 64
SIDE = 8
ORDER = tuple(product(range(0, SIZE, SIDE), repeat=2))


def limit(lo, x, hi):
    return min(hi, max(lo, x))


def chunk(start, world, config):
    """Build a tile of globally addressed cells, before the coverage adjustment."""
    topo, moisture, islands = (world.sub(s).seed for s in ('height', 'moisture', 'islands'))
    freq = 3.1 * config['roughness'] ** 0.35
    gain = limit(0.32, 0.5 * config['roughness'], 0.62)
    scale = limit(0.35, config['height_scale'], 1.6)
    mix = config['archipelago']
    z0, x0 = start
    for z in range(z0, z0 + SIDE):
        for x in range(x0, x0 + SIDE):
            u, v = x / SIZE * freq, z / SIZE * freq
            radius = math.sqrt((2*x/SIZE - 1)**2 + (2*z/SIZE - 1)**2)
            fade = limit(0, 1 - radius ** config['island_falloff'], 1)
            if mix:
                m = fbm2(u*0.9 + 53.7, v*0.9 + 11.3, islands, 3, 2.0, 0.5)
                a = limit(0, (m - 0.42)/(0.60 - 0.42), 1)
                factor = 0.30 + 0.70 * (a*a*(3 - 2*a))
                fade *= 1 - mix + mix*factor
            raw = fbm2(u, v, topo, 5, 2.0, gain) ** 1.35
            h = limit(0, round(raw * fade * scale * (H_MAX - 1) * 1.35), H_MAX)
            wet = fbm2(u*1.4 + 17.9, v*1.4 + 71.2, moisture, 4, 2.0, 0.5)
            yield z * SIZE + x, h, wet


def stitch(seed, params, order, by_position=False):
    world = Rng(seed).sub('world')
    n = SIZE * SIZE
    heights, moist = [None]*n, [None]*n
    for i, origin in enumerate(order):
        # Negative control deliberately varies the sampler's seed by arrival index.
        generator = world.sub(str(i)) if by_position else world
        for index, h, m in chunk(origin, generator, params):
            if heights[index] is not None:
                raise ValueError('A cell was written more than once')
            heights[index], moist[index] = h, m
    if None in heights:
        raise ValueError('Incomplete coverage')
    water = limit(2, params['water_level'], 10)
    # The threshold belongs to the entire world, not to an individual tile.
    for _ in range(H_MAX):
        if sum(h > water for h in heights) >= MIN_LAND*n:
            break
        heights = [min(H_MAX, h+1) for h in heights]
    for _ in range(8):
        if sum(h < water for h in heights) >= MIN_WATER*n:
            break
        water += 1
    return dict(heights=heights, moisture=moist, water_level=limit(2, water, 12))


def differences(left, right):
    return tuple(sum(x != y for x,y in zip(left[key], right[key]))
                 for key in ('heights', 'moisture')) + (int(left['water_level'] != right['water_level']),)


def run(out):
    table = csv.writer(out, lineterminator='\n')
    table.writerow(('theme', 'seed', 'forward_height', 'forward_moisture', 'forward_water',
                    'reverse_height', 'reverse_moisture', 'reverse_water',
                    'control_height', 'control_moisture', 'control_water'))
    for name, theme in THEMES.items():
        params = theme['terrain']
        for seed in range(10):
            ref = build_terrain(Rng(seed).sub('world'), SIZE, params)
            forward = differences(ref, stitch(seed, params, ORDER))
            backward = differences(ref, stitch(seed, params, reversed(ORDER)))
            control = differences(stitch(seed, params, ORDER, True),
                                  stitch(seed, params, reversed(ORDER), True))
            table.writerow((name, seed, *forward, *backward, *control))
            if any(forward + backward) or control[0] == 0 or control[1] == 0:
                raise ValueError(f'Unexpected result for {name} seed {seed}')


if __name__ == '__main__':
    run(sys.stdout)
