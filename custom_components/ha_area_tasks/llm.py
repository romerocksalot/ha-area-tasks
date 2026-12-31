"""Lets an AI work with the tasks through Home Assistant's MCP server.

Only while an admin has turned it on in the settings of the app. Changing tasks
is a separate choice there. An AI can never delete anything.
"""

from __future__ import annotations

from typing import Any
import uuid

import probatio
import voluptuous as vol

from homeassistant.auth.models import User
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

from .api import TASK, assignee_allowed, get_store, user_name
from .const import (
    DOMAIN,
    FROM_DONE,
    MAX_EVERY,
    MCP_SERVER,
    STATUS_DONE,
    STATUS_IDEA,
    STATUS_MATERIALS,
    STATUSES,
    TOGETHER,
    UNIT_MONTH,
    UNITS,
)
from .devices import devices_with_problems
from .notifications import async_notify_assigned
from .repeat import is_planned
from .store import ConflictError, TaskStore, is_overdue

MAX_APPROACH = 10000
MAX_TASKS = 100
PRIORITIES = {0: "can wait", 1: "normal", 2: "urgent"}
READ_ONLY = ToolAnnotations(
    read_only=True, destructive=False, idempotent=True, open_world=False
)
WRITE = ToolAnnotations(
    read_only=False, destructive=False, idempotent=False, open_world=False
)
PROMPT = (
    "The ha_area_tasks tools read the household tasks (chores and repairs) of this "
    "home: what needs doing, in which area, the notes, the materials and details "
    "such as paint and dimensions. Use them for questions about open tasks, what to "
    "buy, how to approach a task, or which devices have an empty battery or need "
    "attention in another way. They cannot delete anything. Photos are not "
    "included: when a task has photos that would help, ask the user to add them to "
    "the chat."
)
PROMPT_WRITE = (
    " You can also create and change tasks, but only when the user asks for it or "
    "agrees to it. When you have worked out with the user how to do a task, offer to "
    "save that as the approach of the task; the user can read it in the app."
)
EVERYONE = "everyone"
NO_AREA = "none"
NEVER = "never"


async def _user(hass: HomeAssistant, llm_context: LLMContext) -> User | None:
    """Return the person behind the request."""
    if not llm_context.context or not (user_id := llm_context.context.user_id):
        return None
    return await hass.auth.async_get_user(user_id)


async def _visible_tasks(
    hass: HomeAssistant, store: TaskStore, llm_context: LLMContext
) -> list[dict[str, Any]]:
    """Return the tasks this person can also see in the app."""
    user = await _user(hass, llm_context)
    admin = user is not None and user.is_admin
    return [task for task in store.tasks.values() if admin or not task["settings_only"]]


def _area_name(hass: HomeAssistant, area_id: str | None) -> str | None:
    area = ar.async_get(hass).async_get_area(area_id) if area_id else None
    return area.name if area else None


def _filled(values: dict[str, Any]) -> dict[str, Any]:
    """Leave out what is empty, so that the answer stays short."""
    return {key: value for key, value in values.items() if value not in (None, "", [])}


def _task(hass: HomeAssistant, task: dict[str, Any]) -> dict[str, Any]:
    """Describe a task in words that need no explanation."""
    return _filled(
        {
            "task_id": task["id"],
            "title": task["title"],
            "area": _area_name(hass, task["area_id"]),
            "about_home_assistant_itself": task["settings_only"] or None,
            "status": task["status"].replace("_", " "),
            "priority": PRIORITIES[task["priority"]],
            "deadline": task["due"],
            "overdue": is_overdue(task) or None,
            "repeats": _repeats(task),
            "planned_shows_up_on": task["show_from"] if is_planned(task) else None,
            "assigned_to": [
                EVERYONE if name == TOGETHER else name for name in task["assignees"]
            ],
            "note": task["note"],
            "materials": [
                {"name": item["name"], "already_have": item["have"]}
                for item in task["materials"]
            ],
            "number_of_photos": len(task["photos"]) or None,
            "has_approach": bool(task["approach"]) or None,
            "completed_at": task["completed_at"],
        }
    )


