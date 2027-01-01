"""Storage for HA Area Tasks: the single source of truth for all tasks."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import time
from typing import Any
import uuid

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_LIMITS,
    DOMAIN,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_MATERIALS,
    STATUS_READY,
    TITLES,
)
from .repeat import next_due, show_from

# Stamped by the server. Values sent by a client are ignored.
STAMPS = (
    "created_by",
    "created_at",
    "started_by",
    "started_at",
    "completed_by",
    "completed_at",
)

# Fields that were added later; a task saved by an older version may not have them.
DEFAULTS = {
    "due": None,
    # Hidden from everyone but admins. Before 0.14 this was a task about Home Assistant
    # itself, which explains the name.
    "settings_only": False,
    "approach": "",
    "approach_at": None,
    # How often it comes back; the deadline is the first time.
    "repeat": None,
    # Only for a task that was planned after the previous one was done.
    "show_from": None,
    # Only for a task that is done: the one that was planned after it.
    "next_id": None,
}


def is_overdue(task: dict[str, Any]) -> bool:
    """Return whether the deadline of an open task has passed."""
    return bool(
        task["due"]
        and task["status"] != STATUS_DONE
        and task["due"] < dt_util.now().date().isoformat()
    )


def own_names(names: dict[str, str]) -> dict[str, str]:
    """Leave out names that are empty or the default anyway."""
    names = {language: name for language, name in names.items() if name}
    if names.get("en") == TITLES["en"]:
        del names["en"]
    if "en" in names:
        return names
    return {key: name for key, name in names.items() if name != TITLES.get(key)}


class ConflictError(HomeAssistantError):
    """The task was changed by someone else in the meantime."""


class TaskStore:
    """Keep tasks, area details and the settings that everyone shares."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the store."""
        self.hass = hass
        self.photo_dir = Path(hass.config.path(DOMAIN, "photos"))
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._listeners: set[Callable[[], None]] = set()
        # Deleted tasks, kept until restart so that an undo restores the stamps.
        self._deleted: dict[str, dict[str, Any]] = {}
        self.tasks: dict[str, dict[str, Any]] = {}
        self.areas: dict[str, dict[str, Any]] = {}
        self.muted: list[str] = []
        # Persons that are not offered when assigning a task.
        self.hidden_people: list[str] = []
        # Users that an admin has denied the app.
        self.no_access: list[str] = []
        # Whether an AI may read the tasks through the MCP server.
        self.ai_access = False
        # Whether it may also create and change tasks.
        self.ai_write = False
        # Whether every area gets a sensor with its number of open tasks.
        self.area_sensors = False
        # Whether there is a calendar with the deadlines.
        self.calendar = False
        # The devices that get notifications: config entries of the mobile app.
        self.notify: list[str] = []
        # Own name of the app per language; a language without one gets the English one.
        self.names: dict[str, str] = {}
        # The style and colours that an admin chose; None as long as nobody did.
        self.appearance: dict[str, Any] | None = None
        self.limits: dict[str, dict[str, Any]] = dict(DEFAULT_LIMITS)

    async def async_load(self) -> None:
        """Load everything from disk."""
        if data := await self._store.async_load():
            self.tasks = {task["id"]: {**DEFAULTS, **task} for task in data["tasks"]}
            for task in self.tasks.values():
                # Before 0.9.1 a task had one photo.
                task.setdefault("photos", [task["photo"]] if task["photo"] else [])
                # Before 0.12 a task had one assignee.
                name = task["assignee"]
                task.setdefault("assignees", [name] if name else [])
            self.areas = data["areas"]
            self.muted = data["muted"]
            self.hidden_people = data.get("hidden_people", [])
            self.no_access = data.get("no_access", [])
            self.ai_access = data.get("ai_access", False)
            self.ai_write = data.get("ai_write", False)
            self.area_sensors = data.get("area_sensors", False)
            self.calendar = data.get("calendar", False)
            self.notify = data.get("notify", [])
            self.names = own_names(data.get("names", {}))
            self.appearance = data.get("appearance")
            self.limits = {**DEFAULT_LIMITS, **data.get("limits", {})}
        used = {photo for task in self.tasks.values() for photo in task["photos"]}
        await self.hass.async_add_executor_job(self._clean_photos, used)

    def _clean_photos(self, used: set[str]) -> None:
        """Create the photo folder and remove photos unused for over a day."""
        self.photo_dir.mkdir(parents=True, exist_ok=True)
        for file in self.photo_dir.glob("*.jpg"):
            if file.name not in used and time.time() - file.stat().st_mtime > 86400:
                file.unlink()

    def as_dict(self) -> dict[str, Any]:
        """Return the full state."""
        return {
            "tasks": list(self.tasks.values()),
            "areas": self.areas,
            "muted": self.muted,
            "hidden_people": self.hidden_people,
            "no_access": self.no_access,
            "ai_access": self.ai_access,
            "ai_write": self.ai_write,
            "area_sensors": self.area_sensors,
            "calendar": self.calendar,
            "notify": self.notify,
            "names": self.names,
            "appearance": self.appearance,
            "limits": self.limits,
        }

    @callback
    def async_listen(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call listener after every change; returns a function to stop."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    async def _changed(self) -> None:
        for listener in list(self._listeners):
            listener()
        await self._store.async_save(self.as_dict())

    async def async_save_task(
        self, task: dict[str, Any], user: str, approach: str | None = None
    ) -> dict[str, Any]:
        """Create or change a task, and stamp who did what and when.

        Only an AI passes an approach; a save from the panel leaves it as it is.
        """
        now = dt_util.utcnow().isoformat()
        rev = task.pop("rev", 0)
        old = self.tasks.get(task["id"])
        if old and old["rev"] != rev:
            raise ConflictError("Task was changed by someone else")
        # An undone delete comes back with its original stamps.
        base = old or self._deleted.pop(task["id"], None)
        if base:
            stamps = {key: base[key] for key in STAMPS}
        else:
            stamps = dict.fromkeys(STAMPS)
            stamps.update(created_by=user, created_at=now)

        photos = task.pop("photos", None)
        if photos is None:
            first = [task["photo"]] if task["photo"] else []
            photos = first + (base["photos"][1:] if base else [])
        task.update(photo=photos[0] if photos else None, photos=photos)

        people = task.pop("assignees", None)
        if people is None:
            name = task["assignee"]
            if base and name == base["assignee"]:
                people = base["assignees"]
            else:
                people = [name] if name else []
        people = list(dict.fromkeys(filter(None, people)))
        task.update(assignee=people[0] if people else "", assignees=people)

        status, before = task["status"], base["status"] if base else None
        if status != before:
            if status == STATUS_DONE:
                stamps.update(completed_by=user, completed_at=now)
            else:
                stamps.update(completed_by=None, completed_at=None)
                if status != STATUS_IN_PROGRESS:
                    stamps.update(started_by=None, started_at=None)
                elif before != STATUS_DONE or not stamps["started_by"]:
                    stamps.update(started_by=user, started_at=now)

        if approach is None:
            task["approach"] = base["approach"] if base else ""
            task["approach_at"] = base["approach_at"] if base else None
        else:
            task.update(approach=approach, approach_at=now if approach else None)
        self._set_repeat(task, base)
        new = {**task, **stamps, "rev": (base["rev"] if base else 0) + 1}
        self.tasks[new["id"]] = new
        if new["repeat"] and status == STATUS_DONE and before != STATUS_DONE:
            self._plan_next(new, user, now)
        await self._changed()
        return new

    def _set_repeat(self, task: dict[str, Any], base: dict[str, Any] | None) -> None:
        """Fill in everything about repeating, before a task is saved."""
        base = base or DEFAULTS
        if "repeat" in task:
            repeat = task["repeat"]
            if repeat and not task["due"]:
                task["due"] = dt_util.now().date().isoformat()
        else:
            repeat = base["repeat"] if task["due"] else None

        next_id = base["next_id"]
        if next_id and task["status"] != STATUS_DONE:
            # It was not done after all. Take back the next one, unless someone has
            # changed or deleted it: then that one goes on, and this one stops.
            following = self.tasks.get(next_id)
            if following and following["rev"] == 1:
                del self.tasks[next_id]
            else:
                repeat = None
            next_id = None

        if repeat:
            day = int(task["due"][-2:])
            if base["repeat"] and base["due"] == task["due"]:
                day = base["repeat"]["day"]
            repeat = {**repeat, "day": day}
        wait = repeat and base["show_from"] and task["status"] != STATUS_IN_PROGRESS
        task.update(
            repeat=repeat,
            show_from=show_from(task["due"], repeat) if wait else None,
            next_id=next_id,
        )

    def _plan_next(self, done: dict[str, Any], user: str, now: str) -> None:
        """Create the task that follows a repeating task that is done."""
        due = next_due(done["due"], done["repeat"], dt_util.now().date()).isoformat()
        done["next_id"] = uuid.uuid4().hex
        self.tasks[done["next_id"]] = {
            **done,
            **dict.fromkeys(STAMPS),
            "id": done["next_id"],
            "created_by": user,
            "created_at": now,
            "status": STATUS_MATERIALS if done["materials"] else STATUS_READY,
            "due": due,
            "materials": [
                {**item, "id": uuid.uuid4().hex, "have": False}
                for item in done["materials"]
            ],
            "photo": None,
            "photos": [],
            "device_id": None,
            "show_from": show_from(due, done["repeat"]),
            "next_id": None,
            "rev": 1,
        }

    async def async_delete_task(self, task_id: str) -> None:
        """Delete a task."""
        if task := self.tasks.pop(task_id, None):
            self._deleted[task_id] = task
            await self._changed()

    async def async_save_area(self, area_id: str, details: dict[str, Any]) -> None:
        """Save paint, floor and other details of an area."""
        self.areas[area_id] = details
        await self._changed()

    async def async_mute(self, device_id: str, muted: bool) -> None:
        """Turn alerts for a device off or on."""
        self.muted = [item for item in self.muted if item != device_id]
        if muted:
            self.muted.append(device_id)
        await self._changed()

    async def async_hide_person(self, person_id: str, hidden: bool) -> None:
        """Stop or start offering a person when assigning a task."""
        self.hidden_people = [item for item in self.hidden_people if item != person_id]
        if hidden:
            self.hidden_people.append(person_id)
        await self._changed()

    async def async_set_access(self, user_ids: list[str]) -> None:
        """Set which users cannot use the app."""
        self.no_access = user_ids
        await self._changed()

    async def async_set_ai_access(self, enabled: bool, write: bool) -> None:
        """Allow or stop reading by an AI, and changing tasks."""
        self.ai_access = enabled
        self.ai_write = enabled and write
        await self._changed()

    async def async_set_area_sensors(self, enabled: bool) -> None:
        """Add or remove the sensor of every area."""
        self.area_sensors = enabled
        await self._changed()

    async def async_set_calendar(self, enabled: bool) -> None:
        """Add or remove the calendar with deadlines."""
        self.calendar = enabled
        await self._changed()

    async def async_set_notify(self, entry_ids: list[str]) -> None:
        """Set which devices get notifications."""
        self.notify = entry_ids
        await self._changed()

    async def async_save_names(self, names: dict[str, str]) -> None:
        """Save the name of the app per language."""
        self.names = own_names(names)
        await self._changed()

    async def async_set_appearance(self, appearance: dict[str, Any]) -> None:
        """Set the style and colours for everyone."""
        self.appearance = appearance
        await self._changed()

    async def async_save_limit(self, kind: str, limit: dict[str, Any]) -> None:
        """Change when devices of a kind ask for attention."""
        self.limits = {**self.limits, kind: limit}
        await self._changed()
