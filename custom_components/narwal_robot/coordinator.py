"""DataUpdateCoordinator managing the Narwal encrypted WebSocket connection."""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pynarwalrobot import (
    NarwalAuthError,
    NarwalCloudClient,
    NarwalCommandError,
    NarwalConnectionError,
    NarwalDevice,
    NarwalError,
    NarwalJ1WebSocketClient,
    NarwalRobotState,
)

from .const import DEFAULT_POLL_INTERVAL, DOMAIN, MIN_POLL_INTERVAL

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


class NarwalRobotCoordinator(DataUpdateCoordinator[NarwalRobotState]):
    """Coordinator for live push updates and periodic polling of a Narwal robot."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        entry: ConfigEntry,
        cloud: NarwalCloudClient,
        device: NarwalDevice,
        poll_interval: int = DEFAULT_POLL_INTERVAL,
    ) -> None:
        """Initialize the coordinator and WebSocket client."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{device.device_id}",
            update_interval=timedelta(seconds=max(MIN_POLL_INTERVAL, poll_interval)),
        )
        self.config_entry = entry
        self.cloud = cloud
        self.device = device
        self._last_full_poll = 0.0
        self.ws = NarwalJ1WebSocketClient(
            async_get_clientsession(hass),
            cloud,
            device,
            on_state=self._handle_push_state,
        )

    def _handle_push_state(self, state: NarwalRobotState) -> None:
        """Forward unsolicited /pita/info push updates straight into HA state."""
        self.async_set_updated_data(state)
        if self.update_interval is None:
            return
        now = time.monotonic()
        if now - self._last_full_poll >= self.update_interval.total_seconds():
            self._last_full_poll = now
            self.hass.async_create_task(self.async_request_refresh())

    async def _async_update_data(self) -> NarwalRobotState:
        """Ensure WebSocket is connected and poll /pita/info/all."""
        self._last_full_poll = time.monotonic()
        try:
            if not self.ws.connected:
                await self.ws.connect()
            state = await self.ws.poll_status(timeout=15.0)
        except NarwalAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (NarwalConnectionError, NarwalCommandError, NarwalError) as err:
            await self.ws.disconnect()
            msg = f"Failed to update Narwal robot status: {err}"
            raise UpdateFailed(msg) from err
        else:
            self._last_full_poll = time.monotonic()
            return state

    async def async_send_action(
        self, action_name: str, coro: Any, *, refresh: bool = True
    ) -> dict[str, Any]:
        """Execute a robot command, refresh state, and surface clean HA errors."""
        try:
            result = await coro
        except NarwalAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except NarwalConnectionError as err:
            await self.ws.disconnect()
            msg = f"Narwal action '{action_name}' failed: {err}"
            raise HomeAssistantError(msg) from err
        except NarwalError as err:
            msg = f"Narwal action '{action_name}' failed: {err}"
            raise HomeAssistantError(msg) from err
        if action_name == "reboot":
            await self.ws.disconnect()
            return result
        if refresh:
            await self.async_request_refresh()
        return result

    async def async_shutdown(self) -> None:
        """Close the WebSocket connection on integration unload."""
        await self.ws.disconnect()
        await super().async_shutdown()
