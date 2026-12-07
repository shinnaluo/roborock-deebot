"""Diagnostics support for the Roborock Deebot integration."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .capabilities import dock_capabilities, has_mop, has_separate_mop
from .const import DOMAIN
from .coordinator import RoborockDataUpdateCoordinator

REDACTED = "**REDACTED**"
# Account level secrets: never leave the machine in a diagnostics download.
SENSITIVE_KEYS = {
    "username",
    "password",
    "code",
    "user_data",
    "rriot",
    "rriot_token",
    "token",
    "refresh_token",
    "access_token",
    "email",
}


def _redact(value: Any) -> Any:
    """Recursively remove account credentials from a payload."""
    if isinstance(value, dict):
        return {
            key: (REDACTED if str(key).lower() in SENSITIVE_KEYS else _redact(item))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item) for item in value]
    return value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    domain_data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    devices: list[dict[str, Any]] = []

    for device_id, device_entry_data in (domain_data.get("devices") or {}).items():
        if not device_entry_data:
            continue
        coordinator: RoborockDataUpdateCoordinator = device_entry_data["coordinator"]
        device_info = coordinator.device_info
        props = device_info.props
        status = props.status if props else None
        dock = dock_capabilities(status.dock_type if status else None)
        devices.append(
            {
                "duid": device_id,
                "model": device_info.model,
                "device": device_info.device.as_dict(),
                "props": props.as_dict() if props else None,
                "capabilities": {
                    # Decoded codes; -9999 means the pinned python-roborock does
                    # not know the code yet, which is the signal to map a new model.
                    "dock_type": int(status.dock_type) if status and status.dock_type is not None else None,
                    "water_box_mode": (
                        int(status.water_box_mode) if status and status.water_box_mode is not None else None
                    ),
                    "has_mop": has_mop(status),
                    "has_separate_mop": has_separate_mop(status),
                    "dock_wash_mop": dock.wash_mop,
                    "dock_collect_dust": dock.collect_dust,
                    "dock_dry_mop": dock.dry_mop,
                },
                "room_mapping": device_info.room_mapping,
                "map_mapping": device_info.map_mapping,
                "last_update_success": coordinator.last_update_success,
                "update_interval_seconds": (
                    coordinator.update_interval.total_seconds()
                    if coordinator.update_interval
                    else None
                ),
            }
        )

    return {
        "entry": _redact(dict(entry.data)),
        "options": _redact(dict(entry.options)),
        "devices": devices,
    }
