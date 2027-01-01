"""The style and colours of the app, the same for everyone."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .store import TaskStore

_LOGGER = logging.getLogger(__name__)

APPEARANCE = vol.Schema(
    {
        # Follow the theme of Home Assistant instead of the glass style.
        vol.Required("home_assistant"): bool,
        vol.Required("colors"): vol.All(
            [vol.All(str, vol.Match(r"^#[0-9a-fA-F]{6}$"))], vol.Length(min=3, max=3)
        ),
    }
)


async def async_take_over_appearance(hass: HomeAssistant, store: TaskStore) -> None:
    """Use the choice of an admin from before 0.15.1, when everyone had their own.

    Home Assistant kept it with the user. The owner goes first, then the other admins.
    """
    if store.appearance:
        return
    users = [u for u in await hass.auth.async_get_users() if u.is_active and u.is_admin]
    try:
        # Not meant for integrations, so the app has to work without it too.
        from homeassistant.components.frontend.storage import (
            async_user_store,
        )

        for user in sorted(users, key=lambda user: not user.is_owner):
            old = (await async_user_store(hass, user.id)).data.get(DOMAIN)
            if not isinstance(old, dict) or "colors" not in old:
                continue
            try:
                appearance = APPEARANCE(
                    {
                        "home_assistant": old.get("theme") is True,
                        "colors": old["colors"],
                    }
                )
            except vol.Invalid:
                continue
            await store.async_set_appearance(appearance)
            return
    except Exception:
        _LOGGER.warning("Could not take over the style; choose it again under Settings")
