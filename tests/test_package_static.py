"""Static safety checks on the Home Assistant package."""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "packages" / "openquatt_flow_learning.yaml"
MACROS = ROOT / "custom_templates" / "oq_flow_learning.jinja"
ALLOWLIST = ROOT / "tests" / "openquatt_entities.txt"


@pytest.fixture(scope="module")
def text():
    return PACKAGE.read_text()


@pytest.fixture(scope="module")
def pkg(text):
    return yaml.safe_load(text)


def walk(node):
    """Yield every dict in the YAML tree."""
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def actions(pkg, name):
    return [d for d in walk(pkg) if d.get("action") == name]


def targets(d):
    t = d.get("target", {}).get("entity_id", d.get("entity_id"))
    return [t] if isinstance(t, str) else list(t or [])


def test_yaml_loads(pkg):
    assert isinstance(pkg, dict) and pkg


def test_no_text_sensor_domain(text):
    assert "text_sensor." not in text


def test_never_sets_manual_pwm(pkg):
    for d in actions(pkg, "select.select_option"):
        assert "Manual PWM" not in str(d.get("data", {}).get("option", ""))


def test_only_flow_setpoint_is_written(pkg):
    for d in actions(pkg, "number.set_value"):
        assert targets(d) == ["number.openquatt_flow_setpoint"], d


def test_cooling_flow_untouched(text):
    assert "cooling_flow_setpoint" not in text


def test_openquatt_entities_in_allowlist(text):
    allowed = {
        line.strip()
        for line in ALLOWLIST.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }
    used = set(re.findall(r"\b[a-z_]+\.openquatt_[a-z0-9_]+", text))
    assert used, "package should use OpenQuatt entities"
    assert used <= allowed, sorted(used - allowed)


def test_all_templates_have_unique_id(pkg):
    entities = []
    for block in pkg.get("template", []):
        for domain in ("sensor", "binary_sensor"):
            entities += block.get(domain, [])
    entities += pkg.get("sensor", [])
    assert entities
    for e in entities:
        assert e.get("unique_id"), e.get("name")


def test_macro_imports_resolve(text):
    defined = set(re.findall(r"macro (oq_\w+)\(", MACROS.read_text()))
    imported = set()
    for names in re.findall(r"from 'oq_flow_learning\.jinja' import ([\w, ]+?)\s*-?%\}", text):
        imported |= {n.strip() for n in names.split(",")}
    assert imported, "package should import the macros"
    assert imported <= defined, sorted(imported - defined)


# --- Task 4: automations -------------------------------------------------

def automation(pkg, auto_id):
    found = [a for a in pkg.get("automation", []) if a.get("id") == auto_id]
    assert found, f"automation {auto_id} missing"
    return found[0]


def has_state_condition(node, entity_id, state):
    return any(
        d.get("condition") == "state" and d.get("entity_id") == entity_id and d.get("state") == state
        for d in walk(node)
    )


def test_single_flow_writer_is_guarded_script(pkg):
    writers = actions(pkg, "number.set_value")
    assert len(writers) == 1, "only script.oq_flow_set_flow may write the flow setpoint"
    script = pkg["script"]["oq_flow_set_flow"]
    assert writers[0] in list(walk(script))
    # refuses unless OpenQuatt is in Flow Setpoint mode
    assert any(
        d.get("condition") == "not"
        and has_state_condition(d, "select.openquatt_flow_control_mode", "Flow Setpoint")
        for d in walk(script)
    )
    # dry-run blocks writing unless it is a restore to the baseline
    assert has_state_condition(script, "input_boolean.oq_flow_dry_run", "off")


def test_cycle_refuses_without_flow_setpoint_mode(pkg):
    cycle = automation(pkg, "oq_flow_block_cycle")
    assert has_state_condition(cycle, "select.openquatt_flow_control_mode", "Flow Setpoint")


def test_cycle_only_sets_flow_via_script(pkg):
    cycle = automation(pkg, "oq_flow_block_cycle")
    calls = [d for d in walk(cycle) if d.get("action") == "script.oq_flow_set_flow"]
    assert calls


def trigger_ids(auto):
    return {t.get("id") for t in auto.get("triggers", [])}


def restore_calls(node):
    return [
        d for d in walk(node)
        if d.get("action") == "script.oq_flow_set_flow" and d.get("data", {}).get("restore") is True
    ]


def branch_for(auto, trigger_id):
    for d in walk(auto):
        for opt in d.get("choose", []) if isinstance(d.get("choose"), list) else []:
            conds = opt.get("conditions", [])
            conds = conds if isinstance(conds, list) else [conds]
            for c in conds:
                ids = c.get("id") if isinstance(c, dict) and c.get("condition") == "trigger" else None
                if ids == trigger_id or (isinstance(ids, list) and trigger_id in ids):
                    return opt
    raise AssertionError(f"no choose branch for trigger id {trigger_id}")


@pytest.mark.parametrize("trigger_id", ["lowflow", "cooling", "comfort", "dryrun"])
def test_guard_restores_baseline(pkg, trigger_id):
    guard = automation(pkg, "oq_flow_guard")
    assert trigger_id in trigger_ids(guard)
    assert restore_calls(branch_for(guard, trigger_id)), trigger_id


def test_cycle_restores_baseline_when_switched_off(pkg):
    cycle = automation(pkg, "oq_flow_block_cycle")
    assert restore_calls(cycle)


def test_automations_keep_traces(pkg):
    for auto_id in ("oq_flow_block_cycle", "oq_flow_guard"):
        assert automation(pkg, auto_id).get("trace", {}).get("stored_traces", 5) >= 20


def test_set_flow_refuses_below_200(pkg):
    script = pkg["script"]["oq_flow_set_flow"]
    assert ">= 200" in str(script), "script must refuse flows below 200 L/h"
    assert pkg["input_number"]["oq_flow_min"]["min"] >= 200


def test_cycle_marks_dry_run_blocks_invalid(text):
    # the closing reason must pass a proefstand flag for blocks started in dry-run
    assert re.search(r"oq_invalid_reason\(.*proefstand=block", text), "dry-run blocks must get the proefstand flag"


def test_cycle_ticks_after_automation_reload(pkg):
    # live finding 2026-12-08: a reload right after a block expired left the template
    # trigger already true, so it never fired and the block stayed open for good
    cycle = next(a for a in pkg["automation"] if a["id"] == "oq_flow_block_cycle")
    reload = [t for t in cycle["triggers"] if t.get("event_type") == "automation_reloaded"]
    assert reload and reload[0].get("id") == "tick"
