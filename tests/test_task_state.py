"""Unit tests for the task_active semantics."""
from __future__ import annotations

import ast
from enum import IntEnum
from pathlib import Path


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

    unknown = -1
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


def test_mopping_is_active(task_state):
    """A mopping job is still a job, even without an in_cleaning value."""
    assert task_state.task_is_active(state="robot_status_mopping", in_cleaning=1)
    assert task_state.task_is_active(state="segment_mopping", in_cleaning=None)


def test_mopping_sub_states_are_active(task_state):
    """Mop washing and the drive back to the dock belong to the same job."""
    for name in (
        "clean_mop_cleaning",
        "segment_clean_mop_cleaning",
        "zoned_clean_mop_mopping",
        "back_to_dock_washing_duster",
        "docking",
    ):
        assert task_state.task_is_active(state=name, in_cleaning=None), name


def test_building_a_map_is_active(task_state):
    """A running map build counts as a task.

    The protocol uses ``in_cleaning == 4`` for it, but ``python-roborock`` folds
    any undefined code to ``unknown`` (-1) through ``RoborockEnum._missing_``,
    so in practice the state name is what carries this case. The literal 4 stays
    in the set only as a defensive entry for a raw int.
    """
    assert task_state.task_is_active(state="mapping", in_cleaning=None)
    assert task_state.task_is_active(state="mapping", in_cleaning=4)
    assert not task_state.task_is_active(state="idle", in_cleaning=None)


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


def test_in_cleaning_sensor_ignores_the_unknown_sentinel(task_state):
    """`RoborockInCleaning.unknown` is -1, which is truthy in Python.

    The diagnostic `in_cleaning` binary sensor used to return the raw value, so
    a status the library could not decode reported the vacuum as running. Only
    the documented unfinished values count, and a missing field stays unknown.
    """
    assert task_state.in_cleaning_is_active(InCleaning.unknown) is False
    assert task_state.in_cleaning_is_active(-1) is False
    assert task_state.in_cleaning_is_active(InCleaning(0)) is False
    assert task_state.in_cleaning_is_active(0) is False
    for value in (1, 2, 3, 4):
        assert task_state.in_cleaning_is_active(value) is True
    assert task_state.in_cleaning_is_active(None) is None

def test_the_in_cleaning_sensor_is_wired_to_the_sanitizer():
    """The fix only works while `binary_sensor` calls the sanitizer.

    The helper above is unit tested, but the sensor itself is a lambda inside
    `binary_sensor.py`, which cannot be imported without Home Assistant. Assert
    on the parsed source that the `in_cleaning` description delegates to it,
    instead of returning the raw enum again.
    """
    source = (
        Path(__file__).parent.parent
        / "custom_components"
        / "roborock_deebot"
        / "binary_sensor.py"
    )
    text = source.read_text(encoding="utf-8")
    tree = ast.parse(text)
    wiring: dict[str, str] = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.List)):
            continue
        if not (isinstance(node.targets[0], ast.Name) and node.targets[0].id.endswith("DESCRIPTIONS")):
            continue
        for element in node.value.elts:
            if not isinstance(element, ast.Call):
                continue
            keywords = {keyword.arg: keyword.value for keyword in element.keywords}
            key = keywords.get("key")
            value_fn = keywords.get("value_fn")
            if isinstance(key, ast.Constant) and value_fn is not None:
                wiring[key.value] = ast.get_source_segment(text, value_fn) or ""

    assert "in_cleaning_is_active(" in wiring["in_cleaning"]
    assert "task_is_active(" in wiring["task_active"]


class DockError(IntEnum):
    """Stands in for RoborockDockErrorCode."""

    unknown = -1
    ok = 0
    no_dustbin_or_filter = 32
    water_empty = 38


def test_dock_error_is_resolvable_rejects_absent_states(task_state):
    """`unknown` (-1) is truthy, so a plain falsiness check let it through.

    The button used ``if not (dock_error := self._status.dock_error_status)``,
    which only catches ``None`` and ``ok`` (0). ``RoborockDockErrorCode.unknown``
    is ``-1`` and therefore truthy, so a dock that reported "cannot tell"
    pressed ``RESOLVE_ERROR`` with ``-1`` instead of telling the user there is
    nothing to resolve. The library's own ``resolve_error`` deliberately skips
    ``unknown`` for the same reason.
    """
    assert task_state.dock_error_is_resolvable(None) is False
    assert task_state.dock_error_is_resolvable(DockError.ok) is False
    assert task_state.dock_error_is_resolvable(DockError.unknown) is False
    assert task_state.dock_error_is_resolvable(0) is False
    assert task_state.dock_error_is_resolvable(-1) is False


def test_dock_error_is_resolvable_accepts_real_errors(task_state):
    """Every real dock error code must still reach the device."""
    for value in (
        DockError.no_dustbin_or_filter,
        DockError.water_empty,
        33,
        44,
    ):
        assert task_state.dock_error_is_resolvable(value) is True


def test_the_dock_error_button_uses_the_sanitizer():
    """The button must not fall back to a plain falsiness test."""
    source = (
        Path(__file__).parents[1]
        / "custom_components"
        / "roborock_deebot"
        / "button.py"
    ).read_text(encoding="utf-8")
    assert "if not (dock_error := self._status.dock_error_status):" not in source
    assert "dock_error_is_resolvable(dock_error)" in source


def test_binary_state_keeps_missing_fields_unknown(task_state):
    """A field the device never sent must read as unknown, not as off."""
    assert task_state.binary_state(None) is None
    # `in_cleaning_is_active(None)` documents "missing -> unknown binary sensor".
    assert task_state.binary_state(task_state.in_cleaning_is_active(None)) is None


def test_binary_state_maps_reported_values_to_on_and_off(task_state):
    """Reported values keep their on/off meaning, including the -1 sentinel."""
    assert task_state.binary_state(True) is True
    assert task_state.binary_state(1) is True
    assert task_state.binary_state(False) is False
    assert task_state.binary_state(0) is False
    assert task_state.binary_state(task_state.in_cleaning_is_active(-1)) is False


def test_the_binary_sensor_platform_keeps_unknown_as_unknown():
    """`bool(value_fn(...))` would turn a missing field into "off"."""
    source = (
        Path(__file__).parents[1]
        / "custom_components"
        / "roborock_deebot"
        / "binary_sensor.py"
    ).read_text(encoding="utf-8")
    assert "bool(self.entity_description.value_fn(data))" not in source
    assert "binary_state(self.entity_description.value_fn(data))" in source
