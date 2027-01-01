"""Vacuum entity for Narwal robots."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from homeassistant.components.vacuum import (
    StateVacuumEntity,
    VacuumActivity,
    VacuumEntityFeature,
)
from homeassistant.exceptions import ServiceValidationError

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
_PAUSABLE_CODES = _CLEANING_CODES | _RETURNING_CODES
_DOCKED_CODES = {100, 500, 903}
_IDLE_CODE = 100
_START_CLEAN_KEYS: frozenset[str] = frozenset({"clean_order", "floor_type", "quick"})


def _parse_int_list(value: Any, field_name: str) -> list[int] | None:
    """Validate an optional list of integers for start_clean parameters."""
    if value is None:
        return None
    if not isinstance(value, list) or any(
        isinstance(item, bool) or not isinstance(item, int) for item in value
    ):
        msg = f"start_clean parameter '{field_name}' must be a list of integers"
        raise ServiceValidationError(msg)
    return list(value)


def _parse_start_clean_params(
    params: dict[str, Any] | list[Any] | None,
) -> tuple[list[int] | None, list[int] | None, bool]:
    """Validate start_clean shortcut parameters before sending a command."""
    if params is None:
        return None, None, False
    if not isinstance(params, Mapping):
        msg = "start_clean params must be a mapping"
        raise ServiceValidationError(msg)
    unknown_keys = sorted(str(key) for key in params if key not in _START_CLEAN_KEYS)
    if unknown_keys:
        msg = f"Unsupported start_clean parameter(s): {', '.join(unknown_keys)}"
        raise ServiceValidationError(msg)
    clean_order = _parse_int_list(params.get("clean_order"), "clean_order")
    floor_type = _parse_int_list(params.get("floor_type"), "floor_type")
    quick_raw = params.get("quick", False)
    if quick_raw is None:
        quick = False
    elif isinstance(quick_raw, bool):
        quick = quick_raw
    else:
        msg = "start_clean parameter 'quick' must be a boolean"
        raise ServiceValidationError(msg)
    return clean_order, floor_type, quick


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

    @property
    def activity(self) -> VacuumActivity | None:
        """Return the current vacuum activity."""
        state = self.coordinator.data
        if state is None:
            return None
        code = state.robot_status
        if state.error_code and code not in _CLEANING_CODES:
            result = VacuumActivity.ERROR
        elif code in _CLEANING_CODES:
            result = VacuumActivity.CLEANING
        elif code in _PAUSED_CODES:
            result = VacuumActivity.PAUSED
        elif code in _RETURNING_CODES:
            result = VacuumActivity.RETURNING
        elif code in _DOCKED_CODES:
            result = (
                VacuumActivity.IDLE
                if state.station_contact is False and code == _IDLE_CODE
                else VacuumActivity.DOCKED
            )
        else:
            result = VacuumActivity.IDLE
        return result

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
        if state is not None:
            if state.robot_status in _PAUSABLE_CODES:
                return
            if state.robot_status in _PAUSED_CODES:
                await self.coordinator.async_send_action(
                    "resume", self.coordinator.ws.pause_or_resume()
                )
                return
        await self.coordinator.async_send_action(
            "start", self.coordinator.ws.start_clean()
        )

    async def async_pause(self) -> None:
        """Pause the current task only when the robot is in a pausable state."""
        state = self.coordinator.data
        if state is None or state.robot_status not in _PAUSABLE_CODES:
            return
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
        if command == "start_clean":
            clean_order, floor_type, quick = _parse_start_clean_params(params)
            await self.coordinator.async_send_action(
                command,
                self.coordinator.ws.start_clean(
                    clean_order=clean_order,
                    floor_type=floor_type,
                    quick=quick,
                ),
            )
            return
        param_dict = params if isinstance(params, dict) else {}
        if command == "wash_mop":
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
