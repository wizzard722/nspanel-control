"""Base entity of the NSPanel Control integration."""

from __future__ import annotations

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .coordinator import NSPanelCoordinator


class NSPanelEntity(Entity):
    """An entity on the panel's own (ESPHome) device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: NSPanelCoordinator, key: str) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{coordinator.device_id}_{key}"
        self._attr_translation_key = key
        device = dr.async_get(coordinator.hass).async_get(coordinator.device_id)
        self._attr_device_info = DeviceInfo(
            connections=device.connections if device else set(),
            identifiers=device.identifiers if device else set(),
        )

    @property
    def available(self) -> bool:
        return self.coordinator.available

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.coordinator.async_add_listener(self.async_write_ha_state))
