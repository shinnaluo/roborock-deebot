"""Unit tests for room name resolution."""
from __future__ import annotations

import pytest

from custom_components.roborock_deebot.room_names import (
    UnknownRoomError,
    resolve_rooms,
    split_rooms,
)

ROOMS = {16: "Living Room", 17: "Kitchen", 18: "客厅"}


def test_split_comma_string():
    """A comma separated string is the documented service input."""
    assert split_rooms("客厅, 厨房") == ["客厅", "厨房"]
    assert split_rooms("  ") == []


def test_split_list_and_numbers():
    """Lists and bare numbers are accepted as well."""
    assert split_rooms(["客厅", 17]) == ["客厅", "17"]


def test_resolve_by_name():
    """Names map to the segment ids the app reports."""
    assert resolve_rooms("Living Room", ROOMS) == [16]
    assert resolve_rooms(["Kitchen", "客厅"], ROOMS) == [17, 18]


def test_resolve_is_case_and_space_insensitive():
    """Matching is done on the slug, so casing must not matter."""
    assert resolve_rooms("living room", ROOMS) == [16]
    assert resolve_rooms("LIVING   ROOM", ROOMS) == [16]


def test_numeric_fallback():
    """Raw segment ids stay usable when a room has no name."""
    assert resolve_rooms("16,18", ROOMS) == [16, 18]


def test_unknown_room_reports_known_rooms():
    """A typo must not silently clean the wrong room."""
    with pytest.raises(UnknownRoomError) as err:
        resolve_rooms("客厅,阳台", ROOMS)
    assert err.value.unknown == ["阳台"]
    assert err.value.known == ["Kitchen", "Living Room", "客厅"]
    assert "阳台" in str(err.value)


def test_empty_input_returns_no_segments():
    """Empty input is not an error here; the caller decides what to do."""
    assert resolve_rooms("", ROOMS) == []
    assert resolve_rooms([], ROOMS) == []


def test_empty_room_mapping():
    """Without a map only numeric ids can be resolved."""
    with pytest.raises(UnknownRoomError):
        resolve_rooms("客厅", {})
    assert resolve_rooms("3", {}) == [3]
