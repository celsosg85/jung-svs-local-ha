"""Cover platform for JUNG SV Server Local."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SV_SERVER_DEVICE_ID
from .coordinator import JungSvsCoordinator
from .models import SvsFunction

_LOGGER = logging.getLogger(__name__)

ATTR_TILT_POSITION = "tilt_position"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up SV Server cover entities."""
    coordinator: JungSvsCoordinator = entry.runtime_data
    entities = [
        JungSvsCover(coordinator, function_key)
        for function_key, fn in coordinator.data.items()
        if fn.is_cover_like
    ]
    async_add_entities(entities)
    _LOGGER.info("Added %s JUNG SV Server cover entities", len(entities))


class JungSvsCover(CoordinatorEntity[JungSvsCoordinator], CoverEntity):
    """A JUNG SV Server cover function."""

    _attr_device_class = CoverDeviceClass.SHADE
    _attr_has_entity_name = False
    _BASE_FEATURES = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )

    def __init__(self, coordinator: JungSvsCoordinator, function_key: str) -> None:
        """Initialize the cover."""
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
    def current_cover_position(self) -> int | None:
        """Return current cover position: 0 closed, 100 open."""
        fn = self._function
        return self.coordinator.client.cover_position(fn) if fn else None

    @property
    def current_cover_tilt_position(self) -> int | None:
        """Return current venetian blind tilt position."""
        fn = self._function
        return fn.cover_tilt_position if fn else None

    @property
    def supported_features(self) -> CoverEntityFeature:
        """Return supported cover features."""
        fn = self._function
        features = self._BASE_FEATURES
        if fn is not None and "bladeangle" in fn.states:
            features |= CoverEntityFeature.SET_TILT_POSITION
        return features

    @property
    def is_closed(self) -> bool | None:
        """Return whether the cover is closed."""
        position = self.current_cover_position
        return None if position is None else position <= 0

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the cover."""
        await self.coordinator.client.async_open_cover(self._function_key)
        await asyncio.sleep(1.5)
        await self.coordinator.async_request_refresh()

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the cover."""
        await self.coordinator.client.async_close_cover(self._function_key)
        await asyncio.sleep(1.5)
        await self.coordinator.async_request_refresh()

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the cover."""
        await self.coordinator.client.async_stop_cover(self._function_key)
        await asyncio.sleep(1.0)
        await self.coordinator.async_request_refresh()

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Set cover position."""
        position = kwargs[ATTR_POSITION]
        await self.coordinator.client.async_set_cover_position(
            self._function_key, position
        )
        await asyncio.sleep(1.5)
        await self.coordinator.async_request_refresh()

    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        """Set venetian blind tilt position."""
        tilt_position = kwargs[ATTR_TILT_POSITION]
        fn = self._function
        await self.coordinator.client.async_set_cover_tilt_position(
            self._function_key,
            tilt_position,
            venetian=fn.is_venetian_like if fn is not None else False,
        )
        await asyncio.sleep(1.5)
        await self.coordinator.async_request_refresh()
