"""Vacuum entity for Narwal robots."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.vacuum import (
    STATE_CLEANING,
    STATE_DOCKED,
    STATE_ERROR,
    STATE_IDLE,
    STATE_PAUSED,
    STATE_RETURNING,
    StateVacuumEntity,
    VacuumEntityFeature,
)

try:
    from homeassistant.components.vacuum import VacuumActivity
except ImportError:  # Home Assistant < 2025.1
    VacuumActivity = None  # type: ignore[assignment,misc]

from .const import DOMAIN
from .entity import NarwalRobotEntity

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import NarwalRobotCoordinator

_CLEANING_CODES = {200, 202, 300, 302, 400, 402, 404, 406, 700, 1000}
_PAUSED_CODES = {201, 301, 303, 401, 403, 405, 407, 601, 701, 902}
_RETURNING_CODES = {600, 901}
_DOCKED_CODES = {100, 500, 903}
_IDLE_CODE = 100


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Narwal vacuum entity."""
    coordinator: NarwalRobotCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NarwalVacuum(coordinator)])


class NarwalVacuum(NarwalRobotEntity, StateVacuumEntity):
    """Representation of a Narwal vacuum/mop robot."""

    _attr_name = None
    _attr_supported_features = (
        VacuumEntityFeature.STATE
        | VacuumEntityFeature.START
        | VacuumEntityFeature.PAUSE
        | VacuumEntityFeature.STOP
        | VacuumEntityFeature.RETURN_HOME
        | VacuumEntityFeature.LOCATE
        | VacuumEntityFeature.SEND_COMMAND
    )

    def __init__(self, coordinator: NarwalRobotCoordinator) -> None:
        """Initialize the vacuum entity."""
        super().__init__(coordinator, "vacuum")

    def _compute_state_str(self) -> str | None:
        state = self.coordinator.data
        if state is None:
            return None
        code = state.robot_status
        if state.error_code and code not in _CLEANING_CODES:
            result = STATE_ERROR
        elif code in _CLEANING_CODES:
            result = STATE_CLEANING
        elif code in _PAUSED_CODES:
            result = STATE_PAUSED
        elif code in _RETURNING_CODES:
            result = STATE_RETURNING
        elif code in _DOCKED_CODES:
            result = (
                STATE_IDLE
                if state.station_contact is False and code == _IDLE_CODE
                else STATE_DOCKED
            )
        else:
            result = STATE_IDLE
        return result

    @property
    def activity(self) -> Any:
        """Return VacuumActivity on Home Assistant 2025.1+."""
        val = self._compute_state_str()
        if val is None or VacuumActivity is None:
            return val
        return VacuumActivity(val)

    @property
    def state(self) -> str | None:
        """Return vacuum state string (compatible across HA versions)."""
        return self._compute_state_str()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional live telemetry attributes."""
        state = self.coordinator.data
        if state is None:
            return {}
        return {
            "robot_status_code": state.robot_status,
            "robot_status_name": state.status_name,
            "clean_mode": state.clean_mode_name,
            "charging": state.charge_status,
            "in_station": state.station_contact,
            "working_progress": state.working_progress,
            "cleaned_area": state.cleaned_area,
            "duration": state.duration,
            "error_code": state.error_code,
            "error_name": state.error_name,
            "clean_order": state.clean_order,
            "humidity": state.humidity,
        }

    async def async_start(self) -> None:
        """Start or resume cleaning."""
        state = self.coordinator.data
        if state is not None and state.robot_status in _PAUSED_CODES:
            await self.coordinator.async_send_action(
                "resume", self.coordinator.ws.pause_or_resume()
            )
            return
        await self.coordinator.async_send_action(
            "start", self.coordinator.ws.start_clean()
        )

    async def async_pause(self) -> None:
        """Pause the current task."""
        await self.coordinator.async_send_action(
            "pause", self.coordinator.ws.pause_or_resume()
        )

    async def async_stop(self, **_kwargs: Any) -> None:
        """Force-stop/cancel the active task."""
        await self.coordinator.async_send_action(
            "stop", self.coordinator.ws.stop_clean()
        )

    async def async_return_to_base(self, **_kwargs: Any) -> None:
        """Recall the robot to the base station."""
        await self.coordinator.async_send_action(
            "return_to_base", self.coordinator.ws.return_to_base()
        )

    async def async_locate(self, **_kwargs: Any) -> None:
        """Trigger the locate chime on the robot."""
        await self.coordinator.async_send_action("locate", self.coordinator.ws.locate())

    async def async_send_command(
        self,
        command: str,
        params: dict[str, Any] | list[Any] | None = None,
        **_kwargs: Any,
    ) -> None:
        """Send a high-level shortcut or raw /pita/... WebSocket service command."""
        param_dict = params if isinstance(params, dict) else {}
        if command == "start_clean":
            await self.coordinator.async_send_action(
                command,
                self.coordinator.ws.start_clean(
                    clean_order=param_dict.get("clean_order"),
                    floor_type=param_dict.get("floor_type"),
                    quick=bool(param_dict.get("quick", False)),
                ),
            )
        elif command == "wash_mop":
            await self.coordinator.async_send_action(
                command, self.coordinator.ws.wash_mop()
            )
        elif command == "build_map":
            await self.coordinator.async_send_action(
                command, self.coordinator.ws.build_map()
            )
        elif command == "reboot":
            await self.coordinator.async_send_action(
                command, self.coordinator.ws.reboot()
            )
        else:
            await self.coordinator.async_send_action(
                command, self.coordinator.ws.send_command(command, param_dict)
            )
