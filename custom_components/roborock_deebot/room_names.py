"""Resolve the room names shown in the Roborock app to segment ids.

Kept free of device and coordinator objects so the parsing rules (``"客厅,厨房"``
strings, numeric ids, unknown rooms) can be unit tested without a vacuum.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from homeassistant.util import slugify


class UnknownRoomError(ValueError):
    """A room name that the current map does not contain."""

    def __init__(self, unknown: list[str], known: list[str]) -> None:
        """Keep the offending names next to the ones the map does have."""
        self.unknown = unknown
        self.known = known
        known_text = ", ".join(known) or "none"
        super().__init__(
            f"Unknown room(s): {', '.join(unknown)}. Known rooms: {known_text}"
        )


def split_rooms(rooms: str | Iterable[str | int]) -> list[str]:
    """Normalise the service input into a list of room references."""
    if isinstance(rooms, str):
        return [room.strip() for room in rooms.split(",") if room.strip()]
    return [str(room).strip() for room in rooms if str(room).strip()]


def resolve_rooms(
    rooms: str | Iterable[str | int], room_mapping: Mapping[int, str]
) -> list[int]:
    """Return the segment ids for the given room names or numeric ids.

    Names are matched case/space insensitively against the app's room names;
    anything that is not a known name is accepted as a literal segment id when
    it is numeric, and reported as unknown otherwise.
    """
    name_to_segment = {
        slugify(name): segment_id
        for segment_id, name in room_mapping.items()
        if name
    }
    known = sorted(name for name in room_mapping.values() if name)

    segments: list[int] = []
    unknown: list[str] = []
    for room in split_rooms(rooms):
        segment_id = name_to_segment.get(slugify(room))
        if segment_id is not None:
            segments.append(segment_id)
        elif room.isdigit():
            segments.append(int(room))
        else:
            unknown.append(room)

    if unknown:
        raise UnknownRoomError(unknown, known)
    return segments
