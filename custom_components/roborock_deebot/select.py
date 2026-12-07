"""Support for Roborock select."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass

from roborock.roborock_message import RoborockDataProtocol

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify
from roborock.command_cache import CacheableAttribute
from roborock.containers import Status
from roborock.exceptions import RoborockException
from roborock.roborock_typing import RoborockCommand

from . import EntryData, RoborockHassDeviceInfo
from .capabilities import dust_collection_code, map_labels
from .const import DOMAIN
from .coordinator import RoborockDataUpdateCoordinator
from .device import RoborockCoordinatedEntity

_LOGGER = logging.getLogger(__name__)

# Values from RoborockDockDustCollectionModeCode. Keeping the mapping here means
# the select works even when the pinned python-roborock does not know a mode.
DUST_COLLECTION_MODES: dict[str, int] = {
    "smart": 0,
    "light": 1,
    "balanced": 2,
    "max": 4,
}


@dataclass
class RoborockSelectDescriptionMixin:
    """Define an entity description mixin for select entities."""

    api_command: RoborockCommand
    value_fn: Callable[[Status], str]
    options_lambda: Callable[[Status], list[str]]
    option_lambda: Callable[[tuple[str, Status]], list[int]]


@dataclass
class RoborockSelectDescription(
    SelectEntityDescription, RoborockSelectDescriptionMixin
):
    """Class to describe an Roborock select entity."""

    protocol_listener: RoborockDataProtocol | None = None



SELECT_DESCRIPTIONS: list[RoborockSelectDescription] = [
    RoborockSelectDescription(
        key="water_box_mode",
        translation_key="mop_intensity",
        api_command=RoborockCommand.SET_WATER_BOX_CUSTOM_MODE,
        value_fn=lambda data: data.water_box_mode.name if data and data.water_box_mode else None,
        options_lambda=lambda data: data.water_box_mode.keys() if data and data.water_box_mode else None,
        option_lambda=lambda data: [
            v for k, v in data[1].water_box_mode.items() if k == data[0]
        ],
        protocol_listener=RoborockDataProtocol.WATER_BOX_MODE
    ),
    RoborockSelectDescription(
        key="mop_mode",
        translation_key="mop_mode",
        api_command=RoborockCommand.SET_MOP_MODE,
        value_fn=lambda data: data.mop_mode.name if data and data.mop_mode else None,
        options_lambda=lambda data: data.mop_mode.keys() if data and data.mop_mode else None,
        option_lambda=lambda data: [
            v for k, v in data[1].mop_mode.items() if k == data[0]
        ],
    ),
]


async def _async_supports_dust_collection(
    coordinator: RoborockDataUpdateCoordinator,
) -> bool:
    """Ask the device whether it can report a dock dust collection mode."""
    try:
        value = await coordinator.api.cache.get(
            CacheableAttribute.dust_collection_mode
        ).async_value()
    except (RoborockException, AttributeError, TypeError, asyncio.TimeoutError):
        return False
    return dust_collection_code(value) is not None


async def async_setup_entry(
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Roborock select platform."""
    domain_data: EntryData = hass.data[DOMAIN][
        config_entry.entry_id
    ]
    entities: list[SelectEntity] = []
    for _device_id, device_entry_data in domain_data.get("devices").items():
        coordinator = device_entry_data["coordinator"]
        device_info = coordinator.data
        unique_id = slugify(device_info.device.duid)
        device_prop = device_info.props
        if device_prop:
            for description in SELECT_DESCRIPTIONS:
                if description.options_lambda(device_prop.status) is not None:
                    entities.append(
                        RoborockSelectEntity(
                            f"{description.key}_{unique_id}",
                            device_info,
                            coordinator,
                            description,
                        )
                    )
        else:
            _LOGGER.warning("Failed setting up selects: No Roborock data")

        if await _async_supports_dust_collection(coordinator):
            entities.append(
                RoborockDustCollectionModeSelect(
                    f"dust_collection_mode_{unique_id}", device_info, coordinator
                )
            )

        if device_info.map_mapping:
            entities.append(
                RoborockSelectedMapSelect(
                    f"selected_map_{unique_id}", device_info, coordinator
                )
            )
    async_add_entities(entities)


