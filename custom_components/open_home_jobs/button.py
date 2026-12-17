"""Button platform for the Open Home Jobs integration."""

from typing import override

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import JobBoardCoordinator, OpenHomeJobsConfigEntry
from .entity import JobBoardEntity

# Pressing a button doesn't send a request.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenHomeJobsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons."""
    async_add_entities(
        AnnounceLatestButton(coordinator)
        for coordinator in entry.runtime_data.coordinators
    )


class AnnounceLatestButton(JobBoardEntity, ButtonEntity):
    """Button that announces the latest job again, to test automations."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: JobBoardCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator, "announce_latest")

    @override
    async def async_press(self) -> None:
        """Announce the latest job as if it was new."""
        jobs = self.coordinator.data.values()
        if not jobs:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="no_open_positions",
                translation_placeholders={
                    "organization": self.coordinator.organization
                },
            )
        self.coordinator.async_announce(max(jobs, key=lambda job: job.published_at))
