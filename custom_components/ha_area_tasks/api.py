"""WebSocket commands and the photo endpoint used by the panel."""

from __future__ import annotations

from http import HTTPStatus
import re
from typing import Any
import uuid

from aiohttp import web
import voluptuous as vol

from homeassistant.auth.models import User
from homeassistant.components import websocket_api
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from .appearance import APPEARANCE
from .const import (
    DEFAULT_LIMITS,
    DOMAIN,
    FROM_DEADLINE,
    FROM_DONE,
    MAX_EVERY,
    MAX_PHOTO_BYTES,
    MAX_PHOTOS,
    MCP_SERVER,
    PHOTO_URL,
    STATUSES,
    TITLES,
    TOGETHER,
    UNITS,
)
from .notifications import async_notify_assigned, async_notify_on, phones
from .store import ConflictError, TaskStore

PHOTO_NAME = re.compile(r"[0-9a-f]{32}\.jpg\Z")
PHOTO = vol.All(cv.string, vol.Match(PHOTO_NAME))
ID = vol.All(cv.string, vol.Match(r"^[A-Za-z0-9_-]{1,64}$"))


def text(limit: int) -> vol.All:
    """Return a validator for text up to a length."""
    return vol.All(cv.string, vol.Length(max=limit))


TASK = vol.Schema(
    {
        vol.Required("id"): ID,
        vol.Required("title"): vol.All(cv.string, vol.Length(min=1, max=200)),
        vol.Optional("area_id", default=None): vol.Any(None, text(255)),
        vol.Optional("device_id", default=None): vol.Any(None, text(255)),
        vol.Optional("priority", default=1): vol.All(int, vol.Range(min=0, max=2)),
        vol.Required("status"): vol.In(STATUSES),
        vol.Optional("due", default=None): vol.Any(
            None, vol.All(cv.date, lambda value: value.isoformat())
        ),
        # The first person. A page from before 0.12 that is still open only knows this.
        vol.Optional("assignee", default=""): text(200),
        vol.Optional("assignees"): vol.All([text(200)], vol.Length(max=50)),
        vol.Optional("note", default=""): text(5000),
        # The first photo. A page from before 0.9.1 that is still open only knows this.
        vol.Optional("photo", default=None): vol.Any(None, PHOTO),
        vol.Optional("photos"): vol.All([PHOTO], vol.Length(max=MAX_PHOTOS)),
        vol.Optional("materials", default=list): vol.All(
            [
                {
                    vol.Required("id"): ID,
                    vol.Required("name"): text(200),
                    vol.Optional("have", default=False): bool,
                }
            ],
            vol.Length(max=100),
        ),
        # Hidden from everyone but admins.
        vol.Optional("settings_only", default=False): bool,
        # Left out by a page from before 0.14 that is still open.
        vol.Optional("repeat"): vol.Any(
            None,
            {
                vol.Required("unit"): vol.In(UNITS),
                vol.Optional("every", default=1): vol.All(
                    int, vol.Range(min=1, max=MAX_EVERY)
                ),
                vol.Optional("from", default=FROM_DONE): vol.In(
                    [FROM_DONE, FROM_DEADLINE]
                ),
            },
        ),
        vol.Optional("rev", default=0): int,
    },
    extra=vol.REMOVE_EXTRA,
)
AREA = vol.Schema(
    {
        vol.Optional("color", default=""): vol.Any("", vol.Match(r"^#[0-9a-fA-F]{6}$")),
        vol.Optional("paint", default=""): text(500),
        vol.Optional("size", default=""): text(500),
        vol.Optional("floor", default=""): text(500),
        vol.Optional("bulbs", default=""): text(500),
        vol.Optional("note", default=""): text(5000),
    },
    extra=vol.REMOVE_EXTRA,
)


