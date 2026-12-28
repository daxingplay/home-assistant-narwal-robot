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
from homeassistant.const import PERCENTAGE, UnitOfTime

try:
    from homeassistant.const import UnitOfArea

    UNIT_SQUARE_METERS = UnitOfArea.SQUARE_METERS
except ImportError:  # Home Assistant < 2024.x
    UNIT_SQUARE_METERS = "m²"

from .const import DOMAIN
from .entity import NarwalRobotEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from pynarwalrobot import NarwalRobotState

    from .coordinator import NarwalRobotCoordinator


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
        ),
        value_fn=lambda s: s.status_name,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="clean_mode",
            translation_key="clean_mode",
            icon="mdi:broom",
        ),
        value_fn=lambda s: s.clean_mode_name if s.clean_mode is not None else None,
    ),
    NarwalSensorSpec(
        description=SensorEntityDescription(
            key="error",
            translation_key="error",
            icon="mdi:alert-circle-outline",
        ),
        value_fn=lambda s: s.error_name,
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
            native_unit_of_measurement=UNIT_SQUARE_METERS,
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
