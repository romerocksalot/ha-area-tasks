"""Sensors that count tasks, for dashboards and automations."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any
from urllib.parse import quote

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change

from . import AreaTasksConfigEntry
from .const import DOMAIN, PANEL_URL, STATUS_DONE, STATUS_IN_PROGRESS
from .repeat import is_planned
from .store import TaskStore, is_overdue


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
    AreaSensors(hass, entry, async_add_entities)


class AreaSensors:
    """Keep one sensor for every area, while an admin has turned this on."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: AreaTasksConfigEntry,
        async_add_entities: AddConfigEntryEntitiesCallback,
    ) -> None:
        """Add the sensors, and follow the setting and the areas."""
        self._hass = hass
        self._entry = entry
        self._store = entry.runtime_data
        self._add = async_add_entities
        # The areas that have a sensor now; None until the first check.
        self._areas: set[str] | None = None
        entry.async_on_unload(self._store.async_listen(self._update))
        entry.async_on_unload(
            hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._areas_changed)
        )
        self._update()

    @callback
    def _areas_changed(self, _event: Event) -> None:
        self._update()

    @callback
    def _update(self) -> None:
        """Add and remove sensors where needed."""
        areas = {}
        if self._store.area_sensors:
            for area in ar.async_get(self._hass).async_list_areas():
                areas[area.id] = area.name
        if areas.keys() == self._areas:
            return
        entities = er.async_get(self._hass)
        known = {
            item.unique_id: item.entity_id
            for item in er.async_entries_for_config_entry(
                entities, self._entry.entry_id
            )
        }
        keep = {AREA_PREFIX + area_id for area_id in areas}
        for unique_id, entity_id in known.items():
            if unique_id.startswith(AREA_PREFIX) and unique_id not in keep:
                entities.async_remove(entity_id)
        new = areas.keys() - (self._areas or set())
        for area_id in new:
            # Put a new sensor in its area. An admin can move it afterwards.
            if AREA_PREFIX + area_id not in known:
                entity = entities.async_get_or_create(
                    Platform.SENSOR,
                    DOMAIN,
                    AREA_PREFIX + area_id,
                    config_entry=self._entry,
                    suggested_object_id=f"{DOMAIN} {areas[area_id]}",
                )
                entities.async_update_entity(entity.entity_id, area_id=area_id)
        self._areas = set(areas)
        if new:
            self._add(AreaTasks(self._store, area_id) for area_id in new)


# The unique id of the sensor of an area: this, and the id of the area.
AREA_PREFIX = f"{DOMAIN}_area_"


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
        """Follow changes, and count again when a new day starts."""
        self.async_on_remove(self._store.async_listen(self._refresh))

        @callback
        def new_day(_now: datetime) -> None:
            self._refresh()

        self.async_on_remove(
            async_track_time_change(self.hass, new_day, hour=0, minute=0, second=1)
        )

    @callback
    def _refresh(self) -> None:
        self.async_write_ha_state()

    def _household(self) -> list[dict[str, Any]]:
        """Return the tasks, without those for admins or planned for later."""
        return [
            t
            for t in self._store.tasks.values()
            if not t["settings_only"] and not is_planned(t)
        ]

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

    def _tasks(self) -> list[dict[str, Any]]:
        return [t for t in self._household() if is_overdue(t)]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the titles for notifications, and the number only admins see."""
        tasks = self._tasks()
        every = sum(is_overdue(task) for task in self._store.tasks.values())
        return {
            "tasks": [task["title"] for task in tasks[:20]],
            "settings_only": every - len(tasks),
        }


class AreaTasks(TaskSensor):
    """Number of open tasks in one area."""

    _attr_icon = "mdi:format-paint"
    _unrecorded_attributes = frozenset({"path", "new_task_path"})

    def __init__(self, store: TaskStore, area_id: str) -> None:
        """Initialize the sensor."""
        super().__init__(store, f"area_{area_id}")
        self._attr_translation_key = "area_tasks"
        self._area_id = area_id

    async def async_added_to_hass(self) -> None:
        """Follow changes, also of the name of the area."""
        await super().async_added_to_hass()

        @callback
        def areas_changed(_event: Event) -> None:
            self._refresh()

        self.async_on_remove(
            self.hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, areas_changed)
        )

    @callback
    def _refresh(self) -> None:
        # Not while this sensor is being removed.
        areas = ar.async_get(self.hass)
        if self._store.area_sensors and areas.async_get_area(self._area_id):
            super()._refresh()

    @property
    def name(self) -> str:
        """Return the name: where the sensor comes from, and its area."""
        area = ar.async_get(self.hass).async_get_area(self._area_id)
        return f"HA Area Tasks: {area.name if area else self._area_id}"

    def _tasks(self) -> list[dict[str, Any]]:
        return [
            t
            for t in self._household()
            if t["status"] != STATUS_DONE and t["area_id"] == self._area_id
        ]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the number of overdue tasks, and links for a dashboard."""
        path = f"/{PANEL_URL}?area={quote(self._area_id)}"
        return {
            "overdue": sum(is_overdue(task) for task in self._tasks()),
            "path": path,
            "new_task_path": f"{path}&new=1",
        }