def _repeats(task: dict[str, Any]) -> str | None:
    if not (repeat := task["repeat"]):
        return None
    start = "when it is done" if repeat["from"] == FROM_DONE else "the deadline"
    return f"every {repeat['every']} {repeat['unit']}(s), counted from {start}"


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


def _open_task(store: TaskStore, device_id: str) -> dict[str, Any] | None:
    """Return the task that is still open for a device."""
    for task in store.tasks.values():
        if task["device_id"] == device_id and task["status"] != STATUS_DONE:
            return task
    return None


def _error(message: str) -> ToolResult:
    return ToolResult(data={"error": message}, error=True)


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
            return _error("AI access is off")
        user = await _user(hass, llm_context)
        if user and user.id in store.no_access:
            return _error("This user has no access to HA Area Tasks")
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
        "and materials. Urgent and overdue tasks come first. Repeating tasks that "
        "are planned for later are left out, unless you ask for them. "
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
            probatio.Optional(
                "planned",
                description="List only the repeating tasks that are planned for later.",
                default=False,
            ): bool,
        }
    )

    async def answer(self, hass, store, args, llm_context) -> ToolResult:
        """Return the tasks."""
        tasks = [
            task
            for task in await _visible_tasks(hass, store, llm_context)
            if is_planned(task) == args["planned"]
            and (
                args["planned"] or (task["status"] == STATUS_DONE) == args["completed"]
            )
        ]
        if wanted := args.get("area", "").strip().casefold():
            tasks = [
                task
                for task in tasks
                if (_area_name(hass, task["area_id"]) or "").casefold() == wanted
            ]
        if args["completed"] and not args["planned"]:
            tasks.sort(key=lambda task: task["completed_at"] or "", reverse=True)
        else:
            tasks.sort(
                key=lambda task: (
                    not is_overdue(task),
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
        "Get everything about one task, including the saved approach, and the paint, "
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
                        "approach": task["approach"],
                        "area_details": _area_details(store, task["area_id"]),
                    }
                )
        return _error("Task not found")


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
            if task["status"] != STATUS_DONE and not is_planned(task)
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


class ListDevicesTool(AreaTasksTool):
    """List the devices that need attention."""

    name = f"{DOMAIN}__list_devices_that_need_attention"
    title = "List devices that need attention"
    description = (
        "List the devices with an almost empty battery, that are unavailable, or "
        "whose temperature, humidity or CO2 passed the limit set in the app. Use "
        "this for questions about batteries. Also gives the task that is already "
        "open for a device. Only for admins."
    )
    parameters = probatio.Schema({})

    async def answer(self, hass, store, args, llm_context) -> ToolResult:
        """Return the devices."""
        user = await _user(hass, llm_context)
        if user is None or not user.is_admin:
            return _error("Only an admin can see the devices")
        devices = []
        for device in devices_with_problems(hass, store):
            task = _open_task(store, device["device_id"])
            del device["area_id"]
            devices.append(
                _filled({**device, "open_task_id": task["id"] if task else None})
            )
        return ToolResult(
            data={
                "total": len(devices),
                "battery_limit": f"{store.limits['battery']['value']}%"
                if store.limits["battery"]["enabled"]
                else "off",
                "devices": devices,
            }
        )


# What can be given both for a new task and for a change.
FIELDS = {
    probatio.Optional(
        "area", description=f"Name of an existing area, or '{NO_AREA}'."
    ): str,
    probatio.Optional("priority"): probatio.In(list(PRIORITIES.values())),
    probatio.Optional(
        "deadline", description="Date as YYYY-MM-DD, or empty for no deadline."
    ): str,
    probatio.Optional(
        "repeat_unit",
        description=(
            "For a task that has to come back. The deadline is the first time. "
            f"'{NEVER}' stops it."
        ),
    ): probatio.In([NEVER, *UNITS]),
    probatio.Optional(
        "repeat_every", description=f"Number of units, 1 to {MAX_EVERY}."
    ): int,
    probatio.Optional(
        "assigned_to",
        description="Names of one or more people, or an empty list for nobody.",
    ): [str],
    probatio.Optional(
        "status",
        description="'materials' means that something still has to be bought.",
    ): probatio.In([status.replace("_", " ") for status in STATUSES]),
    probatio.Optional(
        "add_materials", description="Names of things to buy, with the amount."
    ): [str],
    probatio.Optional(
        "approach",
        description=(
            "How to do this task, step by step, in the language of the user. Plain "
            "text without markdown, one step per line. Replaces the saved approach. "
            "The user can read this but not change it."
        ),
    ): str,
}


