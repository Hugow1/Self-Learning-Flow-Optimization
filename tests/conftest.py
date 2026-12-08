"""HA-like Jinja environment for testing custom_templates macros offline.

Mimics the parts of Home Assistant's template engine the macros rely on:
ImmutableSandboxedEnvironment, the `do` and `loopcontrols` extensions,
compact `to_json`, `from_json`, and forgiving `float`/`int`/`round` filters.
"""
import json
import math
from pathlib import Path

import pytest
from jinja2 import FileSystemLoader, StrictUndefined
from jinja2.sandbox import ImmutableSandboxedEnvironment

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "custom_templates"
_SENTINEL = object()


def _float(value, default=_SENTINEL):
    try:
        return float(value)
    except (TypeError, ValueError):
        if default is _SENTINEL:
            raise ValueError(f"float got invalid input '{value}'")
        return default


def _int(value, default=_SENTINEL, base=10):
    try:
        if isinstance(value, str):
            return int(float(value)) if "." in value else int(value, base)
        return int(value)
    except (TypeError, ValueError):
        if default is _SENTINEL:
            raise ValueError(f"int got invalid input '{value}'")
        return default


def _round(value, precision=0, method="common", default=_SENTINEL):
    try:
        value = float(value)
    except (TypeError, ValueError):
        if default is _SENTINEL:
            raise
        return default
    if method == "ceil":
        return math.ceil(value * 10**precision) / 10**precision
    if method == "floor":
        return math.floor(value * 10**precision) / 10**precision
    return round(value, precision)


def _to_json(value):
    return json.dumps(value, separators=(",", ":"))


def make_env():
    env = ImmutableSandboxedEnvironment(
        loader=FileSystemLoader(str(TEMPLATES)),
        extensions=["jinja2.ext.do", "jinja2.ext.loopcontrols"],
        undefined=StrictUndefined,
    )
    env.filters.update(
        float=_float, int=_int, round=_round, to_json=_to_json, from_json=json.loads
    )
    env.globals.update(float=_float, int=_int)
    return env


@pytest.fixture
def render():
    env = make_env()

    def _render(expr, **variables):
        return env.from_string(expr).render(**variables).strip()

    return _render


@pytest.fixture
def macro(render):
    """Call a macro from oq_flow_learning.jinja and json-decode its output."""

    def _call(name, *args):
        names = [f"a{i}" for i in range(len(args))]
        expr = (
            "{% from 'oq_flow_learning.jinja' import " + name + " %}"
            "{{ " + name + "(" + ", ".join(names) + ") }}"
        )
        return json.loads(render(expr, **dict(zip(names, args))))

    return _call
