import pytest


def test_steps_default(macro):
    assert macro("oq_steps", 500, 1100, 150, 1000) == [500, 650, 800, 950, 1000, 1100]


def test_steps_clamped(macro):
    # floor 200 L/h (review M3): below that the writer script refuses anyway
    assert macro("oq_steps", -100, 2000, 500, 1000) == [200, 700, 1000, 1200]


def test_steps_swapped(macro):
    assert macro("oq_steps", 1100, 500, 300, 1000) == [500, 800, 1000, 1100]


def test_steps_zero_step(macro):
    assert macro("oq_steps", 500, 1100, 0, 1000) == [500, 1000]


def test_steps_accepts_string_floats(macro):
    # HA states are strings like "500.0"
    assert macro("oq_steps", "500.0", "800.0", "150.0", "1000.0") == [500, 650, 800, 1000]


def test_welford_sequence(macro):
    stat = None
    for x in (80, 82, 84):
        stat = macro("oq_welford", stat, x)
    assert stat["n"] == 3
    assert stat["mean"] == pytest.approx(82)
    assert stat["m2"] == pytest.approx(8)


def test_score_example(macro):
    r = macro("oq_score", 3.0, 0.5, 20, 5, 25)
    assert r["cop"] == pytest.approx(6.0)
    assert r["cop_ref"] == pytest.approx(318.15 / 40, rel=1e-4)
    assert r["score"] == 75.44


def test_score_none_when_inputs_missing(macro):
    assert macro("oq_score", 3.0, None, 20, 5, 25) is None
    assert macro("oq_score", 3.0, 0.05, 20, 5, 25) is None
    assert macro("oq_score", "unknown", 0.5, 20, 5, 25) is None


def test_score_none_when_lift_too_small(macro):
    assert macro("oq_score", 3.0, 0.5, 20, 44, 25) is None


def test_class_boundary(macro):
    assert macro("oq_class", 3.2, 3.2) == "laag"
    assert macro("oq_class", 3.21, 3.2) == "hoog"


def test_key(macro):
    assert macro("oq_key", "laag", 800.0) == "laag|800"
