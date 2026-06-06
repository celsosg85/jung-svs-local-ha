"""Coordinator for JUNG SV Server Local."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import JungSvsClient
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .exceptions import JungSvsError
from .models import SvsFunction

_LOGGER = logging.getLogger(__name__)


class JungSvsCoordinator(DataUpdateCoordinator[dict[str, SvsFunction]]):
    """Coordinate SV Server function updates."""

    def __init__(self, hass: HomeAssistant, client: JungSvsClient) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client
        self._event_task: asyncio.Task | None = None
        self._delayed_refresh_task: asyncio.Task | None = None

    async def _async_update_data(self) -> dict[str, SvsFunction]:
        """Fetch current data from the SV Server."""
        try:
            functions = await self.client.async_get_functions()
            try:
                functions = await self.client.async_get_history()
            except JungSvsError as err:
                _LOGGER.debug("SV Server history endpoint unavailable: %s", err)
            return functions
        except JungSvsError as err:
            raise UpdateFailed(str(err)) from err

    async def async_start_events(self) -> None:
        """Start listening for SV Server events."""
        if self._event_task is not None:
            return
        self._event_task = self.hass.loop.create_task(self._event_loop())

    async def async_stop_events(self) -> None:
        """Stop listening for SV Server events."""
        if self._delayed_refresh_task is not None:
            self._delayed_refresh_task.cancel()
            try:
                await self._delayed_refresh_task
            except asyncio.CancelledError:
                pass
            self._delayed_refresh_task = None
        if self._event_task is None:
            return
        self._event_task.cancel()
        try:
            await self._event_task
        except asyncio.CancelledError:
            pass
        self._event_task = None

    async def _event_loop(self) -> None:
        """Keep an SSE connection alive."""
        while True:
            try:
                async for _ in self.client.listen_events(self._handle_event_data):
                    pass
            except asyncio.CancelledError:
                raise
            except JungSvsError as err:
                _LOGGER.debug("SV Server event stream unavailable: %s", err)
            await asyncio.sleep(10)

    def _handle_event_data(self, data: dict[str, SvsFunction]) -> None:
        self.async_set_updated_data(data)

    def async_schedule_delayed_refresh(self, delay: float = 1.5) -> None:
        """Schedule one delayed refresh, coalescing repeated device actions."""
        if (
            self._delayed_refresh_task is not None
            and not self._delayed_refresh_task.done()
        ):
            return
        self._delayed_refresh_task = self.hass.loop.create_task(
            self._async_delayed_refresh(delay)
        )

    async def _async_delayed_refresh(self, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
            await self.async_request_refresh()
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Delayed SV Server refresh failed: %s", err)
        finally:
            self._delayed_refresh_task = None