def get_store(hass: HomeAssistant) -> TaskStore | None:
    """Return the store, or None while the integration is not loaded."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


def user_name(hass: HomeAssistant, user: User) -> str:
    """Return the person name of a user, or else the user name."""
    for state in hass.states.async_all("person"):
        if state.attributes.get("user_id") == user.id:
            return state.name
    return user.name or "?"


def mcp_active(hass: HomeAssistant) -> bool:
    """Return whether the MCP server of Home Assistant is on."""
    return bool(hass.config_entries.async_loaded_entries(MCP_SERVER))


async def admins_with_access(hass: HomeAssistant, store: TaskStore) -> set[str]:
    """Return the users that can manage the app."""
    return {
        user.id
        for user in await hass.auth.async_get_users()
        if user.is_active
        and user.is_admin
        and not user.system_generated
        and user.id not in store.no_access
    }


async def keep_an_admin(hass: HomeAssistant, store: TaskStore) -> None:
    """Give admins their access back when no admin has it anymore.

    That can happen when Home Assistant removes or changes a user. Without this,
    nobody could give access again.
    """
    if not store.no_access or await admins_with_access(hass, store):
        return
    users = await hass.auth.async_get_users()
    admins = {user.id for user in users if user.is_admin}
    await store.async_set_access([i for i in store.no_access if i not in admins])
    hass.bus.async_fire(EVENT_PANELS_UPDATED)


async def assignee_allowed(
    hass: HomeAssistant, new: dict[str, Any], old: dict[str, Any] | None
) -> bool:
    """Return whether everyone it is assigned to may get this task.

    Only admins can get a task that is hidden from others. An assignment that was
    already there does not block other changes.
    """
    if not new["settings_only"]:
        return True
    names = set(new.get("assignees", [new["assignee"]])) - {"", TOGETHER}
    if old and old["settings_only"]:
        names -= set(old["assignees"])
    if not names:
        return True
    for state in hass.states.async_all("person"):
        if state.name in names and (user_id := state.attributes.get("user_id")):
            user = await hass.auth.async_get_user(user_id)
            if user and user.is_admin:
                names.discard(state.name)
    return not names


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register all commands and views."""
    for command in (
        ws_subscribe,
        ws_save_task,
        ws_delete_task,
        ws_save_area,
        ws_mute,
        ws_save_limit,
        ws_hide_person,
        ws_set_access,
        ws_set_ai_access,
        ws_set_area_sensors,
        ws_set_calendar,
        ws_phones,
        ws_set_notify,
        ws_names,
        ws_save_names,
        ws_set_appearance,
    ):
        websocket_api.async_register_command(hass, command)
    hass.http.register_view(PhotoUploadView)
    hass.http.register_view(PhotoView)


