"""Validation and matching independent of Home Assistant."""

from datetime import datetime
from math import isfinite
from typing import Any

from .const import PREFECTURES, SHINDO


class InvalidData(ValueError):
    """The API returned data that does not match the contract."""


def grouped_shindo(value: str) -> str:
    return {
        "5_lower": "5", "5_upper": "5",
        "6_lower": "6", "6_upper": "6",
    }.get(value, value)


def validate_earthquake(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InvalidData("Earthquake must be an object")
    quake = dict(value)
    if not isinstance(quake.get("id"), str) or not quake["id"]:
        raise InvalidData("Earthquake id must be a non-empty string")
    if not isinstance(quake.get("revision"), int) or isinstance(quake["revision"], bool) or quake["revision"] < 1:
        raise InvalidData("Earthquake revision must be a positive integer")
    for field in ("occurred_at", "updated_at"):
        try:
            parsed = datetime.fromisoformat(quake[field].replace("Z", "+00:00"))
            if parsed.utcoffset() is None:
                raise ValueError("Timezone missing")
        except (KeyError, AttributeError, TypeError, ValueError) as err:
            raise InvalidData(f"Invalid {field}") from err
    if not isinstance(quake.get("epicenter"), str):
        raise InvalidData("Invalid epicenter")
    if "magnitude" not in quake or "max_shindo" not in quake:
        raise InvalidData("Magnitude and maximum shindo fields are required")
    magnitude = quake["magnitude"]
    if magnitude is not None and (isinstance(magnitude, bool) or not isinstance(magnitude, (int, float)) or not isfinite(magnitude)):
        raise InvalidData("Invalid magnitude")
    maximum = quake.get("max_shindo")
    if isinstance(maximum, str):
        maximum = grouped_shindo(maximum)
    if maximum is not None and maximum not in SHINDO:
        raise InvalidData("Invalid maximum shindo")
    quake["max_shindo"] = maximum
    observed = quake.get("observed_prefectures")
    if not isinstance(observed, dict):
        raise InvalidData("Invalid observed prefectures")
    normalized_observed = {}
    for prefecture, intensity in observed.items():
        if isinstance(intensity, str):
            intensity = grouped_shindo(intensity)
        if prefecture not in PREFECTURES or intensity not in SHINDO:
            raise InvalidData("Invalid prefecture observation")
        if maximum is None or SHINDO.index(intensity) > SHINDO.index(maximum):
            raise InvalidData("Observation exceeds maximum shindo")
        normalized_observed[prefecture] = intensity
    quake["observed_prefectures"] = normalized_observed
    return quake


def matches(quake: dict[str, Any], selection: str, threshold: str) -> bool:
    observations = quake["observed_prefectures"]
    if selection == "any":
        return bool(observations)
    if selection == "large":
        maximum = quake["max_shindo"]
        return maximum is not None and SHINDO.index(maximum) >= SHINDO.index(grouped_shindo(threshold))
    return selection in observations


def latest(quakes: dict[str, dict[str, Any]], selection: str, threshold: str) -> dict[str, Any] | None:
    candidates = (q for q in quakes.values() if matches(q, selection, threshold))
    return max(candidates, key=lambda q: (datetime.fromisoformat(q["occurred_at"].replace("Z", "+00:00")), q["id"]), default=None)


def apply_changes(
    quakes: dict[str, dict[str, Any]], changes: Any
) -> tuple[dict[str, dict[str, Any]], list[tuple[str, dict[str, Any]]]]:
    if not isinstance(changes, list):
        raise InvalidData("Changes must be a list")
    result = dict(quakes)
    applied = []
    for change in changes:
        if not isinstance(change, dict) or change.get("type") not in ("created", "updated", "cancelled"):
            raise InvalidData("Invalid change type")
        quake = validate_earthquake(change.get("earthquake"))
        old = result.get(quake["id"])
        if old is not None and quake["revision"] <= old["revision"]:
            raise InvalidData("Earthquake revision did not increase")
        if change["type"] == "cancelled":
            result.pop(quake["id"], None)
        else:
            result[quake["id"]] = quake
        applied.append((change["type"], quake))
    return result, applied
