"""Tests for the segment id parsing shared by the three vacuum chassis.

The V1 and Q7 robots key a room as ``<map flag>_<room id>``, the Q10 only
carries the room id, and `vacuum.clean_area` hands whatever the caller wrote
straight to those helpers. Before they were centralised, a malformed id raised
a bare `ValueError` that escaped the service call as an unhandled exception
instead of the translated "invalid segment ID" error.
"""
from __future__ import annotations

import pytest


def test_format_segment_id_matches_what_get_segments_advertises(segment_ids):
    """`async_get_segments` and the area mapping must build the same id."""
    assert segment_ids.format_segment_id(2, 17) == "2_17"


def test_parse_segment_id_round_trips(segment_ids):
    """A formatted id parses back into the numbers it was built from."""
    assert segment_ids.parse_segment_id("2_17") == (2, 17)


@pytest.mark.parametrize("segment_id", ["-1_5", "0_0", " 3_9 "])
def test_parse_segment_id_accepts_what_int_accepts(segment_ids, segment_id):
    """Keep the leniency the previous bare `int()` parsing had."""
    expected = tuple(int(part) for part in segment_id.split("_", maxsplit=1))
    assert segment_ids.parse_segment_id(segment_id) == expected


@pytest.mark.parametrize("segment_id", ["17", "", "1_", "_1", "1_x", "1_2_3", "a_b"])
def test_parse_segment_id_rejects_malformed_ids(segment_ids, segment_id):
    """Everything the old inline parse would have raised on is non-validating."""
    with pytest.raises(segment_ids.InvalidSegmentId) as exc_info:
        segment_ids.parse_segment_id(segment_id)
    assert exc_info.value.segment_id == segment_id


def test_invalid_segment_id_is_a_value_error(segment_ids):
    """Callers still catch a `ValueError` if they were written that way."""
    assert issubclass(segment_ids.InvalidSegmentId, ValueError)


@pytest.mark.parametrize(("segment_id", "expected"), [("17", 17), (" 42 ", 42), ("-3", -3)])
def test_parse_room_id_converts_room_only_ids(segment_ids, segment_id, expected):
    """The Q10 path takes the room id alone."""
    assert segment_ids.parse_room_id(segment_id) == expected


@pytest.mark.parametrize("segment_id", ["1_17", "", "x", "1.5"])
def test_parse_room_id_rejects_non_numeric_ids(segment_ids, segment_id):
    """A V1-style id or junk must not reach the Q10 command path."""
    with pytest.raises(segment_ids.InvalidSegmentId) as exc_info:
        segment_ids.parse_room_id(segment_id)
    assert exc_info.value.segment_id == segment_id
