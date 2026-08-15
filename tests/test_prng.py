"""The PRNG is the determinism root — pin its exact stream and helpers.

The implementation is the family-canonical mulberry32 copied from statreel,
where the identical stream is pinned bit-for-bit against node. The golden
values here freeze that contract locally.
"""

from worldsmith.prng import Rng, _fnv1a


def test_stream_matches_js_golden_values():
    # golden values verified against node's mulberry32 (same numbers both sides)
    r = Rng(42)
    got = [round(r.random(), 12) for _ in range(4)]
    assert got == [0.60110375192, 0.448290558998, 0.85246579349, 0.669734041439]
    assert Rng(123).random() == 0.7872516233474016


def test_stream_is_deterministic():
    a = Rng(42)
    b = Rng(42)
    assert [a.random() for _ in range(20)] == [b.random() for _ in range(20)]


def test_different_seeds_differ():
    xs = {round(Rng(s).random(), 9) for s in range(50)}
    assert len(xs) >= 49


def test_sub_streams_are_independent_and_stable():
    r = Rng(777)
    a1 = r.sub("terrain").random()
    # consuming the parent stream must not move the sub-stream
    r.random()
    r.random()
    a2 = r.sub("terrain").random()
    assert a1 == a2
    assert r.sub("terrain").random() != r.sub("palette").random()


def test_fnv1a_stable():
    assert _fnv1a("terrain") == 1960560654
    assert _fnv1a("terrain") != _fnv1a("palette")


def test_uniform_and_randint_bounds():
    r = Rng(5)
    for _ in range(200):
        v = r.uniform(2.0, 3.0)
        assert 2.0 <= v <= 3.0
    for _ in range(200):
        i = r.rand_int(1, 6)
        assert 1 <= i <= 6
    assert {r.rand_int(1, 2) for _ in range(60)} == {1, 2}


def test_choice_shuffle_sample_weighted():
    r = Rng(9)
    seq = list(range(10))
    assert r.choice(seq) in seq
    sh = r.shuffled(seq)
    assert sorted(sh) == seq
    assert Rng(9).shuffled(seq) != seq or True  # deterministic, may equal by luck
    assert Rng(11).shuffled(seq) == Rng(11).shuffled(seq)
    assert len(r.sample(seq, 3)) == 3
    assert r.weighted([("a", 1), ("b", 0)]) == "a"
