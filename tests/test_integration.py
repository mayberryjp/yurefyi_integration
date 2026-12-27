"""Focused tests runnable without installing Home Assistant."""

from copy import deepcopy
from datetime import timedelta
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

import voluptuous as vol

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "custom_components.yure_fyi"
package = types.ModuleType(PACKAGE)
package.__path__ = [str(ROOT / "custom_components" / "yure_fyi")]
sys.modules[PACKAGE] = package

# These lightweight doubles exercise the coordinator without requiring HA.
storage = types.ModuleType("homeassistant.helpers.storage")
updates = types.ModuleType("homeassistant.helpers.update_coordinator")
homeassistant = types.ModuleType("homeassistant")
helpers = types.ModuleType("homeassistant.helpers")
config_entries = types.ModuleType("homeassistant.config_entries")
core = types.ModuleType("homeassistant.core")
ha_const = types.ModuleType("homeassistant.const")
selector = types.ModuleType("homeassistant.helpers.selector")
aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
homeassistant.__path__ = []
helpers.__path__ = []
sys.modules.update({
    "homeassistant": homeassistant,
    "homeassistant.helpers": helpers,
    "homeassistant.helpers.storage": storage,
    "homeassistant.helpers.update_coordinator": updates,
    "homeassistant.config_entries": config_entries,
    "homeassistant.core": core,
    "homeassistant.const": ha_const,
    "homeassistant.helpers.selector": selector,
    "homeassistant.helpers.aiohttp_client": aiohttp_client,
})


class Store:
    def __init__(self, hass, version, key):
        self.saved = None

    async def async_load(self):
        return self.saved

    async def async_save(self, value):
        self.saved = deepcopy(value)


class DataUpdateCoordinator:
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, hass, logger, **kwargs):
        self.hass = hass
        self.update_interval = kwargs["update_interval"]


class UpdateFailed(Exception):
    pass


storage.Store = Store
updates.DataUpdateCoordinator = DataUpdateCoordinator
updates.UpdateFailed = UpdateFailed


class ConfigFlow:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()


config_entries.ConfigFlow = ConfigFlow
config_entries.OptionsFlowWithReload = type("OptionsFlowWithReload", (), {})
core.callback = lambda func: func
ha_const.Platform = types.SimpleNamespace(SENSOR="sensor")
selector.SelectSelector = lambda config: lambda value: value
selector.SelectSelectorConfig = lambda **kwargs: kwargs
selector.SelectOptionDict = lambda **kwargs: kwargs
selector.SelectSelectorMode = types.SimpleNamespace(DROPDOWN="dropdown")
aiohttp_client.async_get_clientsession = lambda hass: None

from custom_components.yure_fyi.api import ApiClient, ApiError
from custom_components.yure_fyi.config_flow import YureFyiConfigFlow, selection_schema
from custom_components.yure_fyi.coordinator import YureFyiCoordinator
from custom_components.yure_fyi.model import InvalidData, apply_changes, latest, matches, validate_earthquake


def quake(id="q1", revision=1, **overrides):
    result = {
        "id": id, "revision": revision, "occurred_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z", "epicenter": "Tokyo Bay",
        "magnitude": 4.8, "max_shindo": "5",
        "observed_prefectures": {"tokyo": "5", "chiba": "4"},
    }
    result.update(overrides)
    return result


class ModelTests(unittest.TestCase):
    def test_prefecture_and_ordered_shindo(self):
        q = validate_earthquake(quake())
        self.assertTrue(matches(q, "tokyo", "6"))
        self.assertFalse(matches(q, "osaka", "0"))
        self.assertTrue(matches(q, "any", "0"))
        self.assertFalse(matches(q, "large", "6"))
        self.assertTrue(matches(q, "large", "5"))

    def test_grouped_intensities_and_legacy_values(self):
        for value in ("5", "6"):
            record = validate_earthquake(quake(max_shindo=value, observed_prefectures={"tokyo": value}))
            self.assertEqual(record["max_shindo"], value)
            self.assertEqual(record["observed_prefectures"]["tokyo"], value)
            self.assertTrue(matches(record, "large", value))
        original = quake(max_shindo="6_upper", observed_prefectures={"tokyo": "5_lower", "chiba": "6_upper"})
        record = validate_earthquake(original)
        self.assertEqual(record["max_shindo"], "6")
        self.assertEqual(record["observed_prefectures"], {"tokyo": "5", "chiba": "6"})
        self.assertEqual(original["observed_prefectures"]["tokyo"], "5_lower")
        self.assertTrue(matches(record, "large", "6_upper"))
        with self.assertRaises(InvalidData):
            validate_earthquake(quake(max_shindo="5", observed_prefectures={"tokyo": "6"}))

    def test_latest_uses_actual_time_and_cancellation(self):
        later = quake("later", occurred_at="2026-01-01T01:00:00+09:00")
        earlier = quake("earlier", occurred_at="2025-12-31T23:30:00Z")
        data, _ = apply_changes({}, [{"type": "created", "earthquake": q} for q in (later, earlier)])
        self.assertEqual(latest(data, "tokyo", "5")["id"], "earlier")
        data, _ = apply_changes(data, [{"type": "cancelled", "earthquake": quake("earlier", 2, occurred_at=earlier["occurred_at"])}])
        self.assertEqual(latest(data, "tokyo", "5")["id"], "later")

    def test_invalid_or_duplicate_revision_fails_without_mutating_input(self):
        original = {"q1": quake()}
        with self.assertRaises(InvalidData):
            apply_changes(original, [{"type": "updated", "earthquake": quake()}])
        self.assertEqual(original["q1"]["revision"], 1)
        with self.assertRaises(InvalidData):
            validate_earthquake(quake(max_shindo="4"))
        invalid = quake()
        del invalid["magnitude"]
        with self.assertRaises(InvalidData):
            validate_earthquake(invalid)


