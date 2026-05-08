"""Light platform for JUNG SV Server Local."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SV_SERVER_DEVICE_ID
from .coordinator import JungSvsCoordinator
from .models import SvsFunction

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up SV Server light entities."""
    coordinator: JungSvsCoordinator = entry.runtime_data
    entities = [
        JungSvsLight(coordinator, function_key)
        for function_key, fn in coordinator.data.items()
        if fn.is_light_like
    ]
    async_add_entities(entities)
    _LOGGER.info("Added %s JUNG SV Server light entities", len(entities))


class JungSvsLight(CoordinatorEntity[JungSvsCoordinator], LightEntity):
    """A JUNG SV Server light function."""

    _attr_has_entity_name = False
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator: JungSvsCoordinator, function_key: str) -> None:
        """Initialize the light."""
        super().__init__(coordinator)
        self._function_key = function_key
        self._attr_unique_id = f"{DOMAIN}_{function_key}"

    @property
    def _function(self) -> SvsFunction | None:
        return self.coordinator.data.get(self._function_key)

    @property
    def name(self) -> str | None:
        """Return the name."""
        fn = self._function
        return fn.name if fn else self._function_key

    @property
    def device_info(self) -> dict[str, Any]:
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self._function_key)},
            "name": self.name,
            "manufacturer": "JUNG",
            "model": "Smart Visu Server function",
            "via_device": (DOMAIN, SV_SERVER_DEVICE_ID),
        }

    @property
    def available(self) -> bool:
        """Return whether the entity is available."""
        return self._function is not None and self.coordinator.last_update_success

    @property
    def is_on(self) -> bool | None:
        """Return true if light is on."""
        fn = self._function
        return fn.is_on if fn else None

    @property
    def brightness(self) -> int | None:
        """Return brightness."""
        fn = self._function
        return fn.brightness if fn else None

    @property
    def color_mode(self) -> ColorMode:
        """Return current color mode."""
        return ColorMode.BRIGHTNESS

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the light on."""
        await self.coordinator.client.async_turn_on(
            self._function_key, brightness=kwargs.get("brightness")
        )
        await asyncio.sleep(1.5)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the light off."""
        await self.coordinator.client.async_turn_off(self._function_key)
        await asyncio.sleep(1.5)
        await self.coordinator.async_request_refresh()
