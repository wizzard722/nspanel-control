"""Buttons of the NSPanel Control integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import NSPanelEntity
from .models import NSPanelConfigEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NSPanelConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons of a panel."""
    async_add_entities([ResyncButton(entry.runtime_data, "resync")])


class ResyncButton(NSPanelEntity, ButtonEntity):
    """Send all settings to the panel again."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        await self.coordinator.async_resync()
