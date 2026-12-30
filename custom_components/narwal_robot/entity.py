"""Shared base entity for the Narwal Robot integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NarwalRobotCoordinator


class NarwalRobotEntity(CoordinatorEntity[NarwalRobotCoordinator]):
    """Base entity representing a Narwal robot feature."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: NarwalRobotCoordinator, key: str) -> None:
        """Initialize the shared device metadata and unique ID."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device.device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device.device_id)},
            name=coordinator.device.name,
            manufacturer="Narwal",
            model=coordinator.device.model or "J1",
            sw_version=coordinator.device.firmware_version or None,
        )
