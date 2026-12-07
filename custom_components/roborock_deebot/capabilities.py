"""Capability helpers for Roborock devices.

The upstream integration decided what a device could do from its model string,
so every new robot needed a code change before it produced entities. A model
that is newer than the pinned python-roborock simply fell out of the whitelist
and lost its sensors.

These helpers look at what the device actually reports instead: whether it has
a water box, which dock code it is sitting on. New models therefore keep
working, and an unknown dock still exposes the actions that every dock of that
generation has.
"""
from __future__ import annotations

from dataclasses import dataclass

from roborock import RoborockDockTypeCode
from roborock.containers import Status

# Dock codes as reported by the app. python-roborock maps the well known ones to
# an enum; anything newer is coerced to ``RoborockDockTypeCode.unknown``, which
# is why the fallback in ``dock_capabilities`` matters more than the numbers.
DOCK_P30_PRO = 49

_WASH_MOP_DOCKS = {3, 6, 7, 8, 9, 10, 14, 15, 16, 17, 18, DOCK_P30_PRO}
_COLLECT_DUST_DOCKS = {1, 3, 5, 6, 7, 8, 9, 10, 14, 15, 16, 17, 18, DOCK_P30_PRO}
_DRY_MOP_DOCKS = {3, 6, 7, 8, 9, 10, 14, 15, 16, 17, 18, DOCK_P30_PRO}


@dataclass(frozen=True)
class DockCapabilities:
    """What the base station in front of the robot can do."""

    wash_mop: bool = False
    collect_dust: bool = False
    dry_mop: bool = False

    @property
    def present(self) -> bool:
        """Return True when any dock action is available."""
        return self.wash_mop or self.collect_dust or self.dry_mop


NO_DOCK = DockCapabilities()


def _dock_code(dock_type: RoborockDockTypeCode | int | None) -> int | None:
    """Return the raw dock code, or None when the device reported nothing."""
    if dock_type is None:
        return None
    try:
        return int(dock_type)
    except (TypeError, ValueError):
        return None


def dock_capabilities(dock_type: RoborockDockTypeCode | int | None) -> DockCapabilities:
    """Return the base station features for a dock type code."""
    code = _dock_code(dock_type)
    if code is None or code == int(RoborockDockTypeCode.no_dock):
        return NO_DOCK
    if code == int(RoborockDockTypeCode.unknown):
        # A dock newer than the pinned python-roborock knows about; the release
        # generation of these (P30 Pro reports 49) washes, empties and dries.
        # Exposing the actions is better than silently dropping the buttons.
        return DockCapabilities(wash_mop=True, collect_dust=True, dry_mop=True)
    capabilities = DockCapabilities(
        wash_mop=code in _WASH_MOP_DOCKS,
        collect_dust=code in _COLLECT_DUST_DOCKS,
        dry_mop=code in _DRY_MOP_DOCKS,
    )
    if capabilities.present:
        return capabilities
    # A positive code we have never seen is a newer dock, not an empty one.
    if code > 0:
        return DockCapabilities(wash_mop=True, collect_dust=True, dry_mop=True)
    return NO_DOCK


def has_mop(status: Status | None) -> bool:
    """Return True when the robot reports mop hardware."""
    if status is None:
        return False
    return status.water_box_status is not None or status.water_box_mode is not None


def has_separate_mop(status: Status | None) -> bool:
    """Return True when the mop is a removable carriage."""
    return status is not None and status.water_box_carriage_status is not None


def map_labels(map_mapping: dict[int, str] | None) -> dict[str, int]:
    """Return label -> map flag, disambiguating duplicate map names."""
    labels: dict[str, int] = {}
    if not map_mapping:
        return labels
    for flag, name in sorted(map_mapping.items()):
        label = name or f"Map {flag}"
        if label in labels:
            label = f"{label} ({flag})"
        labels[label] = flag
    return labels


def _unwrap(value: object) -> object:
    """Return the payload of a command response, which may be wrapped in a list."""
    if isinstance(value, (list, tuple)):
        return value[0] if value else None
    return value


def cache_field(value: object, key: str) -> int | None:
    """Read an integer field out of a cached command response."""
    payload = _unwrap(value)
    if not isinstance(payload, dict):
        return None
    field_value = payload.get(key)
    return field_value if isinstance(field_value, int) else None


def dust_collection_code(value: object) -> int | None:
    """Return the dock dust collection mode from a cached response."""
    return cache_field(value, "mode")
