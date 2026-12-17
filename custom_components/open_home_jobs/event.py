"""Event platform for the Open Home Jobs integration."""

from typing import override

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import JobPosting
from .const import SIGNAL_NEW_JOB
from .coordinator import JobBoardCoordinator, OpenHomeJobsConfigEntry
from .entity import JobBoardEntity
from .payload import job_as_dict

# The coordinator centralizes the updates.
PARALLEL_UPDATES = 0

_EVENT_POSTED = "posted"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenHomeJobsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entities."""
    async_add_entities(
        NewJobEvent(coordinator) for coordinator in entry.runtime_data.coordinators
    )


class NewJobEvent(JobBoardEntity, EventEntity):
    """Event that fires for every new job of an organization."""

    _attr_event_types = [_EVENT_POSTED]

    def __init__(self, coordinator: JobBoardCoordinator) -> None:
        """Initialize the event entity."""
        super().__init__(coordinator, "new_job")

    @override
    async def async_added_to_hass(self) -> None:
        """Subscribe to new jobs."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_NEW_JOB, self._async_handle_new_job
            )
        )

    @callback
    def _async_handle_new_job(self, job: JobPosting) -> None:
        """Fire the event if the job is from this organization."""
        if job.board == self.coordinator.board:
            self._trigger_event(_EVENT_POSTED, job_as_dict(job))
            self.async_write_ha_state()
