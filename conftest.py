"""Shared fixtures for the unit tests.

Importing ``custom_components.roborock_deebot`` runs the integration's
``__init__.py``, which imports Home Assistant at module level, while the unit
test job installs nothing but pytest. These tests only cover the framework-free
logic modules, so load them straight from their files instead of going through
the package.

That keeps the test job fast and means a pure-logic regression is reported
without a Home Assistant install.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

PKG_DIR = Path(__file__).parent / "custom_components" / "roborock_deebot"


def _load_pure_module(name: str):
    """Load ``custom_components/roborock_deebot/<name>.py`` without the package."""
    path = PKG_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"roborock_deebot_pure_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def poll_policy():
    """Return the polling policy module."""
    return _load_pure_module("poll_policy")


@pytest.fixture(scope="session")
def task_state():
    """Return the task state module."""
    return _load_pure_module("task_state")


@pytest.fixture(scope="session")
def activity():
    """Return the vacuum activity mapping module."""
    return _load_pure_module("activity")


@pytest.fixture(scope="session")
def select_options():
    """Return the select option-list module."""
    return _load_pure_module("select_options")


@pytest.fixture(scope="session")
def segment_ids():
    """Return the segment id parsing module."""
    return _load_pure_module("segment_ids")
