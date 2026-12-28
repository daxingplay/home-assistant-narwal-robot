"""Button entities for Narwal robots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory

from .const import DOMAIN
from .entity import NarwalRobotEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import NarwalRobotCoordinator


@dataclass(frozen=True)
class NarwalButtonSpec:
    """Bind a ButtonEntityDescription to its press handler."""

    description: ButtonEntityDescription
    press_fn: Callable[[NarwalRobotCoordinator], Any]


BUTTONS: tuple[NarwalButtonSpec, ...] = (
    NarwalButtonSpec(
        description=ButtonEntityDescription(
            key="wash_mop",
            translation_key="wash_mop",
            icon="mdi:water-sync",
        ),
        press_fn=lambda c: c.async_send_action("wash_mop", c.ws.wash_mop()),
    ),
    NarwalButtonSpec(
        description=ButtonEntityDescription(
            key="locate",
            translation_key="locate",
            icon="mdi:map-marker-radius",
        ),
        press_fn=lambda c: c.async_send_action("locate", c.ws.locate()),
    ),
    NarwalButtonSpec(
        description=ButtonEntityDescription(
            key="build_map",
            translation_key="build_map",
            icon="mdi:map-plus",
            entity_category=EntityCategory.CONFIG,
        ),
        press_fn=lambda c: c.async_send_action("build_map", c.ws.build_map()),
    ),
    NarwalButtonSpec(
        description=ButtonEntityDescription(
            key="reboot",
            translation_key="reboot",
            icon="mdi:restart",
            entity_category=EntityCategory.CONFIG,
        ),
        press_fn=lambda c: c.async_send_action("reboot", c.ws.reboot()),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Narwal robot button entities."""
    coordinator: NarwalRobotCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(NarwalButton(coordinator, spec) for spec in BUTTONS)


class NarwalButton(NarwalRobotEntity, ButtonEntity):
    """Representation of a Narwal robot action button."""

    def __init__(
        self,
        coordinator: NarwalRobotCoordinator,
        spec: NarwalButtonSpec,
    ) -> None:
        """Initialize the button entity."""
        super().__init__(coordinator, spec.description.key)
        self.entity_description = spec.description
        self._press_fn = spec.press_fn

    async def async_press(self) -> None:
        """Handle button press."""
        await self._press_fn(self.coordinator)
