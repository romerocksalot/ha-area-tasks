"""HA Area Tasks: household tasks per area, with a panel in the sidebar."""

from __future__ import annotations

from pathlib import Path

from homeassistant.auth import EVENT_USER_REMOVED, EVENT_USER_UPDATED
from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import async_register, keep_an_admin
from .const import (
    CONF_SIDEBAR_TITLE,
    DOMAIN,
    OUTDOOR,
    OUTDOOR_EXACT,
    PANEL_URL,
    STATIC_URL,
    TITLES,
    default_title,
)
from .appearance import async_take_over_appearance
from .notifications import async_setup_notifications
from .store import TaskStore

type AreaTasksConfigEntry = ConfigEntry[TaskStore]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register what stays available until Home Assistant restarts."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    async_register(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AreaTasksConfigEntry) -> bool:
    """Load the tasks and add the panel."""
    store = TaskStore(hass)
    await store.async_load()
    await async_take_over_appearance(hass, store)
    entry.runtime_data = store

    async def user_changed(_event: Event) -> None:
        await keep_an_admin(hass, store)

    await keep_an_admin(hass, store)
    for event in (EVENT_USER_UPDATED, EVENT_USER_REMOVED):
        entry.async_on_unload(hass.bus.async_listen(event, user_changed))

    # Admins can change the name and icon in the app; Home Assistant keeps those itself.
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="ha-area-tasks-panel",
        sidebar_title=entry.options.get(CONF_SIDEBAR_TITLE)
        or default_title(hass.config.language),
        # The app shows its own coloured paint bucket for this icon (pot.js).
        sidebar_icon="mdi:bucket",
        module_url=f"{STATIC_URL}/panel.js?v={version}",
        config={
            "page": f"{STATIC_URL}/index.html?v={version}",
            "version": str(version),
            "titles": TITLES,
            "outdoor": {"parts": OUTDOOR, "names": OUTDOOR_EXACT},
        },
    )
    # Shows the number of overdue tasks at the panel in the sidebar.
    badge = f"{STATIC_URL}/badge.js?v={version}"
    frontend.add_extra_js_url(hass, badge)
    entry.async_on_unload(lambda: frontend.remove_extra_js_url(hass, badge))
    entry.async_on_unload(async_setup_notifications(hass, store))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AreaTasksConfigEntry) -> bool:
    """Remove the panel; the tasks stay on disk."""
    frontend.async_remove_panel(hass, PANEL_URL)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
