"""Notifications on the phones and tablets that an admin has turned on."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from homeassistant.auth.models import User
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    MOBILE_APP,
    PANEL_URL,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    TOGETHER,
)
from .repeat import is_planned
from .store import TaskStore

MORNING_HOUR = 9
MAX_LINES = 8


def phones(hass: HomeAssistant) -> list[dict[str, str]]:
    """Return the devices with the Home Assistant app that can get a notification."""
    entries = hass.config_entries.async_loaded_entries(MOBILE_APP)
    if not entries:
        return []
    # Only when it is there: not every installation has what this needs.
    from homeassistant.components.mobile_app.util import (
        get_notify_service,
    )

    return [
        {
            "id": entry.entry_id,
            "name": entry.title,
            "user_id": entry.data["user_id"],
            "service": service,
        }
        for entry in entries
        if (service := get_notify_service(hass, entry.data["webhook_id"]))
    ]


async def _translator(hass: HomeAssistant, user_id: str) -> Callable[..., str]:
    """Return a function that gives a text in the language of a user."""
    stored = (await async_user_store(hass, user_id)).data.get("language") or {}
    language = (stored.get("language") or hass.config.language).split("-")[0]
    file = Path(__file__).parent / "frontend" / "languages" / f"{language}.json"

    def load() -> dict[str, str]:
        return json.loads(file.read_text("utf-8")) if file.is_file() else {}

    texts = await hass.async_add_executor_job(load)

    def translate(text: str, **values: str) -> str:
        text = texts.get(text, text)
        for key, value in values.items():
            text = text.replace(f"{{{key}}}", value)
        return text

    return translate


async def _send(
    hass: HomeAssistant,
    phone: dict[str, str],
    title: str,
    message: str,
    tag: str,
    area_id: str | None = None,
) -> None:
    """Send one notification; a tap opens the app."""
    path = f"/{PANEL_URL}" + (f"?area={quote(area_id)}" if area_id else "")
    await hass.services.async_call(
        "notify",
        phone["service"],
        {
            "title": title,
            "message": message,
            # The first is for iPhone and iPad, the second for Android. A new
            # notification replaces the previous one with the same tag.
            "data": {"url": path, "clickAction": path, "tag": f"{DOMAIN}_{tag}"},
        },
        blocking=False,
    )


async def _receivers(
    hass: HomeAssistant, store: TaskStore
) -> list[tuple[User, dict[str, str]]]:
    """Return the devices that are turned on, with a user that has access."""
    found = []
    for phone in phones(hass):
        if phone["id"] in store.notify and phone["user_id"] not in store.no_access:
            user = await hass.auth.async_get_user(phone["user_id"])
            if user and user.is_active:
                found.append((user, phone))
    return found


def _names(hass: HomeAssistant, user: User) -> set[str]:
    """Return the names under which tasks can be assigned to a user."""
    return {TOGETHER} | {
        state.name
        for state in hass.states.async_all("person")
        if state.attributes.get("user_id") == user.id
    }


async def async_notify_assigned(
    hass: HomeAssistant,
    store: TaskStore,
    task: dict[str, Any],
    before: Iterable[str],
    by: User,
    by_name: str,
) -> None:
    """Tell people that someone else gave them a task."""
    new = set(task["assignees"]) - set(before)
    if not new or task["status"] == STATUS_DONE or is_planned(task):
        return
    area = ar.async_get(hass).async_get_area(task["area_id"] or "")
    for user, phone in await _receivers(hass, store):
        if user.id == by.id or not new & _names(hass, user):
            continue
        if task["settings_only"] and not user.is_admin:
            continue
        translate = await _translator(hass, user.id)
        await _send(
            hass,
            phone,
            translate("{n} gave you a task", n=by_name),
            task["title"] + (f" · {area.name}" if area else ""),
            task["id"],
            area.id if area else None,
        )


async def async_notify_on(hass: HomeAssistant, phone: dict[str, str]) -> None:
    """Show on a device that its notifications are on."""
    translate = await _translator(hass, phone["user_id"])
    await _send(
        hass,
        phone,
        "HA Area Tasks",
        translate("Notifications are on for this device."),
        "on",
    )


def _news(task: dict[str, Any], today: str, yesterday: str) -> str | None:
    """Return what is new about a task today, so that nothing is said twice."""
    if task["status"] == STATUS_DONE:
        return None
    if task["due"] == yesterday:
        return "Overdue: {t}"
    if task["due"] == today:
        return "Due today: {t}"
    if task["show_from"] == today and task["status"] != STATUS_IN_PROGRESS:
        return "Coming up: {t}"
    return None


async def async_notify_morning(hass: HomeAssistant, store: TaskStore) -> None:
    """Send one notification with the tasks for which something changes today."""
    now = dt_util.now().date()
    today, yesterday = now.isoformat(), (now - timedelta(days=1)).isoformat()
    news = [
        (text, task)
        for task in store.tasks.values()
        if (text := _news(task, today, yesterday))
    ]
    # Overdue first, then today, then what comes up.
    order = ["Overdue: {t}", "Due today: {t}", "Coming up: {t}"]
    news.sort(key=lambda item: (order.index(item[0]), -item[1]["priority"]))
    for user, phone in await _receivers(hass, store) if news else []:
        names = _names(hass, user)
        mine = [
            (text, task)
            for text, task in news
            # A task of nobody is for everyone; one of someone else is not.
            if (not task["assignees"] or names & set(task["assignees"]))
            and (user.is_admin or not task["settings_only"])
        ]
        if not mine:
            continue
        translate = await _translator(hass, user.id)
        lines = [translate(text, t=task["title"]) for text, task in mine[:MAX_LINES]]
        if len(mine) > MAX_LINES:
            lines.append("…")
        await _send(
            hass, phone, translate("Tasks for today"), "\n".join(lines), "today"
        )


@callback
def async_setup_notifications(
    hass: HomeAssistant, store: TaskStore
) -> Callable[[], None]:
    """Look every morning; returns a function to stop."""

    async def morning(_now: datetime) -> None:
        await async_notify_morning(hass, store)

    return async_track_time_change(hass, morning, hour=MORNING_HOUR, minute=0, second=0)