class FakeBus:
    def __init__(self):
        self.events = []

    def async_fire(self, event_type, data):
        self.events.append((event_type, data))


class FakeClient:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    async def snapshot(self):
        return "0", {}

    async def changes(self, cursor, etag):
        self.calls.append((cursor, etag))
        value = self.pages.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def make_coordinator(self, pages):
        hass = types.SimpleNamespace(bus=FakeBus())
        entry = types.SimpleNamespace(entry_id="entry", data={"prefectures": ["tokyo"], "any_prefecture": False, "large_earthquake": True, "large_threshold": "6"}, options={})
        return YureFyiCoordinator(hass, entry, FakeClient(pages))

    async def test_poll_interval_defaults_and_options_override(self):
        coordinator = self.make_coordinator([])
        self.assertEqual(coordinator.update_interval, timedelta(seconds=60))
        coordinator.entry.data["poll_interval"] = 120
        self.assertEqual(YureFyiCoordinator(coordinator.hass, coordinator.entry, coordinator.client).update_interval, timedelta(seconds=120))
        coordinator.entry.options["poll_interval"] = 3600
        self.assertEqual(YureFyiCoordinator(coordinator.hass, coordinator.entry, coordinator.client).update_interval, timedelta(seconds=3600))

    async def test_loads_previously_saved_detailed_intensities(self):
        coordinator = self.make_coordinator([])
        coordinator.store.saved = {"cursor": "1", "earthquakes": {"q1": quake(max_shindo="5_upper", observed_prefectures={"tokyo": "5_lower"})}}
        await coordinator._async_setup()
        self.assertEqual(coordinator.quakes["q1"]["max_shindo"], "5")
        self.assertEqual(coordinator.quakes["q1"]["observed_prefectures"]["tokyo"], "5")

    async def test_baseline_pagination_and_conditional_poll(self):
        page1 = {"changes": [{"type": "created", "earthquake": quake()}], "next_cursor": "1", "has_more": True}
        page2 = {"changes": [], "next_cursor": "1", "has_more": False}
        coordinator = self.make_coordinator([(page1, '"old"'), (page2, '"one"'), (None, '"one"')])
        await coordinator._async_update_data()
        self.assertEqual(coordinator.hass.bus.events, [])
        await coordinator._async_update_data()
        self.assertEqual(coordinator.cursor, "1")
        self.assertEqual(coordinator.store.saved["cursor"], "1")
        self.assertEqual(coordinator.hass.bus.events[0][0], "yure_fyi_earthquake")
        self.assertEqual(coordinator.hass.bus.events[0][1]["matched"], ["tokyo"])
        await coordinator._async_update_data()
        self.assertEqual(coordinator.client.calls[-1], ("1", '"one"'))
        self.assertEqual(len(coordinator.hass.bus.events), 1)

    async def test_failed_later_page_does_not_commit_or_fire(self):
        page = {"changes": [{"type": "created", "earthquake": quake()}], "next_cursor": "1", "has_more": True}
        coordinator = self.make_coordinator([(page, None), ApiError("offline")])
        await coordinator._async_update_data()
        with self.assertRaises(UpdateFailed):
            await coordinator._async_update_data()
        self.assertEqual(coordinator.cursor, "0")
        self.assertEqual(coordinator.store.saved["cursor"], "0")
        self.assertEqual(coordinator.hass.bus.events, [])

    async def test_options_override_initial_selection(self):
        page = {"changes": [{"type": "created", "earthquake": quake()}], "next_cursor": "1", "has_more": False}
        coordinator = self.make_coordinator([(page, None)])
        coordinator.entry.options = {"prefectures": ["chiba"], "any_prefecture": True, "large_earthquake": True, "large_threshold": "5_upper"}
        await coordinator._async_update_data()
        await coordinator._async_update_data()
        self.assertEqual(coordinator.hass.bus.events[0][1]["matched"], ["chiba", "any", "large"])


