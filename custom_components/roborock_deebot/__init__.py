"""The Roborock component."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from pathlib import Path

from roborock import RoborockException
from roborock.exceptions import RoborockInvalidCredentials
from roborock.web_api import RoborockApiClient
from roborock.version_1_apis import RoborockMqttClientV1 as RoborockMqttClient
from roborock.version_1_apis import RoborockLocalClientV1 as RoborockLocalClient
from roborock.containers import HomeData, HomeDataProduct, UserData

try:  # python-roborock >= 2.55 moved the discovery protocol out of roborock.protocol
    from roborock.broadcast_protocol import RoborockProtocol
except ImportError:  # pragma: no cover - legacy python-roborock
    from roborock.protocol import RoborockProtocol

from homeassistant.util import slugify

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)
from .const import (
    CONF_CLOUD_INTEGRATION,
    CONF_HOME_DATA,
    CONF_INCLUDE_SHARED,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PLATFORMS,
    VACUUM,
)
from .coordinator import RoborockDataUpdateCoordinator
from .domain import EntryData
from .roborock_typing import ConfigEntryData, DeviceNetwork, RoborockHassDeviceInfo
from .store import LocalCalendarStore, STORAGE_PATH

SCAN_INTERVAL = timedelta(seconds=30)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up roborock from a config entry."""
    _LOGGER.debug("Integration async setup entry: %s", entry.as_dict())
    hass.data.setdefault(DOMAIN, {})

    data: ConfigEntryData = entry.data
    user_data = UserData.from_dict(data.get("user_data"))
    base_url = data.get("base_url")
    username = data.get("username")
    vacuum_options = entry.options.get(VACUUM, {})
    integration_options = entry.options.get(DOMAIN, {})
    cloud_integration = integration_options.get(CONF_CLOUD_INTEGRATION, False)
    scan_interval = integration_options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    include_shared = (
        vacuum_options.get(CONF_INCLUDE_SHARED, True)
    )

    device_network = data.get("device_network", {})
    try:
        api_client = RoborockApiClient(username, base_url)
        _LOGGER.debug("Requesting home data")
        home_data = await api_client.get_home_data(user_data)
        hass.config_entries.async_update_entry(
            entry, data={CONF_HOME_DATA: home_data.as_dict(), **data}
        )
        if home_data is None:
            raise ConfigEntryError("Missing home data. Could not found it in cache")
    except RoborockInvalidCredentials as e:
        # The token was rejected: fall back to cached home data would only keep
        # running on stale data, so hand over to the reauth flow instead.
        raise ConfigEntryAuthFailed(
            "Roborock account token is no longer valid"
        ) from e
    except Exception as e:
        conf_home_data = data.get("home_data")
        home_data = HomeData.from_dict(conf_home_data) if conf_home_data else None
        if home_data is None:
            raise e

    _LOGGER.debug("Got home data %s", home_data)

    platforms = [platform for platform in PLATFORMS if entry.options.get(platform, True)]

    entry_data: EntryData = hass.data.setdefault(DOMAIN, {}).setdefault(
        entry.entry_id,
        EntryData(devices={}, platforms=platforms)
    )
    devices_entry_data = entry_data["devices"]

    devices = (
        home_data.devices + home_data.received_devices
        if include_shared
        else home_data.devices
    )
    if not cloud_integration:
        devices_without_ip = [_device for _device in devices if _device.duid not in device_network]
        if len(devices_without_ip) > 0:
            device_network.update(await get_local_devices_info())

    # Cloud clients are kept per device so a robot that is not reachable on the
    # LAN can be retried through MQTT instead of failing the whole entry.
    fallback_clients: dict[str, RoborockMqttClient] = {}
    device_errors: dict[str, str] = {}

    for _device in devices:
        device_id = _device.duid
        try:
            product: HomeDataProduct | None = next(
                (
                    product
                    for product in home_data.products
                    if product.id == _device.product_id
                ),
                None,
            )
            if product is None:
                # Newer models are sometimes missing from the product list. Keep
                # the device: capability checks no longer rely on the model name.
                _LOGGER.warning(
                    "Unknown product id %s for device %s, continuing without a model",
                    _device.product_id,
                    device_id,
                )

            device_info = RoborockHassDeviceInfo(
                device=_device,
                model=product.model if product else "",
            )

            map_client = await hass.async_add_executor_job(RoborockMqttClient, user_data, device_info)

            main_client = map_client
            if not cloud_integration:
                host: str | None = None
                try:
                    network = device_network.get(device_id)
                    if network is None:
                        networking = await map_client.get_networking()
                        network = DeviceNetwork(ip=networking.ip, mac="")
                        device_network[device_id] = network
                        hass.config_entries.async_update_entry(
                            entry, data={"device_network": device_network, **data}
                        )
                    host = network.get("ip")
                except (RoborockException, asyncio.TimeoutError) as err:
                    _LOGGER.warning(
                        "Could not resolve the local address of %s (%s), using the cloud",
                        device_id,
                        err,
                    )

                if host:
                    device_info.host = host
                    main_client = RoborockLocalClient(device_info)
                    fallback_clients[device_id] = map_client
            data_coordinator = RoborockDataUpdateCoordinator(
                hass,
                main_client,
                map_client,
                device_info,
                home_data.rooms,
                scan_interval=scan_interval,
            )
            path = Path(hass.config.path(STORAGE_PATH.format(key=f"{DOMAIN}.{entry.entry_id}.{slugify(device_id)}")))
            devices_entry_data[device_id] = {
                "coordinator": data_coordinator,
                "calendar": LocalCalendarStore(hass, path)
            }
        except (RoborockException, asyncio.TimeoutError) as err:
            _LOGGER.warning("Failing setting up device %s", device_id, exc_info=True)
            device_errors[device_id] = str(err) or type(err).__name__

    await asyncio.gather(
        *(
            device_entry_data["coordinator"].async_config_entry_first_refresh()
            for device_entry_data in devices_entry_data.values()
        ),
        return_exceptions=True
    )

    # A robot that cannot be reached over the LAN (blocked broadcast, VLAN, or a
    # model that does not answer locally) can still be driven through the cloud
    # MQTT channel. Try that once before giving up on the entry.
    for device_id, device_entry_data in list(devices_entry_data.items()):
        coordinator = device_entry_data["coordinator"]
        cloud_client = fallback_clients.get(device_id)
        if coordinator.last_update_success or cloud_client is None:
            continue
        _LOGGER.warning(
            "Local connection to %s failed (%s); retrying through the cloud",
            device_id,
            coordinator.last_exception,
        )
        cloud_coordinator = RoborockDataUpdateCoordinator(
            hass,
            cloud_client,
            cloud_client,
            coordinator.device_info,
            home_data.rooms,
            scan_interval=scan_interval,
        )
        await cloud_coordinator.async_refresh()
        if cloud_coordinator.last_update_success:
            _LOGGER.warning(
                "Device %s is now controlled through the cloud. Turn on 'cloud integration' "
                "in the integration options to skip the local attempt next time.",
                device_id,
            )
            await coordinator.async_release()
            device_entry_data["coordinator"] = cloud_coordinator
        else:
            await cloud_coordinator.async_release()

    success_coordinators = []
    for device_id, device_entry_data in list(devices_entry_data.items()):
        _coordinator = device_entry_data["coordinator"]
        if not _coordinator.last_update_success:
            await _coordinator.async_release()
            device_errors[device_id] = str(_coordinator.last_exception) or "unreachable"
            # Drop the device instead of leaving a None entry behind, otherwise the
            # platform setup would crash on the unreachable device.
            devices_entry_data.pop(device_id, None)
        else:
            success_coordinators.append(_coordinator)

    if len(success_coordinators) == 0:
        detail = "; ".join(f"{key}: {value}" for key, value in device_errors.items()) or "no devices found in the account"
        raise ConfigEntryNotReady(
            "No Roborock device could be reached, locally or through the cloud "
            f"({detail}). Check that Home Assistant can reach the robot on TCP 58867, "
            "or turn on 'cloud integration' in the integration options."
        )

    await hass.config_entries.async_forward_entry_setups(entry, platforms)

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def get_local_devices_info() -> dict[str, DeviceNetwork]:
    """Get local device info."""
    discovered_devices = await RoborockProtocol(timeout=10).discover()

    devices_network = {
        discovered_device.duid: DeviceNetwork(ip=discovered_device.ip, mac="")
        for discovered_device in discovered_devices
    }

    return devices_network


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Handle removal of an entry."""
    data: EntryData = hass.data[DOMAIN].get(
        entry.entry_id
    )
    unloaded = all(
        await asyncio.gather(
            *[
                hass.config_entries.async_forward_entry_unload(entry, platform)
                for platform in data.get("platforms")
            ]
        )
    )
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
        for device_entry_data in data.get("devices").values():
            await device_entry_data["coordinator"].async_release()

    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await async_unload_entry(hass, entry)
    await async_setup_entry(hass, entry)
