"""Diagnostics support for the Open Home Jobs integration."""

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import OpenHomeJobsConfigEntry
from .payload import job_as_dict


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: OpenHomeJobsConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry. All of the data is public."""
    return {
        coordinator.board: {
            "last_update_success": coordinator.last_update_success,
            # The cause has the details that are not in the translated message.
            "last_error": (
                repr(error.__cause__) if (error := coordinator.last_exception) else None
            ),
            "jobs": [
                job_as_dict(job) for job in (coordinator.data_or_none or {}).values()
            ],
        }
        for coordinator in entry.runtime_data.coordinators
    }
