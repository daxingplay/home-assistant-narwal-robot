"""Diagnostics support for the Narwal Robot integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data

from .const import (
    CONF_DEVICE_ID,
    CONF_EMAIL,
    CONF_MOBILE,
    CONF_PASSWORD,
    CONF_ROBOT_ID,
    DOMAIN,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .coordinator import NarwalRobotCoordinator

TO_REDACT: frozenset[str] = frozenset(
    {
        CONF_PASSWORD,
        CONF_MOBILE,
        CONF_EMAIL,
        CONF_DEVICE_ID,
        CONF_ROBOT_ID,
        "deviceId",
        "robotId",
        "robot_uuid",
        "robotUuid",
        "machine_id",
        "machineId",
        "sn_number",
        "snNumber",
        "sn",
        "token",
        "access_token",
        "accessToken",
        "refresh_token",
        "refreshToken",
        "uuid",
        "user_uuid",
        "userId",
        "user_id",
    }
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics for a Narwal Robot config entry."""
    coordinator: NarwalRobotCoordinator = hass.data[DOMAIN][entry.entry_id]
    poll_interval = (
        int(coordinator.update_interval.total_seconds())
        if coordinator.update_interval is not None
        else None
    )
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "coordinator": {
            "ws_connected": coordinator.ws.connected,
            "poll_interval": poll_interval,
            "last_update_success": coordinator.last_update_success,
        },
        "device": {
            "name": coordinator.device.name,
            "model": coordinator.device.model,
            "firmware_version": coordinator.device.firmware_version,
            "inner_firmware_version": coordinator.device.inner_firmware_version,
            "raw": async_redact_data(coordinator.device.raw, TO_REDACT),
        },
        "state": (
            async_redact_data(coordinator.data.raw, TO_REDACT)
            if coordinator.data is not None
            else None
        ),
    }
