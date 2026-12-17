"""Config flow for the Open Home Jobs integration."""

import asyncio
import logging
from typing import Any, override

import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import JobBoardError, async_get_jobs
from .const import CONF_ORGANIZATIONS, DOMAIN, ORGANIZATIONS

_LOGGER = logging.getLogger(__name__)

_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(
            CONF_ORGANIZATIONS, default=list(ORGANIZATIONS)
        ): SelectSelector(
            SelectSelectorConfig(
                mode=SelectSelectorMode.LIST,
                multiple=True,
                options=list(ORGANIZATIONS),
                translation_key=CONF_ORGANIZATIONS,
            )
        )
    }
)


class OpenHomeJobsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Open Home Jobs."""

    VERSION = 1

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select the organizations to follow."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_validate(user_input)
            if not errors:
                return self.async_create_entry(title="Open Home Jobs", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(_DATA_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the organizations to follow."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_validate(user_input)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                _DATA_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def _async_validate(self, user_input: dict[str, Any]) -> dict[str, str]:
        """Return the errors in the user input."""
        boards: list[str] = user_input[CONF_ORGANIZATIONS]
        if not boards:
            return {CONF_ORGANIZATIONS: "no_organization"}
        session = async_get_clientsession(self.hass)
        try:
            await asyncio.gather(*(async_get_jobs(session, board) for board in boards))
        except JobBoardError as err:
            _LOGGER.debug("Reading the job boards failed: %s", err)
            return {"base": "cannot_connect"}
        return {}
