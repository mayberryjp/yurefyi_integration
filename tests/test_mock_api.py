"""Exercise the actual HTTP client against the local mock server."""

import asyncio
import os
from pathlib import Path
import socket
import subprocess
import sys
import types
import unittest

import aiohttp

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "custom_components.yure_fyi"
if PACKAGE not in sys.modules:
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(ROOT / "custom_components" / "yure_fyi")]
    sys.modules[PACKAGE] = package

from custom_components.yure_fyi.api import ApiClient, ApiError


class MockApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        self.process = subprocess.Popen(
            ["node", str(ROOT / "mock-api" / "server.js")],
            env={**os.environ, "HOST": "127.0.0.1", "PORT": str(port)},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        self.session = aiohttp.ClientSession()
        for _ in range(50):
            try:
                async with self.session.get(f"{self.url}/v1/snapshot") as response:
                    if response.status == 200:
                        return
            except aiohttp.ClientConnectorError:
                await asyncio.sleep(0.1)
        await self.asyncTearDown()
        self.fail("Mock server did not start")

    async def asyncTearDown(self):
        await self.session.close()
        self.process.terminate()
        self.process.wait(timeout=5)
        if self.process.stderr:
            self.process.stderr.close()

    async def test_real_http_snapshot_change_and_etag(self):
        client = ApiClient(self.session, self.url)
        cursor, snapshot = await client.snapshot()
        self.assertEqual(snapshot, {})
        empty, etag = await client.changes(cursor, None)
        self.assertEqual(empty["changes"], [])
        self.assertIsNotNone(etag)
        unchanged, _ = await client.changes(cursor, etag)
        self.assertIsNone(unchanged)
        record = {
            "id": "test", "revision": 1, "occurred_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z", "epicenter": "Tokyo Bay",
            "magnitude": 4.8, "max_shindo": "5",
            "observed_prefectures": {"tokyo": "5"},
        }
        async with self.session.post(f"{self.url}/mock/change", json={"type": "created", "earthquake": record}) as response:
            self.assertEqual(response.status, 201)
        changed, _ = await client.changes(cursor, etag)
        self.assertEqual(changed["changes"][0]["earthquake"], record)
        self.assertNotEqual(changed["next_cursor"], cursor)
        severe = {**record, "id": "test-6", "max_shindo": "6", "observed_prefectures": {"tokyo": "6"}}
        async with self.session.post(f"{self.url}/mock/change", json={"type": "created", "earthquake": severe}) as response:
            self.assertEqual(response.status, 201)
        _, snapshot = await client.snapshot()
        self.assertEqual(snapshot["test"], record)
        self.assertEqual(snapshot["test-6"], severe)
        with self.assertRaises(ApiError):
            await client.changes("expired:0", None)
