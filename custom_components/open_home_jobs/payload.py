"""The fields of a job posting in triggers and attributes.

Automations and templates of users depend on these names and values.
"""

from typing import Any

from .api import JobPosting
from .const import ORGANIZATIONS

_EMPLOYMENT_TYPES = {
    "FullTime": "Full time",
    "Intern": "Internship",
    "PartTime": "Part time",
}
_WORKPLACE_TYPES = {"OnSite": "On-site"}


def job_as_dict(job: JobPosting) -> dict[str, Any]:
    """Return the fields of a job posting, except its long description."""
    return {
        "id": job.id,
        "title": job.title,
        "organization": ORGANIZATIONS[job.board],
        "url": job.url,
        "apply_url": job.apply_url,
        "department": job.department,
        "team": job.team,
        "location": next(iter(job.locations), None),
        "locations": list(job.locations),
        "employment_type": _readable(job.employment_type, _EMPLOYMENT_TYPES),
        "workplace_type": _readable(job.workplace_type, _WORKPLACE_TYPES),
        "compensation": job.compensation,
        "published_at": job.published_at.isoformat(),
    }


def _readable(value: str | None, names: dict[str, str]) -> str | None:
    """Return the name of an API value, or the value itself if it has no name."""
    return None if value is None else names.get(value, value)
