"""Unit tests for the task_active semantics."""
from __future__ import annotations

from enum import IntEnum


class State(IntEnum):
    """Stands in for RoborockStateCode."""

    idle = 3
    cleaning = 5
    returning_home = 6
    charging = 8
    paused = 10
    docked = 15


class InCleaning(IntEnum):
    """Stands in for RoborockInCleaning."""

    complete = 0
    global_clean_not_complete = 1
    zone_clean_not_complete = 2
    segment_clean_not_complete = 3


def test_cleaning_is_active(task_state):
    """A robot that is cleaning has an unfinished task."""
    assert task_state.task_is_active(state=State.cleaning, in_cleaning=1, in_returning=0)


def test_paused_is_still_active(task_state):
    """Pausing does not end the task."""
    assert task_state.task_is_active(state=State.paused, in_cleaning=1, in_returning=0)


def test_mid_task_recharge_is_active(task_state):
    """Recharging in the middle of a task keeps the task alive."""
    assert task_state.task_is_active(state=State.charging, in_cleaning=1, in_returning=0)


def test_returning_home_is_active(task_state):
    """The robot is still busy while it drives back to the dock."""
    assert task_state.task_is_active(state=State.returning_home, in_cleaning=0, in_returning=1)


def test_docked_after_finish_is_idle(task_state):
    """A docked robot has no unfinished task."""
    assert not task_state.task_is_active(state=State.docked, in_cleaning=0, in_returning=0)


def test_charging_between_tasks_is_idle(task_state):
    """Plain dock charging must not look like an active task."""
    assert not task_state.task_is_active(state=State.charging, in_cleaning=0, in_returning=0)


def test_enum_and_int_inputs_agree(task_state):
    """Enum members and their raw values must give the same answer."""
    assert task_state.task_is_active(
        state=State.paused, in_cleaning=InCleaning.global_clean_not_complete
    ) == task_state.task_is_active(state="paused", in_cleaning=1)


def test_missing_status_is_idle(task_state):
    """No data at all means nothing is running."""
    assert not task_state.task_is_active()
    assert not task_state.task_is_active(state=None, in_cleaning=None, in_returning=None)


def test_active_states_are_disjoint_from_idle_states(task_state):
    """Guard the table: idle states must never be listed as active."""
    idle_states = {
        "idle",
        "docked",
        "charging",
        "charging_complete",
        "device_offline",
        "error",
        "shutting_down",
        "updating",
    }
    assert not (task_state.ACTIVE_STATE_NAMES & idle_states)
