"""Client for the public job posting API of Ashby.

This module doesn't depend on Home Assistant.
API documentation: https://developers.ashbyhq.com/docs/public-job-posting-api
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Self

from aiohttp import ClientError, ClientResponseError, ClientSession, ClientTimeout

_API_URL = "https://api.ashbyhq.com/posting-api/job-board"
_REQUEST_TIMEOUT = ClientTimeout(total=30)


class JobBoardError(Exception):
    """Base class for errors while reading a job board."""


class JobBoardConnectionError(JobBoardError):
    """The job board could not be reached."""


class JobBoardResponseError(JobBoardError):
    """The job board sent a response that can't be used."""


@dataclass(frozen=True, kw_only=True, slots=True)
class JobPosting:
    """A job that is open for applications."""

    id: str
    board: str
    title: str
    url: str
    apply_url: str
    department: str | None
    team: str | None
    locations: tuple[str, ...]
    employment_type: str | None
    workplace_type: str | None
    compensation: str | None
    published_at: datetime
    description: str

    @classmethod
    def from_api(cls, board: str, data: dict[str, Any]) -> Self:
        """Create a job posting from an item in the API response."""
        url = data["jobUrl"]
        published_at = datetime.fromisoformat(data["publishedAt"])
        locations = [
            data.get("location"),
            *(item.get("location") for item in data.get("secondaryLocations") or ()),
        ]
        return cls(
            # The "id" field is not documented, but the documented URL ends with it.
            id=url.rstrip("/").rpartition("/")[2],
            board=board,
            title=data["title"].strip(),
            url=url,
            apply_url=data.get("applyUrl") or url,
            department=data.get("department"),
            team=data.get("team"),
            locations=tuple(dict.fromkeys(filter(None, locations))),
            employment_type=data.get("employmentType"),
            workplace_type=data.get("workplaceType"),
            compensation=(data.get("compensation") or {}).get(
                "compensationTierSummary"
            ),
            published_at=(
                published_at
                if published_at.tzinfo
                else published_at.replace(tzinfo=UTC)
            ),
            description=data.get("descriptionPlain") or "",
        )


async def async_get_jobs(session: ClientSession, board: str) -> dict[str, JobPosting]:
    """Return the open jobs on a job board by ID.

    Raises:
        JobBoardConnectionError: The job board could not be reached.
        JobBoardResponseError: The response can't be used.
    """
    try:
        async with session.get(
            f"{_API_URL}/{board}",
            params={"includeCompensation": "true"},
            raise_for_status=True,
            timeout=_REQUEST_TIMEOUT,
        ) as response:
            payload = await response.json()
    except (ClientResponseError, ValueError) as err:
        raise JobBoardResponseError(str(err)) from err
    except (ClientError, TimeoutError) as err:
        raise JobBoardConnectionError(str(err)) from err

    try:
        jobs = [
            JobPosting.from_api(board, item)
            for item in payload["jobs"]
            # Unlisted jobs are only meant for people who were sent the link.
            if item.get("isListed", True)
        ]
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise JobBoardResponseError(f"Unexpected format: {err!r}") from err

    return {job.id: job for job in jobs}
