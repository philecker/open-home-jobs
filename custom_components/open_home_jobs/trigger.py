"""Trigger platform for the Open Home Jobs integration."""

from collections.abc import Iterable
import re
from typing import TYPE_CHECKING, cast, override

import probatio

from homeassistant.const import CONF_OPTIONS
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.trigger import (
    NotTriggeredInfo,
    Trigger,
    TriggerActionRunner,
    TriggerConfig,
    TriggerNotTriggeredReporter,
)
from homeassistant.helpers.typing import ConfigType

from .api import JobPosting
from .const import CONF_ORGANIZATIONS, ORGANIZATIONS, SIGNAL_NEW_JOB
from .payload import job_as_dict

_CONF_KEYWORDS = "keywords"
_CONF_LOCATIONS = "locations"

_STRING_LIST = probatio.All(probatio.EnsureList(), [cv.string])

_NEW_JOB_POSTED_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_OPTIONS, default=dict): {
            probatio.Optional(_CONF_KEYWORDS, default=list): _STRING_LIST,
            probatio.Optional(_CONF_LOCATIONS, default=list): _STRING_LIST,
            probatio.Optional(CONF_ORGANIZATIONS, default=list): probatio.All(
                probatio.EnsureList(), [probatio.In(list(ORGANIZATIONS))]
            ),
        }
    }
)


class _TermFilter:
    """Finds words that start with one of the given terms, ignoring case.

    "develop" finds "Developer", but "UX" doesn't find "Linux".
    Without terms, everything matches.
    """

    def __init__(self, terms: Iterable[str]) -> None:
        """Initialize the filter."""
        escaped = [re.escape(term) for item in terms if (term := item.strip())]
        self._pattern = (
            re.compile(rf"(?<!\w)(?:{'|'.join(escaped)})", re.IGNORECASE)
            if escaped
            else None
        )

    def matches(self, values: Iterable[str | None]) -> bool:
        """Return if one of the values matches."""
        if (pattern := self._pattern) is None:
            return True
        return any(pattern.search(value) for value in values if value)


class NewJobPostedTrigger(Trigger):
    """Trigger for new jobs."""

    @override
    @classmethod
    async def async_validate_config(
        cls, hass: HomeAssistant, config: ConfigType
    ) -> ConfigType:
        """Validate the config."""
        return cast(ConfigType, _NEW_JOB_POSTED_SCHEMA(config))

    def __init__(self, hass: HomeAssistant, config: TriggerConfig) -> None:
        """Initialize the trigger."""
        super().__init__(hass, config)
        if TYPE_CHECKING:
            assert config.options is not None
        self._boards: list[str] = config.options[CONF_ORGANIZATIONS]
        self._keywords = _TermFilter(config.options[_CONF_KEYWORDS])
        self._locations = _TermFilter(config.options[_CONF_LOCATIONS])

    @override
    async def async_attach_runner(
        self,
        run_action: TriggerActionRunner,
        did_not_trigger: TriggerNotTriggeredReporter | None = None,
    ) -> CALLBACK_TYPE:
        """Attach the trigger to an action runner."""

        @callback
        def async_handle_new_job(job: JobPosting) -> None:
            """Run the action, or report the option that excludes the job."""
            if (option := self._excluded_by(job)) is None:
                run_action(
                    {"job": job_as_dict(job) | {"description": job.description}},
                    f"new job posted: {job.title}",
                )
            elif did_not_trigger:
                did_not_trigger(
                    NotTriggeredInfo(
                        reason=f"{option}_mismatch", data={"job": job_as_dict(job)}
                    )
                )

        return async_dispatcher_connect(
            self._hass, SIGNAL_NEW_JOB, async_handle_new_job
        )

    def _excluded_by(self, job: JobPosting) -> str | None:
        """Return the first option that the job doesn't match."""
        if self._boards and job.board not in self._boards:
            return CONF_ORGANIZATIONS
        if not self._keywords.matches((job.title, job.department, job.team)):
            return _CONF_KEYWORDS
        if not self._locations.matches(job.locations):
            return _CONF_LOCATIONS
        return None


_TRIGGERS: dict[str, type[Trigger]] = {"new_job_posted": NewJobPostedTrigger}


async def async_get_triggers(hass: HomeAssistant) -> dict[str, type[Trigger]]:
    """Return the triggers of the integration."""
    return _TRIGGERS