class ConfigurationTests(unittest.TestCase):
    def test_aggregate_defaults_preserve_saved_selections(self):
        defaults = vol.Schema(selection_schema({}))({})
        self.assertFalse(defaults["any_prefecture"])
        self.assertTrue(defaults["large_earthquake"])
        saved = vol.Schema(selection_schema({"any_prefecture": True, "large_earthquake": False}))({})
        self.assertTrue(saved["any_prefecture"])
        self.assertFalse(saved["large_earthquake"])

    def test_poll_interval_bounds_and_legacy_threshold_defaults(self):
        schema = vol.Schema(selection_schema({"large_threshold": "5_upper"}))
        defaults = schema({})
        self.assertEqual(defaults["large_threshold"], "5")
        self.assertEqual(defaults["poll_interval"], 60)
        for interval in (60, 3600):
            self.assertEqual(schema({"poll_interval": interval})["poll_interval"], interval)
        for interval in (59, 3601, 60.5):
            with self.assertRaises(vol.Invalid):
                schema({"poll_interval": interval})


class FixedEndpointTests(unittest.IsolatedAsyncioTestCase):
    def make_flow(self, entries=()):
        flow = YureFyiConfigFlow()
        flow.hass = object()
        flow._async_current_entries = lambda: entries
        flow.async_show_form = lambda **kwargs: kwargs
        flow.async_abort = lambda **kwargs: kwargs
        flow.async_create_entry = lambda **kwargs: kwargs
        return flow

    async def test_setup_uses_fixed_endpoint_without_url_field(self):
        flow = self.make_flow()
        form = await flow.async_step_user()
        self.assertNotIn("api_url", form["data_schema"]({}))
        client = types.SimpleNamespace(snapshot=AsyncMock(return_value=("cursor", {})))
        with patch("custom_components.yure_fyi.config_flow.ApiClient", return_value=client) as factory:
            data = form["data_schema"]({})
            result = await flow.async_step_user(data)
        factory.assert_called_once_with(None, "http://api.yure.fyi")
        client.snapshot.assert_awaited_once()
        self.assertEqual(result["data"], data)

    async def test_duplicate_and_connection_failure(self):
        flow = self.make_flow((object(),))
        self.assertEqual(await flow.async_step_user(), {"reason": "already_configured"})
        flow = self.make_flow()
        client = types.SimpleNamespace(snapshot=AsyncMock(side_effect=TimeoutError()))
        with patch("custom_components.yure_fyi.config_flow.ApiClient", return_value=client):
            result = await flow.async_step_user(vol.Schema(selection_schema({}))({}))
        self.assertEqual(result["errors"], {"base": "cannot_connect"})

    async def test_running_integration_uses_fixed_endpoint(self):
        spec = importlib.util.spec_from_file_location(
            PACKAGE, ROOT / "custom_components" / "yure_fyi" / "__init__.py"
        )
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        coordinator = types.SimpleNamespace(async_config_entry_first_refresh=AsyncMock())
        hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(async_forward_entry_setups=AsyncMock()))
        entry = types.SimpleNamespace(data={})
        with patch.object(module, "ApiClient") as factory, patch.object(module, "YureFyiCoordinator", return_value=coordinator):
            self.assertTrue(await module.async_setup_entry(hass, entry))
        factory.assert_called_once_with(None, "http://api.yure.fyi")
        coordinator.async_config_entry_first_refresh.assert_awaited_once()
        hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(entry, ["sensor"])
        self.assertIs(entry.runtime_data, coordinator)


class Response:
    def __init__(self, status, payload=None, headers=None):
        self.status, self.payload, self.headers = status, payload, headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    def raise_for_status(self):
        if self.status >= 400:
            raise ValueError(f"HTTP {self.status}")

    async def json(self):
        return self.payload


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_conditional_headers_and_expired_cursor(self):
        session = types.SimpleNamespace()
        requests = []
        responses = [Response(304), Response(410)]

        def get(url, **kwargs):
            requests.append((url, kwargs))
            return responses.pop(0)

        session.get = get
        client = ApiClient(session, "https://example.test")
        self.assertEqual(await client.changes("c1", '"tag"'), (None, '"tag"'))
        self.assertEqual(requests[0][1]["params"], {"after": "c1"})
        self.assertEqual(requests[0][1]["headers"], {"If-None-Match": '"tag"'})
        with self.assertRaisesRegex(ApiError, "expired"):
            await client.changes("c1", None)

    async def test_invalid_cursor_progress_is_rejected(self):
        session = types.SimpleNamespace(get=lambda *args, **kwargs: Response(200, {
            "changes": [{"type": "created", "earthquake": quake()}], "next_cursor": "same", "has_more": False,
        }))
        with self.assertRaises(InvalidData):
            await ApiClient(session, "https://example.test").changes("same", None)


if __name__ == "__main__":
    unittest.main()
