"""Shared feed, persistence and event dispatch."""

from datetime import timedelta
import logging
from typing import Any

import aiohttp
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiClient, ApiError
from .const import (
    CONF_ANY_PREFECTURE, CONF_LARGE, CONF_POLL_INTERVAL, CONF_PREFECTURES,
    CONF_THRESHOLD, DEFAULT_POLL_INTERVAL, DEFAULT_THRESHOLD, DOMAIN, EVENT_EARTHQUAKE,
)
from .model import InvalidData, apply_changes, matches, validate_earthquake

_LOGGER = logging.getLogger(__name__)


class YureFyiCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    def __init__(self, hass, entry, client: ApiClient) -> None:
        interval = entry.options.get(CONF_POLL_INTERVAL, entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL))
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(seconds=interval))
        self.entry = entry
        self.client = client
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.cursor: str | None = None
        self.etag: str | None = None
        self.etag_cursor: str | None = None
        self.quakes: dict[str, dict[str, Any]] = {}

    async def _async_setup(self) -> None:
        saved = await self.store.async_load()
        if saved is not None:
            try:
                if not isinstance(saved, dict) or not isinstance(saved.get("cursor"), str) or not saved["cursor"] or not isinstance(saved.get("earthquakes"), dict):
                    raise InvalidData("Invalid saved state")
                self.cursor = saved["cursor"]
                self.quakes = {key: validate_earthquake(value) for key, value in saved["earthquakes"].items()}
                if any(key != value["id"] for key, value in self.quakes.items()):
                    raise InvalidData("Invalid stored earthquake ID")
            except InvalidData as err:
                raise UpdateFailed(f"Invalid saved state: {err}") from err

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            if self.cursor is None:
                cursor, quakes = await self.client.snapshot()
                await self.store.async_save({"cursor": cursor, "earthquakes": quakes})
                self.cursor, self.quakes = cursor, quakes
                return quakes
            cursor = self.cursor
            quakes = self.quakes
            events = []
            seen = set()
            final_etag = None
            for _ in range(100):
                if cursor in seen:
                    raise InvalidData("Change feed repeated a cursor")
                seen.add(cursor)
                page, etag = await self.client.changes(cursor, self.etag if cursor == self.etag_cursor else None)
                if page is None:
                    break
                quakes, applied = apply_changes(quakes, page["changes"])
                events.extend(applied)
                next_cursor = page["next_cursor"]
                if not page["has_more"]:
                    if next_cursor == cursor:
                        final_etag = etag
                    cursor = next_cursor
                    break
                cursor = next_cursor
            if cursor != self.cursor or events:
                await self.store.async_save({"cursor": cursor, "earthquakes": quakes})
            self.cursor, self.quakes = cursor, quakes
            if page is not None:
                self.etag, self.etag_cursor = final_etag, cursor if final_etag else None
            settings = dict(self.entry.data)
            settings.update(self.entry.options)
            for change_type, quake in events:
                selections = list(settings.get(CONF_PREFECTURES, []))
                if settings.get(CONF_ANY_PREFECTURE, False):
                    selections.append("any")
                if settings.get(CONF_LARGE, True):
                    selections.append("large")
                threshold = settings.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)
                matched = [selection for selection in selections if matches(quake, selection, threshold)]
                if matched:
                    self.hass.bus.async_fire(EVENT_EARTHQUAKE, {
                        "entry_id": self.entry.entry_id,
                        "change_type": change_type,
                        "matched": matched,
                        "earthquake": quake,
                    })
            return quakes
        except (aiohttp.ClientError, TimeoutError, ApiError, InvalidData, ValueError) as err:
            raise UpdateFailed(f"Earthquake update failed: {err}") from err
