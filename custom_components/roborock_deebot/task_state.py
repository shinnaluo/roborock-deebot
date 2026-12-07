"""Task activity semantics for a Roborock vacuum.

``vacuum.state`` cannot answer the question "is a cleaning task still
unfinished?". A paused robot reports ``paused`` and one that went back to the
dock to recharge reports ``charging``, while a robot that finished an hour ago
may also report ``charging``. Automations that gate on that ambiguity either
skip work or fire on an idle robot.

This module keeps the mapping in one place so it can be unit tested without a
device, and so the same rule can be used by entities and services.
"""
from __future__ import annotations

#: ``Status.in_cleaning`` values that mean "the task is not finished yet".
#: 0 = complete, 1 = global clean, 2 = zone clean, 3 = segment clean.
ACTIVE_IN_CLEANING = frozenset({1, 2, 3})

#: ``Status.state`` names that only occur while a task is still unfinished.
ACTIVE_STATE_NAMES = frozenset(
    {
        "cleaning",
        "segment_cleaning",
        "zoned_cleaning",
        "spot_cleaning",
        "paused",
        "returning_home",
        "going_to_target",
        "manual_mode",
        "remote_control_active",
        "washing_the_mop",
        "washing_the_mop_2",
        "going_to_wash_the_mop",
        "emptying_the_bin",
        "mapping",
        "attaching_the_mop",
        "detaching_the_mop",
    }
)


def _enum_value(value: object) -> int | None:
    """Return the integer behind an enum, or the int itself."""
    if value is None:
        return None
    raw = getattr(value, "value", value)
    return raw if isinstance(raw, int) else None


def _state_name(state: object | None) -> str | None:
    """Return the enum member name of a state, or the string itself."""
    if state is None:
        return None
    name = getattr(state, "name", None)
    return name if isinstance(name, str) else str(state)


def task_is_active(
    *,
    in_cleaning: object | None = None,
    in_returning: object | None = None,
    state: object | None = None,
) -> bool:
    """Return True while a cleaning task is started but not finished."""
    if _enum_value(in_cleaning) in ACTIVE_IN_CLEANING:
        return True
    if _enum_value(in_returning) == 1:
        return True
    return _state_name(state) in ACTIVE_STATE_NAMES