class WriteTool(AreaTasksTool):
    """Base for the tools that change a task."""

    annotations = WRITE

    async def answer(self, hass, store, args, llm_context) -> ToolResult:
        """Check the permission and save the task."""
        user = await _user(hass, llm_context)
        if not store.ai_write or user is None:
            return _error("Changing tasks is turned off in the settings of the app")
        try:
            return await self.write(hass, store, args, user)
        except (ValueError, ConflictError, vol.Invalid) as err:
            return _error(str(err))

    async def write(
        self, hass: HomeAssistant, store: TaskStore, args: dict[str, Any], user: User
    ) -> ToolResult:
        """Save the task."""
        raise NotImplementedError

    async def save(
        self,
        hass: HomeAssistant,
        store: TaskStore,
        task: dict[str, Any],
        args: dict[str, Any],
        user: User,
    ) -> ToolResult:
        """Apply the fields that were given to the task, and save it."""
        old = store.tasks.get(task["id"])
        task = {**task, "materials": list(task["materials"])}
        if "title" in args:
            task["title"] = args["title"].strip()
        if "area" in args:
            task["area_id"] = _find_area(hass, args["area"])
        if "priority" in args:
            task["priority"] = next(
                key for key, name in PRIORITIES.items() if name == args["priority"]
            )
        if "deadline" in args:
            task["due"] = args["deadline"].strip() or None
            if not task["due"]:
                task["repeat"] = None
        if (unit := args.get("repeat_unit")) == NEVER:
            task["repeat"] = None
        elif unit or "repeat_every" in args:
            repeat = {**(task.get("repeat") or {"unit": UNIT_MONTH})}
            repeat |= {"unit": unit} if unit else {}
            repeat |= {"every": args["repeat_every"]} if "repeat_every" in args else {}
            task["repeat"] = repeat
        if "status" in args:
            task["status"] = args["status"].replace(" ", "_")
        if "assigned_to" in args:
            task["assignees"] = _find_people(hass, store, args["assigned_to"])
        task["materials"] += [
            {"id": uuid.uuid4().hex, "name": name.strip(), "have": False}
            for name in args.get("add_materials", [])
            if name.strip()
        ]
        if not await assignee_allowed(hass, task, old):
            raise ValueError("Only an admin can be assigned to this task")
        approach = args.get("approach")
        if approach is not None and len(approach := approach.strip()) > MAX_APPROACH:
            raise ValueError(f"The approach is longer than {MAX_APPROACH} characters")
        before = old["assignees"] if old else []
        name = user_name(hass, user)
        saved = await store.async_save_task(dict(TASK(task)), name, approach)
        await async_notify_assigned(hass, store, saved, before, user, name)
        return ToolResult(
            data={"saved": {**_task(hass, saved), "approach": saved["approach"]}}
        )


def _find_area(hass: HomeAssistant, name: str) -> str | None:
    """Return the id of the area with this name."""
    wanted = name.strip().casefold()
    if wanted in ("", NO_AREA):
        return None
    areas = list(ar.async_get(hass).async_list_areas())
    for area in areas:
        if wanted in (area.name.casefold(), *(a.casefold() for a in area.aliases)):
            return area.id
    names = ", ".join(area.name for area in areas)
    raise ValueError(f"There is no area '{name}'. Areas: {names}")


