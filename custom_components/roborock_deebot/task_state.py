"""Task activity semantics for a Roborock vacuum.

``vacuum.state`` cannot answer the question "is a cleaning task still
unfinished?". A paused robot reports ``paused`` and one that went back to the
dock to recharge reports ``charging``, while a robot that finished an hour ago
may also report ``charging``. Automations that gate on that ambiguity either
skip work or fire on an idle robot.

This module keeps the mapping in one place so it can be unit tested without a
device, and so the same rule can be used by entities and services.

The answer is the union of three signals: an unfinished ``in_cleaning`` value,
``in_returning``, and a state name that only occurs mid-task. A P30 Pro spends
most of a mopping job in one of the 6301-6310 states, so they all count as
active; leaving them out made a mopping job read as "no task" for its whole
duration.
"""
from __future__ import annotations

#: ``Status.in_cleaning`` values that mean "the task is not finished yet".
#: 0 = complete, 1 = global clean, 2 = zone clean, 3 = segment clean.
#: The protocol also uses 4 for "building a map", but ``python-roborock`` 7.26.1
#: has no member for it: ``RoborockEnum._missing_`` folds an undefined code to
#: ``unknown`` (-1) before it reaches us, so 4 is unreachable in practice and is
#: only kept for a raw int that never went through the enum.
ACTIVE_IN_CLEANING = frozenset({1, 2, 3, 4})

#: ``Status.state`` names that only occur while a task is still unfinished.
#: Grouped by what the robot is doing so a new state is easy to place.
ACTIVE_STATE_NAMES = frozenset(
    {
        # Sweeping
        "cleaning",
        "segment_cleaning",
        "zoned_cleaning",
        "spot_cleaning",
        "manual_mode",
        "remote_control_active",
        "going_to_target",
        # Mopping (6301-6310): the robot mops, washes the mop and drives back
        # to the dock within the same job.
        "robot_status_mopping",
        "clean_mop_cleaning",
        "clean_mop_mopping",
        "segment_mopping",
        "segment_clean_mop_cleaning",
        "segment_clean_mop_mopping",
        "zoned_mopping",
        "zoned_clean_mop_cleaning",
        "zoned_clean_mop_mopping",
        "back_to_dock_washing_duster",
        # Between steps / returning to the dock mid-task
        "paused",
        "returning_home",
        "docking",
        "going_to_wash_the_mop",
        "washing_the_mop",
        "washing_the_mop_2",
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


def in_cleaning_is_active(in_cleaning: object | None) -> bool | None:
    """Return whether ``in_cleaning`` reports an unfinished cleanup.

    ``None`` means the field is missing, which is rendered as an unknown binary
    sensor. Only the values in :data:`ACTIVE_IN_CLEANING` count as active:
    ``RoborockInCleaning.unknown`` is ``-1`` and is truthy in Python, so
    returning the raw value marked the diagnostic sensor as running whenever the
    library could not tell.
    """
    value = _enum_value(in_cleaning)
    if value is None:
        return None
    return value in ACTIVE_IN_CLEANING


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


def binary_state(value: object | None) -> bool | None:
    """Turn a raw value into an on/off flag, keeping ``None`` as unknown.

    ``bool(None)`` is ``False``, so a plain ``bool(value_fn(data))`` reports a
    missing data point as "off". For ``clean_fluid_empty`` that reads as "the
    clean water tank still has water" and for ``in_cleaning`` as "no cleanup
    running", while the field was simply not reported. The binary sensor
    renders ``None`` as *unknown*, which is what a missing field means.
    """
    if value is None:
        return None
    return bool(value)

#: ``RoborockDockErrorCode`` values that carry no error to resolve: ``ok`` is
#: ``0`` and ``unknown`` is ``-1``. Both are truthy-or-not traps for a plain
#: ``if not dock_error`` test, since ``unknown`` is truthy in Python and only
#: ``ok`` is falsy.
NO_DOCK_ERROR_VALUES = frozenset({-1, 0})


def dock_error_is_resolvable(dock_error: object | None) -> bool:
    """Return whether the reported dock error is one the user can resolve.

    ``None`` means the dock never reported the field, ``RoborockDockErrorCode.ok``
    (0) means there is no error, and ``RoborockDockErrorCode.unknown`` (-1) means
    the library could not tell. Sending ``RESOLVE_ERROR`` with ``-1`` is not the
    same as resolving a real error, and the library itself refuses to auto
    resolve ``unknown`` in ``StatusTrait.resolve_error``, so the button must
    reject it before calling.
    """
    value = _enum_value(dock_error)
    if value is None:
        return False
    return value not in NO_DOCK_ERROR_VALUES
