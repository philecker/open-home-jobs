"""Data update coordinator for the Open Home Jobs integration."""

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)

from .api import (
    JobBoardConnectionError,
    JobBoardResponseError,
    JobPosting,
    async_get_jobs,
)
from .const import DOMAIN, ORGANIZATIONS, SIGNAL_NEW_JOB
from .history import JobHistory

_LOGGER = logging.getLogger(__name__)

_SCAN_INTERVAL = timedelta(hours=1)

type OpenHomeJobsConfigEntry = ConfigEntry[OpenHomeJobsData]


@dataclass(frozen=True, kw_only=True, slots=True)
class OpenHomeJobsData:
    """Runtime data of the config entry."""

    coordinators: list[JobBoardCoordinator]
    history: JobHistory


class JobBoardCoordinator(DataUpdateCoordinator[dict[str, JobPosting]]):
    """Reads a job board and announces its new jobs."""

    config_entry: OpenHomeJobsConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: OpenHomeJobsConfigEntry,
        history: JobHistory,
        board: str,
    ) -> None:
        """Initialize the coordinator."""
        self.board = board
        self.organization = ORGANIZATIONS[board]
        self._history = history
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{self.organization} job board",
            update_interval=_SCAN_INTERVAL,
        )

    @override
    async def _async_update_data(self) -> dict[str, JobPosting]:
        """Read the open jobs."""
        try:
            return await async_get_jobs(async_get_clientsession(self.hass), self.board)
        except JobBoardConnectionError as err:
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="job_board_unreachable",
                translation_placeholders={"organization": self.organization},
            ) from err
        except JobBoardResponseError as err:
            _LOGGER.debug("Unusable response from %s: %s", self.name, err)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="job_board_invalid_response",
                translation_placeholders={"organization": self.organization},
            ) from err

    @callback
    def async_start_announcing(self) -> None:
        """Announce new jobs as soon as automations can react to them.

        Automations don't listen until Home Assistant has started. A board that was
        never checked is recorded right away, so that jobs posted during the start
        count as new.
        """
        if self.last_update_success and self.board not in self._history:
            self._history.async_record(self.board, self.data)
        self.config_entry.async_on_unload(
            async_at_started(self.hass, self._async_handle_started)
        )

    @callback
    def _async_handle_started(self, hass: HomeAssistant) -> None:
        """Announce jobs that are new since the last run, and all later ones."""
        self._async_announce_new_jobs()
        self.config_entry.async_on_unload(
            self.async_add_listener(self._async_announce_new_jobs)
        )

    @callback
    def _async_announce_new_jobs(self) -> None:
        """Announce the jobs that were not open at the previous check."""
        if not self.last_update_success:
            return
        for job in self._history.async_record(self.board, self.data):
            self.async_announce(job)

    @callback
    def async_announce(self, job: JobPosting) -> None:
        """Send a job to the triggers and event entities."""
        async_dispatcher_send(self.hass, SIGNAL_NEW_JOB, job)
