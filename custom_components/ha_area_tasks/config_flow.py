"""Config flow for HA Area Tasks."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_SIDEBAR_TITLE, DOMAIN, default_title


def _schema(title: str) -> vol.Schema:
    return vol.Schema({vol.Required(CONF_SIDEBAR_TITLE, default=title): str})


class AreaTasksConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the integration; the only question is the name in the sidebar."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the only step."""
        if user_input is not None:
            return self.async_create_entry(
                title="HA Area Tasks", data={}, options=user_input
            )
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(default_title(self.hass.config.language)),
        )
