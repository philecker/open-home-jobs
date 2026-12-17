"""Tests for the Open Home Jobs integration."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from homeassistant.core import HomeAssistant

NABU_CASA = "nabucasa"
OPEN_HOME_FOUNDATION = "openhomefoundation"


class JobBoards:
    """The job boards that the mocked API serves."""

    def __init__(
        self, aioclient_mock: AiohttpClientMocker, jobs: dict[str, list[dict[str, Any]]]
    ) -> None:
        """Serve the given jobs."""
        self._aioclient_mock = aioclient_mock
        self._jobs = jobs
        self._responses: dict[str, dict[str, Any]] = {}
        for board in jobs:
            self._serve_jobs(board)

    def post(self, board: str, title: str, **fields: Any) -> None:
        """Post or change a job that is like the first one on the board."""
        job_id = title.lower().replace(" ", "-")
        url = f"https://jobs.ashbyhq.com/{board}/{job_id}"
        template, *others = self._jobs[board]
        self._jobs[board] = [
            template,
            *(job for job in others if job["id"] != job_id),
            template
            | {
                "id": job_id,
                "title": title,
                "jobUrl": url,
                "applyUrl": f"{url}/application",
                "publishedAt": "2026-12-10T10:00:00.000+00:00",
            }
            | fields,
        ]
        self._serve_jobs(board)

    def respond(self, board: str, **response: Any) -> None:
        """Serve a custom response, such as an error."""
        self._responses[board] = response
        self._aioclient_mock.clear_requests()
        for key, value in self._responses.items():
            self._aioclient_mock.get(
                f"https://api.ashbyhq.com/posting-api/job-board/{key}"
                "?includeCompensation=true",
                **value,
            )

    def recover(self, board: str) -> None:
        """Serve the jobs again after a custom response."""
        self._serve_jobs(board)

    def _serve_jobs(self, board: str) -> None:
        self.respond(board, json={"apiVersion": "1", "jobs": self._jobs[board]})


async def setup_integration(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up the integration."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def check_job_boards(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let time pass until the job boards are checked again."""
    freezer.tick(timedelta(hours=1, minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
