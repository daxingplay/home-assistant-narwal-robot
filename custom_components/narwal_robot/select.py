"""Select entities for Narwal robot voice volume and language."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from pynarwalrobot import LANGUAGE_TYPES, VOLUME_MODES

from .const import DOMAIN
from .entity import NarwalRobotEntity

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import NarwalRobotCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Narwal robot select entities."""
    coordinator: NarwalRobotCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            NarwalVolumeSelect(coordinator),
            NarwalLanguageSelect(coordinator),
        ]
    )


class NarwalVolumeSelect(NarwalRobotEntity, SelectEntity):
    """Select entity for Narwal voice volume."""

    _attr_translation_key = "volume"
    _attr_icon = "mdi:volume-high"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: NarwalRobotCoordinator) -> None:
        """Initialize the volume select entity."""
        super().__init__(coordinator, "volume")
        self._attr_options = list(VOLUME_MODES.values())
        self._label_to_code = {v: k for k, v in VOLUME_MODES.items()}

    @property
    def current_option(self) -> str | None:
        """Return the currently active volume mode."""
        state = self.coordinator.data
        if state is None or state.volume is None:
            return None
        return VOLUME_MODES.get(state.volume)

    async def async_select_option(self, option: str) -> None:
        """Change the robot voice volume mode."""
        code = self._label_to_code[option]
        await self.coordinator.async_send_action(
            "set_volume", self.coordinator.ws.set_volume(code)
        )


class NarwalLanguageSelect(NarwalRobotEntity, SelectEntity):
    """Select entity for Narwal voice language."""

    _attr_translation_key = "language"
    _attr_icon = "mdi:translate"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: NarwalRobotCoordinator) -> None:
        """Initialize the language select entity."""
        super().__init__(coordinator, "language")
        self._attr_options = list(LANGUAGE_TYPES.values())
        self._label_to_code = {v: k for k, v in LANGUAGE_TYPES.items()}

    @property
    def current_option(self) -> str | None:
        """Return the currently active voice language."""
        state = self.coordinator.data
        if state is None or state.language is None:
            return None
        return LANGUAGE_TYPES.get(state.language)

    async def async_select_option(self, option: str) -> None:
        """Change the robot voice language."""
        code = self._label_to_code[option]
        await self.coordinator.async_send_action(
            "set_language", self.coordinator.ws.set_language(code)
        )
