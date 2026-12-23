"""Sensors of the NSPanel Control integration."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import NSPanelEntity
from .models import NSPanelConfigEntry

PARALLEL_UPDATES = 0

COMPATIBILITY_OPTIONS = [
    "unknown",
    "compatible",
    "firmware_unknown",
    "firmware_outdated",
    "integration_outdated",
    "api_unsupported",
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NSPanelConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a panel."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            ProfileSensor(coordinator, "profile"),
            CompatibilitySensor(coordinator, "compatibility"),
            LastSettingsSensor(coordinator, "last_settings_sent"),
        ]
    )


class ProfileSensor(NSPanelEntity, SensorEntity):
    """The profile the panel uses."""

    @property
    def native_value(self) -> str | None:
        return self.coordinator.profiles.name(self.coordinator.profile_id) or None


class CompatibilitySensor(NSPanelEntity, SensorEntity):
    """Whether firmware and integration speak the same API version."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_options = COMPATIBILITY_OPTIONS

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return self.coordinator.compatibility


class LastSettingsSensor(NSPanelEntity, SensorEntity):
    """When the settings were last sent to the panel."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_settings_sent