class RoborockSelectEntity(RoborockCoordinatedEntity, SelectEntity):
    """A class to let you set options on a Roborock vacuum where the potential options are fixed."""

    entity_description: RoborockSelectDescription

    def __init__(
            self,
            unique_id: str,
            device_info: RoborockHassDeviceInfo,
            coordinator: RoborockDataUpdateCoordinator,
            entity_description: RoborockSelectDescription,
    ) -> None:
        """Create a select entity."""
        self.entity_description = entity_description
        self._attr_options = self.entity_description.options_lambda(
            device_info.props.status
        )
        super().__init__(device_info, coordinator, unique_id)
        if (protocol := self.entity_description.protocol_listener) is not None:
            self.api.add_listener(protocol, self._update_from_listener, self.api.cache)

    async def async_select_option(self, option: str) -> None:
        """Set the option."""
        await self.send(
            self.entity_description.api_command,
            self.entity_description.option_lambda((option, self._device_status)),
        )

    @property
    def current_option(self) -> str | None:
        """Get the current status of the select entity from device_status."""
        return self.entity_description.value_fn(self._device_status)


class RoborockDustCollectionModeSelect(RoborockCoordinatedEntity, SelectEntity):
    """Choose how the dock empties the dustbin."""

    _attr_translation_key = "dust_collection_mode"
    _attr_icon = "mdi:delete-variant"

    def __init__(
            self,
            unique_id: str,
            device_info: RoborockHassDeviceInfo,
            coordinator: RoborockDataUpdateCoordinator,
    ) -> None:
        """Create the dock dust collection mode select."""
        super().__init__(device_info, coordinator, unique_id)

    @property
    def options(self) -> list[str]:
        """Return the available dust collection modes."""
        return list(DUST_COLLECTION_MODES)

    @property
    def current_option(self) -> str | None:
        """Return the mode the dock currently uses."""
        mode = dust_collection_code(
            self.api.cache.get(CacheableAttribute.dust_collection_mode).value
        )
        for name, code in DUST_COLLECTION_MODES.items():
            if code == mode:
                return name
        return None

    async def async_select_option(self, option: str) -> None:
        """Set the dust collection mode."""
        code = DUST_COLLECTION_MODES.get(option)
        if code is None:
            raise HomeAssistantError(f"Unknown dust collection mode: {option}")
        await self.send(RoborockCommand.SET_DUST_COLLECTION_MODE, {"mode": code})


class RoborockSelectedMapSelect(RoborockCoordinatedEntity, SelectEntity):
    """Switch the robot between the maps it has stored."""

    _attr_translation_key = "selected_map"
    _attr_icon = "mdi:map"

    def __init__(
            self,
            unique_id: str,
            device_info: RoborockHassDeviceInfo,
            coordinator: RoborockDataUpdateCoordinator,
    ) -> None:
        """Create the map select."""
        super().__init__(device_info, coordinator, unique_id)

    @property
    def options(self) -> list[str]:
        """Return the stored map names."""
        return list(map_labels(self._device_info.map_mapping))

    @property
    def current_option(self) -> str | None:
        """Return the map the robot is currently using."""
        current = self._device_status.current_map
        if current is None:
            return None
        for label, flag in map_labels(self._device_info.map_mapping).items():
            if flag == current:
                return label
        return None

    async def async_select_option(self, option: str) -> None:
        """Load another stored map."""
        flag = map_labels(self._device_info.map_mapping).get(option)
        if flag is None:
            raise HomeAssistantError(f"Unknown map: {option}")
        await self.send(RoborockCommand.LOAD_MULTI_MAP, [flag])
