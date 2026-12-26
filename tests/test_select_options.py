"""Unit tests for the select option-list helpers.

These cover the two rules that keep a select's option list consistent with the
value `python-roborock` reports: the reported value is kept visible (Home
Assistant hides a value that is not in the option list) and a mode the library
resolves but does not offer still maps to its raw code.
"""
from __future__ import annotations

import pytest

SLIDER_OPTIONS = ["off", "slight", "low", "gentle", "medium", "moderate", "high", "extreme"]
SLIDER_MAPPING = {
    200: "off",
    221: "slight",
    225: "low",
    230: "gentle",
    235: "medium",
    240: "moderate",
    245: "high",
    250: "extreme",
}
UNLISTED = {"smart_water": 210}


def test_options_with_current_returns_the_same_list_when_the_value_is_listed(
    select_options,
):
    """A value the library already offers must not be duplicated."""
    options = ["low", "medium"]
    assert select_options.options_with_current(options, "medium") == options
    assert len(select_options.options_with_current(options, "medium")) == 2


def test_options_with_current_appends_an_unlisted_value(select_options):
    """P30 Pro reports smart water (210) while the slider list stops at 250."""
    options = select_options.options_with_current(SLIDER_OPTIONS, "smart_water")
    assert options[-1] == "smart_water"
    assert len(options) == len(SLIDER_OPTIONS) + 1
    assert SLIDER_OPTIONS == ["off", "slight", "low", "gentle", "medium", "moderate", "high", "extreme"]


def test_options_with_current_leaves_the_argument_alone(select_options):
    """The entity's cached list must not be mutated by the state write."""
    original = list(SLIDER_OPTIONS)
    select_options.options_with_current(original, "smart_water")
    assert original == SLIDER_OPTIONS


def test_options_with_current_treats_missing_value_as_no_append(select_options):
    """Before the first poll there is no value, so the options stay as they are."""
    assert select_options.options_with_current(SLIDER_OPTIONS, None) == SLIDER_OPTIONS


def test_water_mode_code_returns_the_mapped_code(select_options):
    """Every offered option maps back to the raw code the app sends."""
    assert select_options.water_mode_code("low", SLIDER_MAPPING) == 225
    assert select_options.water_mode_code("off", SLIDER_MAPPING) == 200


def test_water_mode_code_falls_back_to_the_unlisted_table(select_options):
    """Selecting the reported smart water mode sends 210, not a KeyError."""
    assert (
        select_options.water_mode_code("smart_water", SLIDER_MAPPING, UNLISTED) == 210
    )


def test_water_mode_code_raises_for_an_unknown_name(select_options):
    """A name that is neither mapped nor listed stays an error, as before."""
    with pytest.raises(KeyError):
        select_options.water_mode_code("smart_water", SLIDER_MAPPING)


DUST_COLLECTION_KEYS = ["unknown", "smart", "light", "balanced", "max"]


def test_options_without_drops_the_sentinel_and_keeps_the_order(select_options):
    """The dust collection mode sentinel must not be offered as a choice."""
    assert select_options.options_without(DUST_COLLECTION_KEYS, "unknown") == [
        "smart",
        "light",
        "balanced",
        "max",
    ]


def test_options_without_does_not_touch_the_input_list(select_options):
    """The library returns a fresh list each call, but stay side-effect free."""
    options = select_options.options_without(DUST_COLLECTION_KEYS, "unknown")
    assert DUST_COLLECTION_KEYS == ["unknown", "smart", "light", "balanced", "max"]
    assert options is not DUST_COLLECTION_KEYS


def test_an_unknown_state_still_reappears_in_the_options(select_options):
    """A dock that reports the sentinel keeps a selectable "unknown" entry."""
    offered = select_options.options_without(DUST_COLLECTION_KEYS, "unknown")
    assert select_options.options_with_current(offered, "unknown")[-1] == "unknown"
    assert len(select_options.options_with_current(offered, "unknown")) == 5

