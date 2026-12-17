"""Test the job board API client."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import Mock

from aiohttp import ClientConnectionError, ContentTypeError, RequestInfo
import pytest
from pytest_homeassistant.common import load_json_object_fixture

from custom_components.open_home_jobs.api import (
    JobBoardConnectionError,
    JobBoardError,
    JobBoardResponseError,
    JobPosting,
    async_get_jobs,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import NABU_CASA, JobBoards


def _posting(**fields: Any) -> JobPosting:
    """Return the recorded job, with changed fields."""
    data = load_json_object_fixture("nabucasa.json")["jobs"][0]
    return JobPosting.from_api(NABU_CASA, data | fields)


async def test_get_jobs(hass: HomeAssistant, job_boards: JobBoards) -> None:
    """Test that unlisted jobs are left out."""
    job_boards.post(NABU_CASA, "Public")
    job_boards.post(NABU_CASA, "Secret", isListed=False)

    jobs = await async_get_jobs(async_get_clientsession(hass), NABU_CASA)

    assert list(jobs) == ["c738f254-7bbf-47ac-9d2e-7423e3506888", "public"]


@pytest.mark.parametrize(
    ("response", "error"),
    [
        pytest.param(
            {"exc": ClientConnectionError()}, JobBoardConnectionError, id="offline"
        ),
        pytest.param({"exc": TimeoutError()}, JobBoardConnectionError, id="timeout"),
        pytest.param({"status": 404}, JobBoardResponseError, id="http-status"),
        pytest.param(
            {"exc": ContentTypeError(Mock(spec=RequestInfo), (), status=200)},
            JobBoardResponseError,
            id="html",
        ),
        pytest.param({"text": "{"}, JobBoardResponseError, id="broken-json"),
        pytest.param({"json": []}, JobBoardResponseError, id="no-object"),
        pytest.param({"json": {}}, JobBoardResponseError, id="no-jobs"),
        pytest.param(
            {"json": {"jobs": [{"title": "No URL"}]}},
            JobBoardResponseError,
            id="incomplete-job",
        ),
    ],
)
async def test_get_jobs_errors(
    hass: HomeAssistant,
    job_boards: JobBoards,
    response: dict[str, Any],
    error: type[JobBoardError],
) -> None:
    """Test that connection problems are told apart from unusable responses."""
    job_boards.respond(NABU_CASA, **response)

    with pytest.raises(error):
        await async_get_jobs(async_get_clientsession(hass), NABU_CASA)


def test_optional_fields() -> None:
    """Test that a job only needs a title, URL, and publication date."""
    job = JobPosting.from_api(
        NABU_CASA,
        {
            "title": " Minimal ",
            "jobUrl": "https://jobs.ashbyhq.com/nabucasa/minimal/",
            "publishedAt": "2026-12-01T10:00:00Z",
        },
    )

    assert job.id == "minimal"
    assert job.title == "Minimal"
    assert job.apply_url == job.url
    assert job.locations == ()
    assert job.description == ""


def test_locations_have_no_duplicates() -> None:
    """Test that the main location comes first and is not repeated."""
    job = _posting(
        location="Spain",
        secondaryLocations=[{"location": "Italy"}, {"location": "Spain"}],
    )

    assert job.locations == ("Spain", "Italy")


def test_publication_date_without_time_zone() -> None:
    """Test that such a date can still be compared with other dates."""
    job = _posting(publishedAt="2026-12-01T10:00:00")

    assert job.published_at == datetime(2026, 12, 1, 10, tzinfo=UTC)
