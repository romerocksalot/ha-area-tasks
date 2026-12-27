"""Sensors that count tasks, for dashboards and automations."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from . import AreaTasksConfigEntry
from .const import DOMAIN, STATUS_DONE, STATUS_IN_PROGRESS
from .store import TaskStore


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AreaTasksConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    store = entry.runtime_data
    async_add_entities(
        [
            OpenTasks(store, "open_tasks"),
            ActiveTasks(store, "active_tasks"),
            OverdueTasks(store, "overdue_tasks"),
        ]
    )


class TaskSensor(SensorEntity):
    """Base for a sensor that follows the store."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, store: TaskStore, key: str) -> None:
        """Initialize the sensor."""
        self._store = store
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self._attr_translation_key = key

    async def async_added_to_hass(self) -> None:
        """Follow changes."""
        self.async_on_remove(self._store.async_listen(self.async_write_ha_state))

    def _household(self) -> list[dict[str, Any]]:
        """Return all tasks, except those that only show in the settings."""
        return [t for t in self._store.tasks.values() if not t.get("settings_only")]

    def _tasks(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    @property
    def native_value(self) -> int:
        """Return the number of tasks."""
        return len(self._tasks())


class OpenTasks(TaskSensor):
    """Number of tasks that are not done, with the number per area."""

    def _tasks(self) -> list[dict[str, Any]]:
        return [t for t in self._household() if t["status"] != STATUS_DONE]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the number of open tasks per area."""
        areas = ar.async_get(self.hass)
        counts: Counter[str] = Counter()
        for task in self._tasks():
            area = areas.async_get_area(task["area_id"]) if task["area_id"] else None
            counts[area.name if area else "-"] += 1
        return {"areas": dict(counts)}


class ActiveTasks(TaskSensor):
    """Number of tasks in progress."""

    def _tasks(self) -> list[dict[str, Any]]:
        return [t for t in self._household() if t["status"] == STATUS_IN_PROGRESS]


class OverdueTasks(TaskSensor):
    """Number of open tasks whose deadline has passed."""

    async def async_added_to_hass(self) -> None:
        """Follow changes, and count again when a new day starts."""
        await super().async_added_to_hass()

        @callback
        def new_day(_now: datetime) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            async_track_time_change(self.hass, new_day, hour=0, minute=0, second=1)
        )

    def _overdue(self, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        today = dt_util.now().date().isoformat()
        return [
            t
            for t in tasks
            if t["status"] != STATUS_DONE and t.get("due") and t["due"] < today
        ]

    def _tasks(self) -> list[dict[str, Any]]:
        return self._overdue(self._household())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the titles for notifications, and the number in the settings."""
        every = self._overdue(list(self._store.tasks.values()))
        tasks = self._tasks()
        return {
            "tasks": [task["title"] for task in tasks[:20]],
            "settings_only": len(every) - len(tasks),
        }