@callback
def _store_or_error(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> TaskStore | None:
    if (store := get_store(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "HA Area Tasks is not loaded")
    elif connection.user.id in store.no_access:
        connection.send_error(msg["id"], "no_access", "No access to HA Area Tasks")
        return None
    return store


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def ws_subscribe(hass, connection, msg) -> None:
    """Send the full state now and after every change."""
    if (store := get_store(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "HA Area Tasks is not loaded")
        return

    @callback
    def send() -> None:
        # Stay subscribed without access, so that the app opens once it is given.
        if connection.user.id in store.no_access:
            connection.send_event(msg["id"], {"denied": True})
            return
        state = {**store.as_dict(), "ai_active": store.ai_access and mcp_active(hass)}
        if not connection.user.is_admin:
            state["tasks"] = [t for t in state["tasks"] if not t["settings_only"]]
            del state["no_access"], state["notify"]
        connection.send_event(msg["id"], state)

    connection.subscriptions[msg["id"]] = store.async_listen(send)
    connection.send_result(msg["id"])
    send()


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/save_task", vol.Required("task"): TASK}
)
@websocket_api.async_response
async def ws_save_task(hass, connection, msg) -> None:
    """Create or change a task."""
    if store := _store_or_error(hass, connection, msg):
        new, old = msg["task"], store.tasks.get(msg["task"]["id"])
        before = old["assignees"] if old else []
        if not connection.user.is_admin and (
            new["settings_only"] or (old and old["settings_only"])
        ):
            connection.send_error(msg["id"], "unauthorized", "Unauthorized")
            return
        if not await assignee_allowed(hass, new, old):
            connection.send_error(msg["id"], "not_admin", "Assignee is not an admin")
            return
        try:
            name = user_name(hass, connection.user)
            task = await store.async_save_task(new, name)
        except ConflictError as err:
            connection.send_error(msg["id"], "conflict", str(err))
        else:
            connection.send_result(msg["id"], task)
            # An undone delete is not a new task.
            if old or task["rev"] == 1:
                await async_notify_assigned(
                    hass, store, task, before, connection.user, name
                )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delete_task", vol.Required("task_id"): ID}
)
@websocket_api.async_response
async def ws_delete_task(hass, connection, msg) -> None:
    """Delete a task."""
    if store := _store_or_error(hass, connection, msg):
        old = store.tasks.get(msg["task_id"])
        if old and old["settings_only"] and not connection.user.is_admin:
            connection.send_error(msg["id"], "unauthorized", "Unauthorized")
            return
        await store.async_delete_task(msg["task_id"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save_area",
        vol.Required("area_id"): text(255),
        vol.Required("details"): AREA,
    }
)
@websocket_api.async_response
async def ws_save_area(hass, connection, msg) -> None:
    """Save the details of an area."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_save_area(msg["area_id"], msg["details"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mute_device",
        vol.Required("device_id"): text(255),
        vol.Required("muted"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_mute(hass, connection, msg) -> None:
    """Turn alerts for a device off or on; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_mute(msg["device_id"], msg["muted"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save_limit",
        vol.Required("kind"): vol.In(DEFAULT_LIMITS),
        vol.Required("enabled"): bool,
        vol.Required("value"): vol.All(
            vol.Any(int, float), vol.Range(min=-50, max=10000)
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_limit(hass, connection, msg) -> None:
    """Change when devices ask for attention; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_save_limit(
            msg["kind"], {"enabled": msg["enabled"], "value": msg["value"]}
        )
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/hide_person",
        vol.Required("person_id"): text(255),
        vol.Required("hidden"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_hide_person(hass, connection, msg) -> None:
    """Choose who is offered when assigning a task; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_hide_person(msg["person_id"], msg["hidden"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_access",
        vol.Required("user_id"): text(255),
        vol.Required("allowed"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_access(hass, connection, msg) -> None:
    """Choose who can use the app; admins only."""
    if store := _store_or_error(hass, connection, msg):
        user_id = msg["user_id"]
        denied = [item for item in store.no_access if item != user_id]
        if not msg["allowed"]:
            if await admins_with_access(hass, store) == {user_id}:
                connection.send_error(msg["id"], "last_admin", "An admin needs access")
                return
            denied.append(user_id)
        await store.async_set_access(denied)
        # Makes every open sidebar look again whether it may show the app.
        hass.bus.async_fire(EVENT_PANELS_UPDATED)
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_ai_access",
        vol.Required("enabled"): bool,
        vol.Optional("write", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_ai_access(hass, connection, msg) -> None:
    """Allow or stop an AI reading and changing tasks; admins only."""
    if store := _store_or_error(hass, connection, msg):
        # Turning something off is always possible.
        turns_on = (msg["enabled"] and not store.ai_access) or (
            msg["write"] and not store.ai_write
        )
        if turns_on and not mcp_active(hass):
            connection.send_error(msg["id"], "no_mcp_server", "MCP server is not on")
            return
        await store.async_set_ai_access(msg["enabled"], msg["write"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_area_sensors",
        vol.Required("enabled"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_area_sensors(hass, connection, msg) -> None:
    """Add or remove the sensor of every area; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_set_area_sensors(msg["enabled"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/set_calendar", vol.Required("enabled"): bool}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_calendar(hass, connection, msg) -> None:
    """Add or remove the calendar with deadlines; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_set_calendar(msg["enabled"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/phones"})
@websocket_api.require_admin
@callback
def ws_phones(hass, connection, msg) -> None:
    """Return the devices that can get notifications; admins only."""
    if _store_or_error(hass, connection, msg):
        connection.send_result(
            msg["id"],
            [{key: p[key] for key in ("id", "name", "user_id")} for p in phones(hass)],
        )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_notify",
        vol.Required("phone_id"): text(255),
        vol.Required("enabled"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_notify(hass, connection, msg) -> None:
    """Turn notifications on a device on or off; admins only."""
    if store := _store_or_error(hass, connection, msg):
        known = {phone["id"]: phone for phone in phones(hass)}
        phone = known.get(msg["phone_id"])
        if msg["enabled"] and phone is None:
            connection.send_error(msg["id"], "not_found", "Device not found")
            return
        others = [item for item in store.notify if item != msg["phone_id"]]
        await store.async_set_notify(
            [*others, msg["phone_id"]] if msg["enabled"] else others
        )
        connection.send_result(msg["id"])
        if phone and msg["enabled"]:
            await async_notify_on(hass, phone)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/names"})
@callback
def ws_names(hass, connection, msg) -> None:
    """Return the name of the app per language, for the sidebar."""
    if store := _store_or_error(hass, connection, msg):
        connection.send_result(msg["id"], store.names)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save_names",
        vol.Required("names"): {vol.In(TITLES): text(40)},
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_names(hass, connection, msg) -> None:
    """Change the name of the app per language; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_save_names(msg["names"])
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_appearance",
        vol.Required("appearance"): APPEARANCE,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_appearance(hass, connection, msg) -> None:
    """Change the style and colours for everyone; admins only."""
    if store := _store_or_error(hass, connection, msg):
        await store.async_set_appearance(msg["appearance"])
        connection.send_result(msg["id"])


class PhotoUploadView(HomeAssistantView):
    """Receive a photo as a JPEG body."""

    url = PHOTO_URL
    name = "api:ha_area_tasks:photo_upload"

    async def post(self, request: web.Request) -> web.Response:
        """Store the photo and return its name."""
        hass: HomeAssistant = request.app["hass"]
        if (store := get_store(hass)) is None:
            return self.json_message("Not loaded", HTTPStatus.SERVICE_UNAVAILABLE)
        if request[KEY_HASS_USER].id in store.no_access:
            return self.json_message("No access", HTTPStatus.FORBIDDEN)
        if (request.content_length or 0) > MAX_PHOTO_BYTES:
            return self.json_message("Too large", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        data = await request.read()
        if len(data) > MAX_PHOTO_BYTES or data[:3] != b"\xff\xd8\xff":
            return self.json_message("Only JPEG up to 8 MB", HTTPStatus.BAD_REQUEST)
        name = f"{uuid.uuid4().hex}.jpg"
        await hass.async_add_executor_job((store.photo_dir / name).write_bytes, data)
        return self.json({"photo": name})


class PhotoView(HomeAssistantView):
    """Serve a photo to logged-in users only."""

    url = PHOTO_URL + "/{name}"
    name = "api:ha_area_tasks:photo"

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        """Return the photo."""
        hass: HomeAssistant = request.app["hass"]
        store = get_store(hass)
        if store is None or not PHOTO_NAME.match(name):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        if request[KEY_HASS_USER].id in store.no_access:
            return web.Response(status=HTTPStatus.FORBIDDEN)
        path = store.photo_dir / name
        if not await hass.async_add_executor_job(path.is_file):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.FileResponse(
            path, headers={"Cache-Control": "private, max-age=604800"}
        )
