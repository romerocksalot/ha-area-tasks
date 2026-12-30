"""Finds the devices that need attention, for the AI tools.

The app works this out itself from the live states, in the same way; see "issues"
and "apparaten" in frontend/index.html. Keep both the same.
"""

from __future__ import annotations

from datetime import timedelta
from math import floor, isfinite
from typing import Any

from homeassistant.const import ATTR_DEVICE_CLASS, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util

from .const import OUTDOOR, OUTDOOR_EXACT
from .store import TaskStore

# Most important first, the same order as in the app.
ORDER = ("battery", "offline", "co2", "cold", "warm", "humidity")


def _measure(states: list[State], device_class: str) -> float | None:
    """Return the first usable value of this kind."""
    for state in states:
        if (
            state.domain == "sensor"
            and state.attributes.get(ATTR_DEVICE_CLASS) == device_class
        ):
            try:
                value = float(state.state)
            except ValueError:
                continue
            if isfinite(value):
                return value
    return None


def _battery(states: list[State]) -> int | None:
    """Return the battery level, rounded like the app does."""
    level = _measure(states, "battery")
    return None if level is None else floor(level + 0.5)


def _is_outdoor(name: str) -> bool:
    name = name.casefold()
    return name in OUTDOOR_EXACT or any(word in name for word in OUTDOOR)


def _problems(
    states: list[State], limits: dict[str, dict[str, Any]], outdoor: bool, unit: str
) -> dict[str, Any]:
    """Return what is wrong with a device: kind -> value."""
    on = {kind: limit["value"] for kind, limit in limits.items() if limit["enabled"]}
    found: dict[str, Any] = {}
    battery = _battery(states)
    empty = any(
        state.domain == "binary_sensor"
        and state.attributes.get(ATTR_DEVICE_CLASS) == "battery"
        and state.state == STATE_ON
        for state in states
    )
    if "battery" in on and (
        empty or (battery is not None and battery <= on["battery"])
    ):
        found["battery"] = "almost empty" if battery is None else f"{battery}%"
    if all(state.state == STATE_UNAVAILABLE for state in states):
        if "offline" in on:
            since = dt_util.utcnow() - timedelta(hours=on["offline"])
            if all(state.last_changed < since for state in states):
                found["offline"] = f"unavailable for over {on['offline']} hours"
        return found
    co2 = _measure(states, "carbon_dioxide")
    if co2 is not None and "co2" in on and co2 >= on["co2"]:
        found["co2"] = f"{round(co2)} ppm"
    if (degrees := _measure(states, "temperature")) is not None:
        if "cold" in on and degrees <= on["cold"]:
            found["cold"] = f"{degrees:g} {unit}"
        if "warm" in on and degrees >= on["warm"]:
            found["warm"] = f"{degrees:g} {unit}"
    humidity = _measure(states, "humidity")
    if (
        humidity is not None
        and "humidity" in on
        and humidity >= on["humidity"]
        and not outdoor
    ):
        found["humidity"] = f"{humidity:g}%"
    return found


def devices_with_problems(
    hass: HomeAssistant, store: TaskStore
) -> list[dict[str, Any]]:
    """Return the devices that need attention, most important first."""
    areas = ar.async_get(hass)
    entities = er.async_get(hass)
    result = []
    for device in dr.async_get(hass).devices:
        if device.entry_type or device.id in store.muted:
            continue
        entries = er.async_entries_for_device(entities, device.id)
        if any(entry.platform == "mobile_app" for entry in entries):
            continue
        states = [s for e in entries if (s := hass.states.get(e.entity_id))]
        if not states:
            continue
        area_id = device.area_id or next(
            (e.area_id for e in entries if e.area_id), None
        )
        area = areas.async_get_area(area_id) if area_id else None
        found = _problems(
            states,
            store.limits,
            area is not None and _is_outdoor(area.name),
            hass.config.units.temperature_unit,
        )
        # Without an area only an empty battery counts, as in the app.
        first = next((kind for kind in ORDER if kind in found), None)
        if first is None or (area is None and first != "battery"):
            continue
        result.append(
            {
                "device_id": device.id,
                "name": device.name_by_user or device.name or "?",
                "manufacturer": device.manufacturer,
                "area_id": area.id if area else None,
                "area": area.name if area else None,
                "problems": {kind: found[kind] for kind in ORDER if kind in found},
                "sort": (
                    ORDER.index(first),
                    _battery(states) or 0 if first == "battery" else 0,
                ),
            }
        )
    result.sort(key=lambda item: item.pop("sort"))
    return result
