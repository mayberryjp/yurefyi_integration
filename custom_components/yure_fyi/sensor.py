"""Sensors for latest matching earthquakes."""

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_ANY_PREFECTURE, CONF_LARGE, CONF_PREFECTURES, CONF_THRESHOLD, DEFAULT_THRESHOLD, DOMAIN, PREFECTURES
from .model import latest


async def async_setup_entry(hass, entry, async_add_entities):
    settings = dict(entry.data)
    settings.update(entry.options)
    selections = list(settings.get(CONF_PREFECTURES, []))
    if settings.get(CONF_ANY_PREFECTURE, False):
        selections.append("any")
    if settings.get(CONF_LARGE, True):
        selections.append("large")
    registry = er.async_get(hass)
    active_ids = {f"{entry.entry_id}_{selection}" for selection in selections}
    for existing in er.async_entries_for_config_entry(registry, entry.entry_id):
        if existing.domain == "sensor" and existing.platform == DOMAIN and existing.unique_id not in active_ids:
            registry.async_remove(existing.entity_id)
    async_add_entities(YureFyiSensor(entry.runtime_data, entry.entry_id, selection, settings.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)) for selection in selections)


class YureFyiSensor(CoordinatorEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:earth"

    def __init__(self, coordinator, entry_id, selection, threshold):
        super().__init__(coordinator)
        self.selection = selection
        self.threshold = threshold
        self._attr_unique_id = f"{entry_id}_{selection}"
        name = PREFECTURES.get(selection, {"any": "Any prefecture", "large": "Large earthquake"}.get(selection))
        self._attr_name = f"Yure FYI {name}"

    @property
    def earthquake(self):
        return latest(self.coordinator.data, self.selection, self.threshold)

    @property
    def native_value(self):
        quake = self.earthquake
        return datetime.fromisoformat(quake["occurred_at"].replace("Z", "+00:00")) if quake else None

    @property
    def extra_state_attributes(self):
        quake = self.earthquake
        if quake is None:
            return {"selection": self.selection}
        return {
            "selection": self.selection,
            "event_id": quake["id"],
            "revision": quake["revision"],
            "epicenter": quake["epicenter"],
            "magnitude": quake["magnitude"],
            "observed_shindo": quake["observed_prefectures"].get(self.selection),
            "max_shindo": quake["max_shindo"],
            "observed_prefectures": quake["observed_prefectures"],
            "updated_at": quake["updated_at"],
        }
