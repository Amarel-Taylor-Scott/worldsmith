"""Fast smoke tests for the experimental tile assembler."""
import unittest

from worldsmith.gen import build_terrain
from worldsmith.prng import Rng
from worldsmith.themes import THEMES
from .run import ORDER, SIZE, differences, stitch


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.params = THEMES['alpine']['terrain']

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            stitch(0, self.params, ORDER[:-1])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, 'more than once'):
            stitch(0, self.params, [ORDER[0], ORDER[0]])

    def test_scrambled(self):
        permutation = ORDER[1::2] + ORDER[::2]
        baseline = build_terrain(Rng(0).sub('world'), SIZE, self.params)
        self.assertEqual(differences(baseline, stitch(0, self.params, permutation)), (0, 0, 0))

    def test_control(self):
        forward = stitch(0, self.params, ORDER, by_position=True)
        backward = stitch(0, self.params, reversed(ORDER), by_position=True)
        self.assertGreater(differences(forward, backward)[0], 0)


if __name__ == '__main__':
    unittest.main()
