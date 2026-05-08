"""Config flow for JUNG SV Server Local."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from aiohttp import CookieJar

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import JungSvsClient
from .const import (
    CONF_HOST,
    CONF_PORT,
    CONF_USE_SSL,
    CONF_VENETIAN_CALIBRATION_MATCH,
    CONF_VENETIAN_CLOSED_SVS_POSITION,
    CONF_VENETIAN_NORMALIZE_DELAY,
    CONF_VENETIAN_READY_DELAY,
    CONF_VENETIAN_READY_SVS_POSITION,
    DEFAULT_VENETIAN_CALIBRATION_MATCH,
    DEFAULT_VENETIAN_CLOSED_SVS_POSITION,
    DEFAULT_VENETIAN_NORMALIZE_DELAY,
    DEFAULT_VENETIAN_READY_DELAY,
    DEFAULT_VENETIAN_READY_SVS_POSITION,
    DEFAULT_HOST,
    DEFAULT_PORT,
    DOMAIN,
)
from .exceptions import JungSvsAuthError, JungSvsConnectionError


class JungSvsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for JUNG SV Server Local."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()

            session = async_create_clientsession(
                self.hass, cookie_jar=CookieJar(unsafe=True)
            )
            client = JungSvsClient(
                session,
                host,
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                port=user_input.get(CONF_PORT, DEFAULT_PORT),
                use_ssl=user_input.get(CONF_USE_SSL, False),
            )
            try:
                await client.async_login()
                await client.async_get_functions()
            except JungSvsAuthError:
                errors["base"] = "invalid_auth"
            except JungSvsConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"JUNG SV Server {host}",
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
                    vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                    vol.Required(CONF_USE_SSL, default=False): bool,
                    vol.Optional(CONF_USERNAME, default=""): str,
                    vol.Optional(CONF_PASSWORD, default=""): str,
                    vol.Optional(
                        CONF_VENETIAN_CALIBRATION_MATCH,
                        default=DEFAULT_VENETIAN_CALIBRATION_MATCH,
                    ): str,
                    vol.Optional(
                        CONF_VENETIAN_CLOSED_SVS_POSITION,
                        default=DEFAULT_VENETIAN_CLOSED_SVS_POSITION,
                    ): int,
                    vol.Optional(
                        CONF_VENETIAN_READY_SVS_POSITION,
                        default=DEFAULT_VENETIAN_READY_SVS_POSITION,
                    ): int,
                    vol.Optional(
                        CONF_VENETIAN_READY_DELAY,
                        default=DEFAULT_VENETIAN_READY_DELAY,
                    ): float,
                    vol.Optional(
                        CONF_VENETIAN_NORMALIZE_DELAY,
                        default=DEFAULT_VENETIAN_NORMALIZE_DELAY,
                    ): float,
                }
            ),
            errors=errors,
        )
