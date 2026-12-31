"""Calendar with the deadlines of the tasks, for dashboards and automations."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from . import AreaTasksConfigEntry
from .const import DOMAIN, STATUS_DONE
from .store import TaskStore

UNIQUE_ID = f"{DOMAIN}_deadlines"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AreaTasksConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the calendar while an admin has turned this on."""
    store = entry.runtime_data
    active = False

    @callback
    def update() -> None:
        nonlocal active
        if store.calendar and not active:
            async_add_entities([DeadlineCalendar(store)])
        elif not store.calendar:
            entities = er.async_get(hass)
            if entity_id := entities.async_get_entity_id(
                Platform.CALENDAR, DOMAIN, UNIQUE_ID
            ):
                entities.async_remove(entity_id)
        active = store.calendar

    entry.async_on_unload(store.async_listen(update))
    update()


class DeadlineCalendar(CalendarEntity):
    """The open tasks with a deadline, each on its own day."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "deadlines"
    _attr_unique_id = UNIQUE_ID

    def __init__(self, store: TaskStore) -> None:
        """Initialize the calendar."""
        self._store = store

    async def async_added_to_hass(self) -> None:
        """Follow changes, and look again when a new day starts."""
        await super().async_added_to_hass()

        @callback
        def changed(_now: datetime | None = None) -> None:
            # Not while the calendar is being removed.
            if self._store.calendar:
                self.async_write_ha_state()

        self.async_on_remove(self._store.async_listen(changed))
        self.async_on_remove(
            async_track_time_change(self.hass, changed, hour=0, minute=0, second=1)
        )

    def _events(self) -> list[CalendarEvent]:
        """Return the tasks, first deadline first.

        Everyone in the house can see a calendar, so leave out the tasks for admins.
        """
        areas = ar.async_get(self.hass)
        events = []
        for task in self._store.tasks.values():
            if task["due"] and not task["settings_only"]:
                if task["status"] == STATUS_DONE:
                    continue
                day = date.fromisoformat(task["due"])
                area = areas.async_get_area(task["area_id"] or "")
                events.append(
                    CalendarEvent(
                        start=day,
                        end=day + timedelta(days=1),
                        summary=task["title"],
                        location=area.name if area else None,
                        uid=task["id"],
                    )
                )
        return sorted(events, key=lambda event: (event.start, event.summary))

    @property
    def event(self) -> CalendarEvent | None:
        """Return the first deadline from today on."""
        today = dt_util.now().date()
        return next((event for event in self._events() if event.start >= today), None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the deadlines in a period."""
        return [
            event
            for event in self._events()
            if event.start_datetime_local < end_date
            and event.end_datetime_local > start_date
        ]
