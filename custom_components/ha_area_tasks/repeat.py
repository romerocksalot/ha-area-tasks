"""Repeating tasks: when the next one is due, and when it shows up in the lists."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

from .const import FROM_DONE, STATUS_DONE, STATUS_IN_PROGRESS, UNIT_WEEK, UNIT_YEAR


def _add(start: date, repeat: dict[str, Any], times: int = 1) -> date:
    """Return the date a number of periods later.

    The frontend does the same for its example, in 'volgende'. Keep both the same.
    """
    count = repeat["every"] * times
    if repeat["unit"] == UNIT_WEEK:
        return start + timedelta(weeks=count)
    if repeat["unit"] == UNIT_YEAR:
        count *= 12
    year, month = divmod(start.year * 12 + start.month - 1 + count, 12)
    # The 31st becomes the last day of a shorter month, without staying there.
    day = start.day if repeat["from"] == FROM_DONE else repeat["day"]
    return date(year, month + 1, min(day, monthrange(year, month + 1)[1]))


def next_due(due: str, repeat: dict[str, Any], today: date) -> date:
    """Return the deadline of the task after this one."""
    planned = date.fromisoformat(due)
    if repeat["from"] == FROM_DONE:
        following = _add(today, repeat)
        if repeat["unit"] == UNIT_WEEK:
            # Stay on the same day of the week: the nearest one.
            shift = (planned.weekday() - following.weekday() + 3) % 7 - 3
            following += timedelta(days=shift)
        return following
    # Skip the dates that have passed already.
    times = 1
    while (following := _add(planned, repeat, times)) <= today:
        times += 1
    return following


def show_from(due: str, repeat: dict[str, Any]) -> str:
    """Return the day on which a planned task shows up in the lists."""
    short = repeat["unit"] == UNIT_WEEK and repeat["every"] < 4
    days = timedelta(days=2 if short else 14)
    return (date.fromisoformat(due) - days).isoformat()


def is_planned(task: dict[str, Any]) -> bool:
    """Return whether a repeating task waits for its time."""
    return bool(
        task["show_from"]
        and task["status"] not in (STATUS_IN_PROGRESS, STATUS_DONE)
        and task["show_from"] > dt_util.now().date().isoformat()
    )
