"""Constants for the Open Home Jobs integration."""

from typing import Final

from homeassistant.util.signal_type import SignalType

from .api import JobPosting

DOMAIN: Final = "open_home_jobs"

CONF_ORGANIZATIONS: Final = "organizations"

# Names by job board, which is the last part of https://jobs.ashbyhq.com/<board>.
ORGANIZATIONS: Final = {
    "nabucasa": "Nabu Casa",
    "openhomefoundation": "Open Home Foundation",
}

SIGNAL_NEW_JOB: Final[SignalType[JobPosting]] = SignalType(f"{DOMAIN}_new_job")
