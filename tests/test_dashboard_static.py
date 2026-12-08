"""Static checks on the example dashboard card."""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "dashboard.yaml"
PACKAGE = ROOT / "packages" / "openquatt_flow_learning.yaml"
ALLOWLIST = ROOT / "tests" / "openquatt_entities.txt"

STANDARD_CARDS = {"vertical-stack", "entities", "markdown", "button", "tile", "heading"}

PACKAGE_ENTITIES = {
    "sensor.oq_flow_learning_winner",
    "sensor.oq_flow_learning_stats",
    "sensor.oq_flow_heating_active",
    "script.oq_flow_stats_reset",
}


@pytest.fixture(scope="module")
def text():
    return DASHBOARD.read_text()


@pytest.fixture(scope="module")
def card(text):
    return yaml.safe_load(text)


def walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def known_entities():
    pkg = yaml.safe_load(PACKAGE.read_text())
    known = set(PACKAGE_ENTITIES)
    for domain in ("input_select", "input_boolean", "input_number", "input_text", "script"):
        known |= {f"{domain}.{k}" for k in (pkg.get(domain) or {})}
    allow = [l.strip() for l in ALLOWLIST.read_text().splitlines() if l.strip() and not l.startswith("#")]
    return known | set(allow)


def test_only_standard_cards(card):
    assert card["type"] in STANDARD_CARDS
    nested = [c["type"] for d in walk(card) for c in d.get("cards", [])]
    assert nested and set(nested) <= STANDARD_CARDS, nested
    assert not [d["type"] for d in walk(card) if str(d.get("type", "")).startswith("custom:")]


def test_every_entity_exists(text):
    ids = set(re.findall(r"\b(?:input_select|input_boolean|input_number|input_text|sensor|number|select|binary_sensor|script)\.[a-z0-9_]+", text))
    unknown = ids - known_entities()
    assert not unknown, unknown


def test_no_poc_leftovers(text):
    for old in ("oq_flow_learning_actief", "manual_ipwm", "oq_flowlearning_winnaar", "input_datetime.oq_cyclus"):
        assert old not in text


def test_shows_both_classes_and_reset(text):
    # the results card loops over both classes and builds tabel_<k> / winnaar_<k>
    assert "for k in ['laag', 'hoog']" in text
    assert "'tabel_' ~ k" in text and "'winnaar_' ~ k" in text
    assert "script.oq_flow_stats_reset" in text
    assert "input_boolean.oq_flow_dry_run" in text
    assert "input_select.oq_flow_learning_mode" in text


def test_flow_setpoint_is_read_only(card):
    # a slider on the real setpoint invites changing the flow mid-block
    rows = [r for d in walk(card) for r in d.get("entities", []) if isinstance(r, dict) and r.get("entity") == "number.openquatt_flow_setpoint"]
    assert rows and all(r.get("type") == "simple-entity" for r in rows)
