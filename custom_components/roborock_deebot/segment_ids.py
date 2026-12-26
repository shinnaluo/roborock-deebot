"""Parsing helpers for the segment ids the vacuum card hands back.

The V1 robots identify a room as ``<map flag>_<room id>`` while the newer
chassis only carry the room id, so three places in ``vacuum.py`` parse the
same strings. They used to do it inline with a bare ``int()``, which let a
``ValueError`` escape instead of the translated "invalid segment ID" error the
Q7 path already raised. Keeping the parsing here makes it testable without a
Home Assistant install.
"""

from __future__ import annotations


class InvalidSegmentId(ValueError):
    """Raised when a segment id cannot be turned into numbers."""

    def __init__(self, segment_id: str) -> None:
        """Record the offending segment id along with the message."""
        super().__init__(f"{segment_id!r} is not a valid segment id")
        self.segment_id = segment_id


def _to_int(text: str) -> int:
    """Convert plain digits only, refusing the underscores ``int()`` allows.

    ``int("1_17")`` is 117 in Python, so a V1 style ``1_17`` would silently
    become room 117 on the chassis that only takes room ids, and ``1_2_3``
    would become map 1 room 23. Both are garbage the caller cannot have meant.
    """
    candidate = text.strip()
    digits = candidate[1:] if candidate[:1] in {"+", "-"} else candidate
    if not digits.isdigit():
        raise ValueError(text)
    return int(candidate)


def format_segment_id(map_flag: int, room_id: int) -> str:
    """Build the id V1 robots and the area mapping use for a room."""
    return f"{map_flag}_{room_id}"


def parse_segment_id(segment_id: str) -> tuple[int, int]:
    """Split a V1 ``<map flag>_<room id>`` segment id into its two numbers."""
    map_flag_str, separator, room_id_str = str(segment_id).partition("_")
    if not separator:
        raise InvalidSegmentId(str(segment_id))
    try:
        return _to_int(map_flag_str), _to_int(room_id_str)
    except ValueError as err:
        raise InvalidSegmentId(str(segment_id)) from err


def parse_room_id(segment_id: str) -> int:
    """Turn a room-only segment id into the number the newer chassis expect."""
    try:
        return _to_int(str(segment_id))
    except ValueError as err:
        raise InvalidSegmentId(str(segment_id)) from err
