"""Static package checks for the findings of the final review (2026-12-08)."""
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "packages" / "openquatt_flow_learning.yaml"


@pytest.fixture(scope="module")
def pkg():
    return yaml.safe_load(PACKAGE.read_text())


def walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def automation(pkg, aid):
    return next(a for a in pkg["automation"] if a["id"] == aid)


def text_of(node):
    return json.dumps(node, ensure_ascii=False)


def cycle_vars(pkg):
    cycle = automation(pkg, "oq_flow_block_cycle")
    out = {}
    for d in walk(cycle["actions"]):
        if isinstance(d.get("variables"), dict):
            out.update(d["variables"])
    return out


def guard_branch(pkg, trigger_id):
    guard = automation(pkg, "oq_flow_guard")
    for opt in guard["actions"][0]["choose"]:
        if any(isinstance(c, dict) and c.get("id") == trigger_id for c in opt["conditions"]):
            return opt
    raise AssertionError(f"no guard branch for {trigger_id}")


# I2: Winnaar toepassen learns nothing new
def test_only_leren_updates_stats(pkg):
    assert "mode == 'Leren'" in cycle_vars(pkg)["key"]


# C1: failed attempts are tracked per key
def test_failed_attempts_are_tracked(pkg):
    stats_sensor = next(
        s for t in pkg["template"] for s in t.get("sensor", []) if s.get("unique_id") == "oq_flow_learning_stats"
    )
    assert "fails" in stats_sensor["attributes"]
    assert "fail_key" in cycle_vars(pkg)
    result_events = [d for d in walk(automation(pkg, "oq_flow_block_cycle")) if d.get("event") == "oq_flow_block_result"]
    assert result_events and "fail_key" in result_events[0]["event_data"]
    assert "fails" in cycle_vars(pkg)["next_flow"]


# C1 scenario B: a lowflow fault also skips the step for a while
def test_lowflow_skips_step(pkg):
    assert "oq_flow_skip" in text_of(guard_branch(pkg, "lowflow"))


# I1: never start below the baseline while it is already too cold
def test_cycle_passes_cold_to_next_flow(pkg):
    v = cycle_vars(pkg)
    assert "oq_comfort_low" in v["cold"]
    assert "cold" in v["next_flow"]


# I1(c): the setpoint pause uses our own timestamp, not last_changed (reset on restart)
def test_setpoint_pause_uses_own_timestamp(pkg):
    guard = automation(pkg, "oq_flow_guard")
    assert "last_changed" not in text_of(guard)
    assert "setpoint_ts" in text_of(guard_branch(pkg, "comfort"))
    assert "oq_flow_setpoint_changed" in text_of(guard_branch(pkg, "setpoint"))


# I1(d): comfort is re-checked after a reload, and every branch checks it is still cold
def test_comfort_rechecked_after_reload(pkg):
    guard = automation(pkg, "oq_flow_guard")
    reload = [t for t in guard["triggers"] if t.get("event_type") == "automation_reloaded"]
    assert reload and reload[0]["id"] == "comfort"
    assert "oq_comfort_low" in text_of(guard_branch(pkg, "comfort")["conditions"])


# I4: a source sensor dropping out makes the block invalid
def test_source_dropout_flags_block(pkg):
    guard = automation(pkg, "oq_flow_guard")
    trig = [t for t in guard["triggers"] if t.get("id") == "bron_weg"]
    assert trig
    watched = set(trig[0]["entity_id"])
    assert {
        "sensor.openquatt_room_temperature_selected",
        "sensor.openquatt_hp1_outside_temperature",
        "sensor.openquatt_heatpump_thermal_energy_cumulative",
        "sensor.openquatt_heating_electrical_energy_cumulative",
    } <= watched
    assert "bron_weg" in text_of(guard_branch(pkg, "bron_weg"))


# I5: restoring the baseline works in any flow control mode
def test_restore_skips_mode_check(pkg):
    script = pkg["script"]["oq_flow_set_flow"]
    first = script["sequence"][0]
    assert "restore" in text_of(first["if"])
    assert any(d.get("action") == "persistent_notification.create" for d in walk(first["then"]))


# I5: learning resumes when flow control is back on Flow Setpoint, and the notice goes away
def test_cycle_resumes_on_flow_setpoint(pkg):
    cycle = automation(pkg, "oq_flow_block_cycle")
    trig = [
        t for t in cycle["triggers"]
        if t.get("entity_id") == "select.openquatt_flow_control_mode" and t.get("to") == "Flow Setpoint"
    ]
    assert trig and trig[0]["id"] == "resume"
    dismiss = [d for d in walk(cycle) if d.get("action") == "persistent_notification.dismiss"]
    assert any(d.get("data", {}).get("notification_id") == "oq_flow_wrong_mode" for d in dismiss)


# M2: switching dry-run on mid-block makes that block invalid
def test_dry_run_on_flags_block(pkg):
    assert "proefstand" in text_of(guard_branch(pkg, "dryrun"))


# M3: no learning without a known baseline of at least 200 L/h
def test_cycle_refuses_without_known_baseline(pkg):
    cycle = automation(pkg, "oq_flow_block_cycle")
    assert "cfg.baseline < 200" in text_of(cycle["actions"])
