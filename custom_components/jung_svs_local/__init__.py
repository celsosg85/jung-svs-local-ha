"""JUNG SV Server Local integration."""

from __future__ import annotations

from aiohttp import CookieJar

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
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
    DEFAULT_PORT,
    DEFAULT_VENETIAN_CALIBRATION_MATCH,
    DEFAULT_VENETIAN_CLOSED_SVS_POSITION,
    DEFAULT_VENETIAN_NORMALIZE_DELAY,
    DEFAULT_VENETIAN_READY_DELAY,
    DEFAULT_VENETIAN_READY_SVS_POSITION,
    DOMAIN,
    PLATFORMS,
    SV_SERVER_DEVICE_ID,
)
from .coordinator import JungSvsCoordinator

JungSvsConfigEntry = ConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: JungSvsConfigEntry) -> bool:
    """Set up JUNG SV Server Local from a config entry."""
    data = entry.data
    host = data[CONF_HOST]
    port = data.get(CONF_PORT, DEFAULT_PORT)
    use_ssl = data.get(CONF_USE_SSL, False)

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, SV_SERVER_DEVICE_ID)},
        manufacturer="JUNG",
        model="Smart Visu Server",
        name=f"JUNG SV Server {host}",
        configuration_url=f"{'https' if use_ssl else 'http'}://{host}:{port}",
    )

    session = async_create_clientsession(hass, cookie_jar=CookieJar(unsafe=True))
    client = JungSvsClient(
        session,
        host,
        data.get(CONF_USERNAME, ""),
        data.get(CONF_PASSWORD, ""),
        port=port,
        use_ssl=use_ssl,
        venetian_calibration_match=data.get(
            CONF_VENETIAN_CALIBRATION_MATCH,
            DEFAULT_VENETIAN_CALIBRATION_MATCH,
        ),
        venetian_closed_svs_position=data.get(
            CONF_VENETIAN_CLOSED_SVS_POSITION,
            DEFAULT_VENETIAN_CLOSED_SVS_POSITION,
        ),
        venetian_ready_svs_position=data.get(
            CONF_VENETIAN_READY_SVS_POSITION,
            DEFAULT_VENETIAN_READY_SVS_POSITION,
        ),
        venetian_ready_delay=data.get(
            CONF_VENETIAN_READY_DELAY,
            DEFAULT_VENETIAN_READY_DELAY,
        ),
        venetian_normalize_delay=data.get(
            CONF_VENETIAN_NORMALIZE_DELAY,
            DEFAULT_VENETIAN_NORMALIZE_DELAY,
        ),
    )
    coordinator = JungSvsCoordinator(hass, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await coordinator.async_start_events()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: JungSvsConfigEntry) -> bool:
    """Unload a config entry."""
    await entry.runtime_data.async_stop_events()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
