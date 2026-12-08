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