def _find_people(hass: HomeAssistant, store: TaskStore, names: list[str]) -> list[str]:
    """Return the names of people as the app stores them."""
    people = [
        state.name
        for state in hass.states.async_all("person")
        if state.attributes.get("id") not in store.hidden_people
    ]
    known = {person.casefold(): person for person in people}
    found = []
    for name in filter(None, (name.strip() for name in names)):
        if name.casefold() == EVERYONE:
            found += people
        elif person := known.get(name.casefold()):
            found.append(person)
        else:
            raise ValueError(
                f"There is no person '{name}'. People: {', '.join(people)}"
            )
    return found


class CreateTaskTool(WriteTool):
    """Create a task."""

    name = f"{DOMAIN}__create_task"
    title = "Create a household task"
    description = (
        "Create a household task. Look in the list of tasks first, to avoid making "
        "the same task twice."
    )
    parameters = probatio.Schema(
        {
            probatio.Required("title", description="Short, what has to be done."): str,
            probatio.Optional("note"): str,
            probatio.Optional(
                "about_home_assistant_itself",
                description="For maintenance of Home Assistant. Only admins see it.",
                default=False,
            ): bool,
            probatio.Optional(
                "device_id",
                description=(
                    "For a device from the list of devices that need attention. "
                    "Only for admins; the area is filled in when you leave it out."
                ),
            ): str,
            **FIELDS,
        }
    )

    async def write(self, hass, store, args, user) -> ToolResult:
        """Create the task."""
        device_id = args.get("device_id") or None
        about_ha = args["about_home_assistant_itself"] or device_id is not None
        if about_ha and not user.is_admin:
            return _error("Only an admin can create this kind of task")
        area_id = None
        if device_id:
            devices = devices_with_problems(hass, store)
            device = next((d for d in devices if d["device_id"] == device_id), None)
            if device is None:
                return _error("This device is not in the list that needs attention")
            if task := _open_task(store, device_id):
                return _error(f"There already is an open task: {task['id']}")
            area_id = device["area_id"]
        task = {
            "id": uuid.uuid4().hex,
            "note": args.get("note", ""),
            "status": STATUS_MATERIALS if args.get("add_materials") else STATUS_IDEA,
            "assignee": "",
            "materials": [],
            "settings_only": about_ha,
            "device_id": device_id,
            "area_id": area_id,
        }
        return await self.save(hass, store, task, args, user)


class UpdateTaskTool(WriteTool):
    """Change a task."""

    name = f"{DOMAIN}__update_task"
    title = "Change a household task"
    description = (
        "Change a household task, or complete it with the status 'done'. Give only "
        "the fields that change. What the user wrote in the note and the list of "
        "materials stays; you can only add to it."
    )
    parameters = probatio.Schema(
        {
            probatio.Required(
                "task_id", description="The task_id from the list of tasks."
            ): str,
            probatio.Optional("title"): str,
            probatio.Optional(
                "add_to_note", description="Text to put below the current note."
            ): str,
            probatio.Optional(
                "materials_in_house",
                description="Names of materials on the task that are now in house.",
            ): [str],
            **FIELDS,
        }
    )

    async def write(self, hass, store, args, user) -> ToolResult:
        """Change the task."""
        old = store.tasks.get(args["task_id"])
        if old is None or (old["settings_only"] and not user.is_admin):
            return _error("Task not found")
        task = dict(old)
        if extra := args.get("add_to_note", "").strip():
            task["note"] = f"{old['note']}\n{extra}".strip()
        if bought := {n.strip().casefold() for n in args.get("materials_in_house", [])}:
            if unknown := bought - {m["name"].casefold() for m in old["materials"]}:
                return _error(f"Not on the task: {', '.join(sorted(unknown))}")
            task["materials"] = [
                {**item, "have": item["have"] or item["name"].casefold() in bought}
                for item in old["materials"]
            ]
        return await self.save(hass, store, task, args, user)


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
    tools: list[Tool] = [
        ListTasksTool(),
        GetTaskTool(),
        ListAreasTool(),
        ListDevicesTool(),
    ]
    if not store.ai_write:
        return LLMTools(tools=tools, prompt=PROMPT)
    return LLMTools(
        tools=[*tools, CreateTaskTool(), UpdateTaskTool()],
        prompt=PROMPT + PROMPT_WRITE,
    )
