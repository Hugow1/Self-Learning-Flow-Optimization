import json

import pytest

from conftest import make_env


def test_parse_comfort_empty(macro):
    assert macro("oq_parse_comfort", "") == []
    assert macro("oq_parse_comfort", "unknown") == []


def test_parse_comfort_list(macro):
    assert macro("oq_parse_comfort", "sensor.boven=18, sensor.zolder = 16.5") == [
        {"entity_id": "sensor.boven", "min": 18.0},
        {"entity_id": "sensor.zolder", "min": 16.5},
    ]


def test_parse_comfort_skips_malformed(macro):
    assert macro("oq_parse_comfort", "sensor.a=, foo, sensor.b=x, sensor.c=19") == [
        {"entity_id": "sensor.c", "min": 19.0}
    ]


def render_cfg(states):
    env = make_env()
    env.globals["states"] = lambda e: states.get(e, "unknown")
    out = env.from_string(
        "{% from 'oq_flow_learning.jinja' import oq_cfg %}{{ oq_cfg() }}"
    ).render()
    return json.loads(out)


BASE_STATES = {
    "input_number.oq_flow_min": "500.0",
    "input_number.oq_flow_max": "1100.0",
    "input_number.oq_flow_step": "150.0",
    "input_number.oq_flow_block_minutes": "90.0",
    "input_number.oq_flow_min_blocks": "6.0",
    "input_number.oq_flow_comfort_margin": "0.5",
    "input_number.oq_flow_baseline": "0.0",
    "input_number.oq_flow_class_boundary_kw": "3.2",
    "input_number.oq_flow_ref_offset": "25.0",
    "input_text.oq_flow_extra_comfort": "",
    "number.openquatt_flow_setpoint": "1000.0",
}


def test_cfg_baseline_falls_back_to_current_setpoint():
    cfg = render_cfg(BASE_STATES)
    assert cfg["baseline"] == 1000
    assert cfg["steps"] == [500, 650, 800, 950, 1000, 1100]
    assert cfg["min_blocks"] == 6
    assert cfg["block_minutes"] == 90
    assert cfg["boundary_kw"] == pytest.approx(3.2)
    assert cfg["offset"] == pytest.approx(25)
    assert cfg["margin"] == pytest.approx(0.5)
    assert cfg["extra_comfort"] == []


def test_cfg_uses_stored_baseline():
    cfg = render_cfg(dict(BASE_STATES, **{"input_number.oq_flow_baseline": "900.0"}))
    assert cfg["baseline"] == 900
    assert 900 in cfg["steps"]


def test_cfg_defaults_when_helpers_missing():
    # Before the package helpers exist (or while unavailable) the steps must
    # fall back to safe defaults, never to 0 L/h.
    cfg = render_cfg({"number.openquatt_flow_setpoint": "1000.0"})
    assert cfg["steps"] == [500, 650, 800, 950, 1000, 1100]
    assert min(cfg["steps"]) >= 200
    assert cfg["min_blocks"] == 6
    assert cfg["block_minutes"] == 90
