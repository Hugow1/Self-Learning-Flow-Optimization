"""Macro tests for the findings of the final review (2026-12-08)."""
import json

from conftest import make_env

STEPS = [500, 650, 800, 950, 1000, 1100]
NOW = 1_000_000


def st(n, mean=50.0, m2=1.0):
    return {"n": n, "mean": mean, "m2": m2}


def next_flow(macro, stats, fails=None, cold=False, mode="Leren", skip=None, counter=1, rnd=0):
    return macro("oq_next_flow", stats, "laag", STEPS, 1000, 6, mode, counter, skip or {}, NOW, rnd, fails or {}, cold)


# --- C1: a step that never gives a valid block must not take over ---------

def test_next_flow_counts_failed_attempts(macro):
    stats = {f"laag|{f}": st(1) for f in STEPS if f != 500}
    fails = {"laag|500": 2}
    for rnd in range(6):
        assert next_flow(macro, stats, fails, rnd=rnd) != 500


def test_unreachable_step_is_never_chosen(macro):
    fails = {"laag|500": 3}
    for rnd in range(12):
        for counter in range(4):
            assert next_flow(macro, {}, fails, rnd=rnd, counter=counter) != 500


def test_class_complete_ignores_unreachable_step(macro):
    stats = {f"laag|{f}": st(6) for f in STEPS if f != 500}
    stats["laag|500"] = st(1)
    assert macro("oq_class_complete", stats, "laag", STEPS, 6, {"laag|500": 3}, 1000) is True
    assert macro("oq_class_complete", stats, "laag", STEPS, 6, {}, 1000) is False


def test_baseline_is_never_unreachable(macro):
    stats = {f"laag|{f}": st(6) for f in STEPS if f != 1000}
    assert macro("oq_class_complete", stats, "laag", STEPS, 6, {"laag|1000": 5}, 1000) is False


# --- I1: no flow below the baseline while it is already too cold ----------

def test_cold_learning_only_baseline_or_higher(macro):
    for rnd in range(12):
        assert next_flow(macro, {}, cold=True, rnd=rnd) >= 1000


def winner_650_stats():
    stats = {f"laag|{f}": st(6, 50.0, 1.0) for f in STEPS}
    stats["laag|650"] = st(6, 60.0, 1.0)
    return stats


def test_apply_winner_baseline_while_cold(macro):
    stats = winner_650_stats()
    assert next_flow(macro, stats, mode="Winnaar toepassen") == 650
    assert next_flow(macro, stats, mode="Winnaar toepassen", cold=True) == 1000


def test_apply_winner_respects_skip(macro):
    stats = winner_650_stats()
    assert next_flow(macro, stats, mode="Winnaar toepassen", skip={"650": NOW + 60}) == 1000


# --- I3: a zero or negative heat reading never scores ---------------------

def test_score_none_when_heat_zero_or_negative(macro):
    assert macro("oq_score", 0, 0.5, 20.5, 7, 25) is None
    assert macro("oq_score", -2, 0.5, 20.5, 7, 25) is None


def test_score_none_when_cop_implausible(macro):
    assert macro("oq_score", 10, 0.5, 20.5, 7, 25) is None  # COP 20
    assert macro("oq_score", 0.2, 0.5, 20.5, 7, 25) is None  # COP 0.4


# --- I4: a source that dropped out during the block -----------------------

def test_invalid_when_source_dropped(macro):
    score = {"cop": 4.0, "cop_ref": 8.0, "score": 50.0}
    assert macro("oq_invalid_reason", score, 0.9, 1000, 1000, {"bron_weg": True}) == "bron_weg"


# --- M3: never a step below 200 L/h ---------------------------------------

def test_steps_floor_200_and_unknown_baseline_dropped(macro):
    assert macro("oq_steps", 100, 1100, 150, 0) == [200, 350, 500, 650, 800, 950, 1100]
    assert macro("oq_steps", 500, 1100, 150, 120) == [500, 650, 800, 950, 1100]


# --- oq_comfort_low (reads states, like oq_cfg) ---------------------------

def comfort_low(states):
    env = make_env()
    env.globals["states"] = lambda e: states.get(e, "unknown")
    out = env.from_string(
        "{% from 'oq_flow_learning.jinja' import oq_comfort_low %}{{ oq_comfort_low() }}"
    ).render()
    return json.loads(out)


BASE = {
    "sensor.openquatt_room_setpoint_selected": "20.5",
    "input_number.oq_flow_comfort_margin": "0.5",
    "input_text.oq_flow_extra_comfort": "",
}


def test_comfort_low_room():
    assert comfort_low(dict(BASE, **{"sensor.openquatt_room_temperature_selected": "19.9"})) is True
    assert comfort_low(dict(BASE, **{"sensor.openquatt_room_temperature_selected": "20.1"})) is False


def test_comfort_low_extra_sensor():
    s = dict(BASE, **{
        "sensor.openquatt_room_temperature_selected": "20.6",
        "input_text.oq_flow_extra_comfort": "sensor.boven=18",
        "sensor.boven": "17.6",
    })
    assert comfort_low(s) is True


def test_comfort_low_unknown_is_not_cold():
    assert comfort_low(BASE) is False
