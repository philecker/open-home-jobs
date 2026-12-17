"""Sensor platform for the Open Home Jobs integration."""

from typing import Any, override

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import JobBoardCoordinator, OpenHomeJobsConfigEntry
from .entity import JobBoardEntity
from .payload import job_as_dict

# The coordinator centralizes the updates.
PARALLEL_UPDATES = 0

_ATTR_JOBS = "jobs"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenHomeJobsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(
        OpenPositionsSensor(coordinator)
        for coordinator in entry.runtime_data.coordinators
    )


class OpenPositionsSensor(JobBoardEntity, SensorEntity):
    """Number of open positions, which are listed in an attribute."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({_ATTR_JOBS})

    def __init__(self, coordinator: JobBoardCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "open_positions")

    @property
    @override
    def native_value(self) -> int:
        """Return the number of open positions."""
        return len(self.coordinator.data)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the open positions."""
        return {
            _ATTR_JOBS: [job_as_dict(job) for job in self.coordinator.data.values()]
        }
