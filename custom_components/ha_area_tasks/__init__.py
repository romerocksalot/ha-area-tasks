"""HA Area Tasks: household tasks per area, with a panel in the sidebar."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import async_register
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
from .store import TaskStore

type AreaTasksConfigEntry = ConfigEntry[TaskStore]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]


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
    entry.runtime_data = store

    # Admins can change the name and icon in the app; Home Assistant keeps those itself.
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="ha-area-tasks-panel",
        sidebar_title=entry.options.get(CONF_SIDEBAR_TITLE)
        or default_title(hass.config.language),
        sidebar_icon="mdi:format-paint",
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
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AreaTasksConfigEntry) -> bool:
    """Remove the panel; the tasks stay on disk."""
    frontend.async_remove_panel(hass, PANEL_URL)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
