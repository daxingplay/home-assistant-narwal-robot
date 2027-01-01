"""The Narwal Robot Home Assistant integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pynarwalrobot import (
    DEFAULT_AREA_CODE,
    DEFAULT_REGION,
    NarwalAuthError,
    NarwalCloudClient,
    NarwalDevice,
    NarwalError,
)

from .const import (
    CONF_AREA_CODE,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_EMAIL,
    CONF_FIRMWARE_VERSION,
    CONF_INNER_FIRMWARE_VERSION,
    CONF_LOGIN_TYPE,
    CONF_MOBILE,
    CONF_PASSWORD,
    CONF_POLL_INTERVAL,
    CONF_REGION,
    CONF_ROBOT_ID,
    CONF_ROBOT_MODEL,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    LOGIN_TYPE_EMAIL,
)
from .coordinator import NarwalRobotCoordinator
from .helpers import device_metadata_dict, merge_device_metadata

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.VACUUM,
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.SELECT,
]


async def _async_resolve_device(
    hass: HomeAssistant, entry: ConfigEntry, cloud: NarwalCloudClient
) -> NarwalDevice:
    """Refresh device metadata from Narwal cloud, falling back to cached entry data."""
    device_id = entry.data[CONF_DEVICE_ID]
    try:
        devices = await cloud.get_devices()
    except NarwalAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except NarwalError as err:
        _LOGGER.debug(
            "Could not refresh Narwal device metadata on setup, using cached data: %s",
            err,
        )
    else:
        matched = next((d for d in devices if d.device_id == device_id), None)
        if matched is not None:
            merged = merge_device_metadata(entry.data, matched)
            refreshed = device_metadata_dict(merged)
            if any(entry.data.get(k) != v for k, v in refreshed.items()):
                hass.config_entries.async_update_entry(
                    entry, data={**entry.data, **refreshed}
                )
            return merged

    return NarwalDevice(
        device_id=device_id,
        robot_id=entry.data[CONF_ROBOT_ID],
        name=entry.data.get(CONF_DEVICE_NAME, "Narwal Robot"),
        model=entry.data.get(CONF_ROBOT_MODEL, "J1"),
        firmware_version=entry.data.get(CONF_FIRMWARE_VERSION, ""),
        inner_firmware_version=entry.data.get(CONF_INNER_FIRMWARE_VERSION, ""),
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Narwal Robot from a config entry."""
    session = async_get_clientsession(hass)
    login_type = entry.data.get(CONF_LOGIN_TYPE)
    cloud = NarwalCloudClient(
        session,
        region=entry.data.get(CONF_REGION, DEFAULT_REGION),
        mobile=None if login_type == LOGIN_TYPE_EMAIL else entry.data.get(CONF_MOBILE),
        area_code=entry.data.get(CONF_AREA_CODE, DEFAULT_AREA_CODE),
        email=entry.data.get(CONF_EMAIL) if login_type == LOGIN_TYPE_EMAIL else None,
        password=entry.data.get(CONF_PASSWORD),
    )

    device = await _async_resolve_device(hass, entry, cloud)

    poll_interval = int(
        entry.options.get(
            CONF_POLL_INTERVAL,
            entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
        )
    )

    coordinator = NarwalRobotCoordinator(
        hass,
        entry=entry,
        cloud=cloud,
        device=device,
        poll_interval=poll_interval,
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    loaded_options = dict(entry.options)

    async def _async_options_updated(
        cb_hass: HomeAssistant, cb_entry: ConfigEntry
    ) -> None:
        """Reload config entry only when options change."""
        if dict(cb_entry.options) != loaded_options:
            await cb_hass.config_entries.async_reload(cb_entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Narwal Robot config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        return False
    coordinator: NarwalRobotCoordinator | None = hass.data.get(DOMAIN, {}).pop(
        entry.entry_id, None
    )
    if coordinator is not None:
        await coordinator.async_shutdown()
    return True
