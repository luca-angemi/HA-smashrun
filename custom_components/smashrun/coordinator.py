"""Coordinator for Smashrun."""

from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import (
    add_trailings,
    enrich_with_stats,
    enrich_with_vo2,
    fetch_image_data,
    fetch_latest_run,
    prepare_map_data,
)
from .const import DOMAIN, POLL_HOURS

_LOGGER = logging.getLogger(__name__)


class SmashrunCoordinator(DataUpdateCoordinator):
    """Coordinator to manage fetching and updating Smashrun data."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        """Initialize the Smashrun coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=timedelta(hours=6),
            always_update=False,
        )
        self.client = get_async_client(hass)
        self.smashrun_token = config_entry.data.get(CONF_TOKEN)
        self.run_count_offset = 0

    def register_polls(self) -> list[CALLBACK_TYPE]:
        """Register an ``async_track_time_change`` per POLL_HOUR."""

        async def on_scheduled(now: datetime) -> None:
            _LOGGER.debug("Scheduled poll fired at %s", now)
            await self.async_refresh()

        unsubs: list[CALLBACK_TYPE] = [
            async_track_time_change(
                self.hass,
                on_scheduled,
                hour=hour,
                minute=0,
                second=0,
            )
            for hour in POLL_HOURS
        ]

        return unsubs


    async def _async_update_data(self):
        """Fetch and process data from Smashrun API."""
        token = self.smashrun_token
        client = self.client
        run = await fetch_latest_run(client, token)
        await enrich_with_stats(client, token, run)
        await enrich_with_vo2(run)
        await add_trailings(client, token, run)
        await fetch_image_data(run)
        prepare_map_data(run)
        if self.data and run["map_image"] == self.data["map_image"]:
            run["map_image_last_updated"] = self.data["map_image_last_updated"]
        return run
