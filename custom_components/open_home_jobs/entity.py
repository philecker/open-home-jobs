"""Base entity for the Open Home Jobs integration."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import JobBoardCoordinator


class JobBoardEntity(CoordinatorEntity[JobBoardCoordinator]):
    """Base class for the entities of a job board."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: JobBoardCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.board}_{key}"
        self._attr_device_info = DeviceInfo(
            configuration_url=f"https://jobs.ashbyhq.com/{coordinator.board}",
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, coordinator.board)},
            manufacturer=coordinator.organization,
            name=f"{coordinator.organization} jobs",
        )
