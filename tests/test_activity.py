"""Unit tests for the status code -> vacuum activity table.

The table is what the vacuum entity reports as its state. A missing entry does
not raise, it just makes the entity read "unknown", which is why 20 of the 43
status codes could go unnoticed on a robot that mainly sweeps.
"""
from __future__ import annotations

#: The raw values of ``homeassistant.components.vacuum.VacuumActivity``.
ACTIVITY_VALUES = {"idle", "cleaning", "returning", "docked", "paused", "error"}


def test_only_unknown_is_unmapped(activity):
    """Every state has a meaning except the one that literally has none."""
    unmapped = activity.KNOWN_STATE_NAMES - set(activity.STATE_NAME_TO_ACTIVITY)
    assert unmapped == {"unknown"}


def test_mapped_names_are_known_states(activity):
    """A typo in the table would silently never match a real status code."""
    assert set(activity.STATE_NAME_TO_ACTIVITY) <= activity.KNOWN_STATE_NAMES


def test_values_are_home_assistant_activities(activity):
    """The values are turned into ``VacuumActivity`` members at import time."""
    assert set(activity.STATE_NAME_TO_ACTIVITY.values()) <= ACTIVITY_VALUES


def test_mopping_states_report_cleaning(activity):
    """The 6301-6310 group is what a P30 Pro reports while it mops."""
    for name in (
        "robot_status_mopping",
        "clean_mop_mopping",
        "segment_mopping",
        "segment_clean_mop_mopping",
        "zoned_mopping",
        "zoned_clean_mop_mopping",
    ):
        assert activity.STATE_NAME_TO_ACTIVITY[name] == "cleaning", name


def test_mop_washing_on_the_dock_reports_docked(activity):
    """Washing the mop happens at the dock, not in the room."""
    for name in (
        "washing_the_mop",
        "washing_the_mop_2",
        "clean_mop_cleaning",
        "segment_clean_mop_cleaning",
        "zoned_clean_mop_cleaning",
    ):
        assert activity.STATE_NAME_TO_ACTIVITY[name] == "docked", name


def test_returning_to_wash_the_mop_reports_returning(activity):
    """The robot is still driving while it goes back to the dock."""
    assert activity.STATE_NAME_TO_ACTIVITY["back_to_dock_washing_duster"] == "returning"


def test_state_names_list_is_complete_and_unique(activity):
    """The status sensor's option list must cover every code exactly once."""
    assert len(activity.STATE_NAMES) == len(set(activity.STATE_NAMES))
    assert len(activity.STATE_NAMES) == 43
    assert set(activity.STATE_NAMES) == activity.KNOWN_STATE_NAMES


def test_state_names_keep_the_state_that_folds_in_display_name(activity):
    """Code 25 and code 23 share a display name but are different members."""
    assert "washing_the_mop" in activity.STATE_NAMES
    assert "washing_the_mop_2" in activity.STATE_NAMES


def test_active_states_are_subset_of_the_table(activity, task_state):
    """``task_active`` names states the vacuum entity must also understand."""
    assert task_state.ACTIVE_STATE_NAMES <= set(activity.STATE_NAME_TO_ACTIVITY)
