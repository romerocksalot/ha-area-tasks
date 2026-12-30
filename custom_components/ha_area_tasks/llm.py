"""Lets an AI read the tasks through Home Assistant's MCP server.

Read only, and only while an admin has turned it on in the settings of the app.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import probatio

from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.llm import (
    LLM_API_ASSIST,
    LLMContext,
    Tool,
    ToolAnnotations,
    ToolInput,
    ToolResult,
)
from homeassistant.util import dt as dt_util

from .api import get_store
from .const import DOMAIN, STATUS_DONE, TOGETHER
from .store import TaskStore

MCP_SERVER = "mcp_server"
MAX_TASKS = 100
PRIORITIES = {0: "can wait", 1: "normal", 2: "urgent"}
READ_ONLY = ToolAnnotations(
    read_only=True, destructive=False, idempotent=True, open_world=False
)
PROMPT = (
    "The ha_area_tasks tools read the household tasks (chores and repairs) of this "
    "home: what needs doing, in which area, the notes, the materials and details "
    "such as paint and dimensions. Use them for questions about open tasks, what to "
    "buy, or how to approach a task. They cannot change anything. Photos are not "
    "included: when a task has a photo that would help, ask the user to add it to "
    "the chat."
)


async def _is_admin(hass: HomeAssistant, llm_context: LLMContext) -> bool:
    """Return whether the person behind the request is an admin."""
    if not llm_context.context or not (user_id := llm_context.context.user_id):
        return False
    user = await hass.auth.async_get_user(user_id)
    return bool(user and user.is_admin)


async def _visible_tasks(
    hass: HomeAssistant, store: TaskStore, llm_context: LLMContext
) -> list[dict[str, Any]]:
    """Return the tasks this person can also see in the app."""
    admin = await _is_admin(hass, llm_context)
    return [task for task in store.tasks.values() if admin or not task["settings_only"]]


def _area_name(hass: HomeAssistant, area_id: str | None) -> str | None:
    area = ar.async_get(hass).async_get_area(area_id) if area_id else None
    return area.name if area else None


def _filled(values: dict[str, Any]) -> dict[str, Any]:
    """Leave out what is empty, so that the answer stays short."""
    return {key: value for key, value in values.items() if value not in (None, "", [])}


def _task(hass: HomeAssistant, task: dict[str, Any]) -> dict[str, Any]:
    """Describe a task in words that need no explanation."""
    done = task["status"] == STATUS_DONE
    today = dt_util.now().date()
    return _filled(
        {
            "task_id": task["id"],
            "title": task["title"],
            "area": "Home Assistant itself"
            if task["settings_only"]
            else _area_name(hass, task["area_id"]),
            "status": task["status"].replace("_", " "),
            "priority": PRIORITIES[task["priority"]],
            "deadline": task["due"],
            "overdue": True
            if task["due"] and not done and date.fromisoformat(task["due"]) < today
            else None,
            "assigned_to": "everyone together"
            if task["assignee"] == TOGETHER
            else task["assignee"],
            "note": task["note"],
            "materials": [
                {"name": item["name"], "already_have": item["have"]}
                for item in task["materials"]
            ],
            "has_photo": bool(task["photo"]) or None,
            "completed_at": task["completed_at"],
        }
    )


def _area_details(store: TaskStore, area_id: str | None) -> dict[str, Any]:
    details = store.areas.get(area_id or "", {})
    return _filled(
        {
            "wall_color": details.get("color"),
            "paint": details.get("paint"),
            "dimensions": details.get("size"),
            "floor": details.get("floor"),
            "light_bulbs": details.get("bulbs"),
            "note": details.get("note"),
        }
    )


class AreaTasksTool(Tool):
    """Base for the tools: checks that access is still on."""

    annotations = READ_ONLY
    integration = DOMAIN

    async def async_call(
        self, hass: HomeAssistant, tool_input: ToolInput, llm_context: LLMContext
    ) -> ToolResult:
        """Validate the input and answer."""
        store = get_store(hass)
        if store is None or not store.ai_access:
            return ToolResult(data={"error": "AI access is off"}, error=True)
        return await self.answer(
            hass, store, self.parameters(tool_input.tool_args), llm_context
        )

    async def answer(
        self,
        hass: HomeAssistant,
        store: TaskStore,
        args: dict[str, Any],
        llm_context: LLMContext,
    ) -> ToolResult:
        """Return the answer of the tool."""
        raise NotImplementedError


class ListTasksTool(AreaTasksTool):
    """List the tasks."""

    name = f"{DOMAIN}__list_tasks"
    title = "List household tasks"
    description = (
        "List the open household tasks with area, status, priority, deadline, note "
        "and materials. Urgent and overdue tasks come first. "
        f"Returns at most {MAX_TASKS} tasks."
    )
    parameters = probatio.Schema(
        {
            probatio.Optional(
                "area", description="Only tasks in the area with this name."
            ): str,
            probatio.Optional(
                "completed",
                description="List completed tasks, latest first, instead of open ones.",
                default=False,
            ): bool,
        }
    )

    async def answer(self, hass, store, args, llm_context) -> ToolResult:
        """Return the tasks."""
        tasks = [
            task
            for task in await _visible_tasks(hass, store, llm_context)
            if (task["status"] == STATUS_DONE) == args["completed"]
        ]
        if wanted := args.get("area", "").strip().casefold():
            tasks = [
                task
                for task in tasks
                if (_area_name(hass, task["area_id"]) or "").casefold() == wanted
            ]
        if args["completed"]:
            tasks.sort(key=lambda task: task["completed_at"] or "", reverse=True)
        else:
            today = dt_util.now().date().isoformat()
            tasks.sort(
                key=lambda task: (
                    not (task["due"] and task["due"] < today),
                    -task["priority"],
                    task["due"] or "9999",
                )
            )
        return ToolResult(
            data={
                "today": dt_util.now().date().isoformat(),
                "total": len(tasks),
                "tasks": [_task(hass, task) for task in tasks[:MAX_TASKS]],
            }
        )


class GetTaskTool(AreaTasksTool):
    """Get everything about one task."""

    name = f"{DOMAIN}__get_task"
    title = "Get a household task"
    description = (
        "Get everything about one task, including who made it and when, and the paint, "
        "dimensions, floor and other details of its area. Use this before giving "
        "advice on how to approach a task."
    )
    parameters = probatio.Schema(
        {
            probatio.Required(
                "task_id", description="The task_id from the list of tasks."
            ): str
        }
    )

    async def answer(self, hass, store, args, llm_context) -> ToolResult:
        """Return the task."""
        for task in await _visible_tasks(hass, store, llm_context):
            if task["id"] == args["task_id"]:
                history = {
                    key: task[key]
                    for key in ("created_by", "created_at", "started_by", "started_at")
                    + (("completed_by",) if task["completed_by"] else ())
                }
                return ToolResult(
                    data={
                        **_task(hass, task),
                        **_filled(history),
                        "area_details": _area_details(store, task["area_id"]),
                    }
                )
        return ToolResult(data={"error": "Task not found"}, error=True)


class ListAreasTool(AreaTasksTool):
    """List the areas with their details."""

    name = f"{DOMAIN}__list_areas"
    title = "List areas with paint and dimensions"
    description = (
        "List the areas of the home with the wall color, paint, dimensions, floor, "
        "light bulbs and note that were filled in, and the number of open tasks."
    )
    parameters = probatio.Schema({})

    async def answer(self, hass, store, args, llm_context) -> ToolResult:
        """Return the areas."""
        tasks = [
            task
            for task in await _visible_tasks(hass, store, llm_context)
            if task["status"] != STATUS_DONE and not task["settings_only"]
        ]
        return ToolResult(
            data={
                "areas": [
                    {
                        "area": area.name,
                        "open_tasks": sum(task["area_id"] == area.id for task in tasks),
                        **_area_details(store, area.id),
                    }
                    for area in ar.async_get(hass).async_list_areas()
                ]
            }
        )


@callback
def async_get_tools(
    hass: HomeAssistant, llm_context: LLMContext, api_id: str
) -> LLMTools | None:
    """Offer the tools to the MCP server while an admin has turned this on."""
    if api_id != LLM_API_ASSIST or llm_context.platform != MCP_SERVER:
        return None
    store = get_store(hass)
    if store is None or not store.ai_access:
        return None
    return LLMTools(
        tools=[ListTasksTool(), GetTaskTool(), ListAreasTool()], prompt=PROMPT
    )
