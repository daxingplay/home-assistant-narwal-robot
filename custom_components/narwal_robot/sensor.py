"""Sensor entities for Narwal robots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfArea, UnitOfTime
from pynarwalrobot import CLEAN_MODE_NAMES, J1_ERROR_MAP, J1_STATUS_MAP

from .const import DOMAIN
from .entity import NarwalRobotEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from pynarwalrobot import NarwalRobotState

    from .coordinator import NarwalRobotCoordinator

_UNKNOWN_ERROR_STATE = "unknown_error"
_STATUS_OPTIONS: list[str] = sorted(
    {name for code, name in J1_STATUS_MAP.items() if code != 0}
    | {"sweeping", "mopping"}
)
_STATUS_OPTION_SET: frozenset[str] = frozenset(_STATUS_OPTIONS)
_CLEAN_MODE_OPTIONS: list[str] = sorted(set(CLEAN_MODE_NAMES.values()))
_CLEAN_MODE_OPTION_SET: frozenset[str] = frozenset(_CLEAN_MODE_OPTIONS)
_ERROR_OPTIONS: list[str] = sorted(set(J1_ERROR_MAP.values()) | {_UNKNOWN_ERROR_STATE})
_ERROR_OPTION_SET: frozenset[str] = frozenset(_ERROR_OPTIONS)


def _status_value(state: NarwalRobotState) -> str | None:
    """Return a known status enum key, or None when unknown."""
    if state.robot_status == 0:
        return None
    name = state.status_name
    return name if name in _STATUS_OPTION_SET else None


def _clean_mode_value(state: NarwalRobotState) -> str | None:
    """Return a known clean mode enum key, or None when unknown."""
    if state.clean_mode is None:
        return None
    name = state.clean_mode_name
    return name if name in _CLEAN_MODE_OPTION_SET else None


def _error_value(state: NarwalRobotState) -> str:
    """Return a known error enum key, falling back to 'unknown_error'."""
    name = state.error_name
    return name if name in _ERROR_OPTION_SET else _UNKNOWN_ERROR_STATE


@dataclass(frozen=True)
class NarwalSensorSpec:
    """Bind a SensorEntityDescription to its state extraction function."""

    description: SensorEntityDescription
    value_fn: Callable[[NarwalRobotState], Any]


SENSORS: tuple[NarwalSensorSpec, ...] = (
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="battery",
            translation_key="battery",
            device_class=SensorDeviceClass.BATTERY,
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=PERCENTAGE,
        ),
        value_fn=lambda s: s.battery_per,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="status",
            translation_key="status",
            icon="mdi:robot-vacuum",
            device_class=SensorDeviceClass.ENUM,
            options=_STATUS_OPTIONS,
        ),
        value_fn=_status_value,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="clean_mode",
            translation_key="clean_mode",
            icon="mdi:broom",
            device_class=SensorDeviceClass.ENUM,
            options=_CLEAN_MODE_OPTIONS,
        ),
        value_fn=_clean_mode_value,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="error",
            translation_key="error",
            icon="mdi:alert-circle-outline",
            device_class=SensorDeviceClass.ENUM,
            options=_ERROR_OPTIONS,
        ),
        value_fn=_error_value,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="working_progress",
            translation_key="working_progress",
            icon="mdi:progress-check",
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=PERCENTAGE,
        ),
        value_fn=lambda s: s.working_progress,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="cleaned_area",
            translation_key="cleaned_area",
            icon="mdi:texture-box",
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
        ),
        value_fn=lambda s: s.cleaned_area,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="duration",
            translation_key="duration",
            device_class=SensorDeviceClass.DURATION,
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=UnitOfTime.SECONDS,
        ),
        value_fn=lambda s: s.duration,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="clean_water_tank",
            translation_key="clean_water_tank",
            icon="mdi:water",
        ),
        value_fn=lambda s: s.clean_bucket,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="dirty_water_tank",
            translation_key="dirty_water_tank",
            icon="mdi:water-alert",
        ),
        value_fn=lambda s: s.slop_bucket,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="dust_box",
            translation_key="dust_box",
            icon="mdi:delete-outline",
        ),
        value_fn=lambda s: s.dust_box,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Narwal robot sensor entities."""
    coordinator: NarwalRobotCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(NarwalSensor(coordinator, spec) for spec in SENSORS)


class NarwalSensor(NarwalRobotEntity, SensorEntity):
    """Representation of a Narwal robot sensor."""

    def __init__(
        self,
        coordinator: NarwalRobotCoordinator,
        spec: NarwalSensorSpec,
    ) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator, spec.description.key)
        self.entity_description = spec.description
        self._value_fn = spec.value_fn

    @property
    def native_value(self) -> Any:
        """Return the current sensor value."""
        if self.coordinator.data is None:
            return None
        return self._value_fn(self.coordinator.data)
