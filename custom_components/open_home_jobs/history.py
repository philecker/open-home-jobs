"""Memory of job postings, to tell which ones are new."""

from collections.abc import Collection, Mapping
from datetime import datetime
from typing import TypedDict

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .api import JobPosting
from .const import DOMAIN

_SAVE_DELAY = 1
_STORAGE_VERSION = 1


class _BoardHistory(TypedDict):
    """What is remembered about a job board."""

    # Publication date of every job that was ever seen, by job ID.
    known: dict[str, str]
    # IDs of the jobs that were open at the last check.
    open: list[str]


class JobHistory:
    """Remembers job postings across restarts.

    Jobs are saved shortly after they are reported as new. If Home Assistant
    crashes in between, a job is reported twice instead of never.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the history."""
        self._boards: dict[str, _BoardHistory] = {}
        self._store: Store[dict[str, _BoardHistory]] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}.{entry_id}"
        )

    def __contains__(self, board: str) -> bool:
        """Return if a job board was checked before."""
        return board in self._boards

    async def async_load(self, boards: Collection[str]) -> None:
        """Load the history of the given job boards and forget all others.

        If a forgotten board is added again, its open jobs are not new.
        """
        stored = await self._store.async_load() or {}
        self._boards = {key: value for key, value in stored.items() if key in boards}

    async def async_save(self) -> None:
        """Save the history without delay."""
        await self._store.async_save(self._boards)

    async def async_remove(self) -> None:
        """Remove the history from storage."""
        await self._store.async_remove()

    @callback
    def async_record(
        self, board: str, jobs: Mapping[str, JobPosting]
    ) -> list[JobPosting]:
        """Remember the open jobs and return the new ones, oldest first.

        The first time that a board is recorded, none of its jobs are new.
        """
        previous = self._boards.get(board)
        current: _BoardHistory = {
            "known": (previous["known"] if previous else {})
            | {job.id: job.published_at.isoformat() for job in jobs.values()},
            "open": sorted(jobs),
        }
        if current == previous:
            return []

        self._boards[board] = current
        self._store.async_delay_save(lambda: self._boards, _SAVE_DELAY)
        if previous is None:
            return []
        return sorted(
            (job for job in jobs.values() if _is_new(job, previous)),
            key=lambda job: job.published_at,
        )


def _is_new(job: JobPosting, history: _BoardHistory) -> bool:
    """Return if a job was never seen before, or was closed and published again."""
    if (published_before := history["known"].get(job.id)) is None:
        return True
    if job.id in history["open"]:
        return False
    # With an unchanged date, the job was only missing from a faulty response.
    return job.published_at > datetime.fromisoformat(published_before)
