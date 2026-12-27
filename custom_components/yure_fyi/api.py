"""HTTP client for the Yure FYI API contract."""

from typing import Any

import aiohttp

from .model import InvalidData, validate_earthquake


class ApiError(Exception):
    """The API could not be used."""


class ApiClient:
    def __init__(self, session: aiohttp.ClientSession, base_url: str) -> None:
        self.session = session
        self.base_url = base_url.rstrip("/")

    async def snapshot(self) -> tuple[str, dict[str, dict[str, Any]]]:
        async with self.session.get(f"{self.base_url}/v1/snapshot", timeout=aiohttp.ClientTimeout(total=20)) as response:
            response.raise_for_status()
            payload = await response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("cursor"), str) or not payload["cursor"] or not isinstance(payload.get("earthquakes"), list):
            raise InvalidData("Invalid snapshot")
        quakes = [validate_earthquake(item) for item in payload["earthquakes"]]
        if len({q["id"] for q in quakes}) != len(quakes):
            raise InvalidData("Duplicate earthquake in snapshot")
        return payload["cursor"], {q["id"]: q for q in quakes}

    async def changes(self, cursor: str, etag: str | None) -> tuple[dict[str, Any] | None, str | None]:
        headers = {"If-None-Match": etag} if etag else {}
        async with self.session.get(
            f"{self.base_url}/v1/earthquake-changes",
            params={"after": cursor},
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as response:
            if response.status == 304:
                if etag is None:
                    raise ApiError("Unexpected 304 without an ETag")
                return None, etag
            if response.status == 410:
                raise ApiError("The change cursor expired; remove and re-add the integration to resync. Events may have been missed.")
            response.raise_for_status()
            payload = await response.json()
            new_etag = response.headers.get("ETag")
        if not isinstance(payload, dict) or not isinstance(payload.get("changes"), list) or not isinstance(payload.get("next_cursor"), str) or not payload["next_cursor"] or not isinstance(payload.get("has_more"), bool):
            raise InvalidData("Invalid change page")
        if payload["has_more"] and payload["next_cursor"] == cursor:
            raise InvalidData("Pagination did not advance")
        if payload["changes"] and payload["next_cursor"] == cursor:
            raise InvalidData("Changes did not advance the cursor")
        return payload, new_etag
