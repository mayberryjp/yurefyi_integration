"""Set up Yure FYI and configure monitored selections."""

from typing import Any
from urllib.parse import urlsplit

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ApiClient
from .const import (
    CONF_ANY_PREFECTURE, CONF_API_URL, CONF_LARGE, CONF_POLL_INTERVAL,
    CONF_PREFECTURES, CONF_THRESHOLD, DEFAULT_POLL_INTERVAL, DEFAULT_THRESHOLD,
    DOMAIN, MAX_POLL_INTERVAL, MIN_POLL_INTERVAL, PREFECTURES, SHINDO,
)
from .model import InvalidData, grouped_shindo


def selection_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Required(CONF_PREFECTURES, default=defaults.get(CONF_PREFECTURES, [])): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[selector.SelectOptionDict(value=key, label=label) for key, label in PREFECTURES.items()],
                multiple=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Required(CONF_ANY_PREFECTURE, default=defaults.get(CONF_ANY_PREFECTURE, True)): bool,
        vol.Required(CONF_LARGE, default=defaults.get(CONF_LARGE, False)): bool,
        vol.Required(CONF_THRESHOLD, default=grouped_shindo(defaults.get(CONF_THRESHOLD, DEFAULT_THRESHOLD))): selector.SelectSelector(
            selector.SelectSelectorConfig(options=list(SHINDO), mode=selector.SelectSelectorMode.DROPDOWN)
        ),
        vol.Required(CONF_POLL_INTERVAL, default=defaults.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)): vol.All(
            int, vol.Range(min=MIN_POLL_INTERVAL, max=MAX_POLL_INTERVAL)
        ),
    }


def has_selection(data: dict[str, Any]) -> bool:
    return bool(data[CONF_PREFECTURES] or data[CONF_ANY_PREFECTURE] or data[CONF_LARGE])


def valid_base_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        return bool(
            parsed.scheme in ("http", "https") and parsed.hostname
            and not parsed.query and not parsed.fragment
            and not parsed.username and not parsed.password
            and (parsed.port is None or 1 <= parsed.port <= 65535)
        )
    except ValueError:
        return False


class YureFyiConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return YureFyiOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input[CONF_API_URL].strip().rstrip("/")
            if not valid_base_url(url):
                errors[CONF_API_URL] = "invalid_url"
            elif any(entry.data[CONF_API_URL] == url for entry in self._async_current_entries()):
                return self.async_abort(reason="already_configured")
            elif not has_selection(user_input):
                errors["base"] = "no_selection"
            else:
                try:
                    await ApiClient(async_get_clientsession(self.hass), url).snapshot()
                except (aiohttp.ClientError, TimeoutError, InvalidData, ValueError):
                    errors["base"] = "cannot_connect"
                else:
                    user_input[CONF_API_URL] = url
                    return self.async_create_entry(title="Yure FYI", data=user_input)
        defaults = user_input or {}
        schema = {vol.Required(CONF_API_URL, default=defaults.get(CONF_API_URL, "")): str}
        schema.update(selection_schema(defaults))
        return self.async_show_form(step_id="user", data_schema=vol.Schema(schema), errors=errors)


class YureFyiOptionsFlow(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            if has_selection(user_input):
                return self.async_create_entry(data=user_input)
            errors["base"] = "no_selection"
        defaults = dict(self.config_entry.data)
        defaults.update(self.config_entry.options)
        defaults.update(user_input or {})
        return self.async_show_form(step_id="init", data_schema=vol.Schema(selection_schema(defaults)), errors=errors)
