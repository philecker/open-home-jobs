"""The Open Home Jobs integration."""

import asyncio

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr

from .const import CONF_ORGANIZATIONS, DOMAIN
from .coordinator import JobBoardCoordinator, OpenHomeJobsConfigEntry, OpenHomeJobsData
from .history import JobHistory

_PLATFORMS = [Platform.BUTTON, Platform.EVENT, Platform.SENSOR]


async def async_setup_entry(
    hass: HomeAssistant, entry: OpenHomeJobsConfigEntry
) -> None:
    """Set up Open Home Jobs from a config entry."""
    boards: list[str] = entry.data[CONF_ORGANIZATIONS]
    history = JobHistory(hass, entry.entry_id)
    await history.async_load(boards)

    coordinators = [
        JobBoardCoordinator(hass, entry, history, board) for board in boards
    ]
    await asyncio.gather(*(item.async_refresh() for item in coordinators))
    # A job board that fails must not stop the other one from working.
    if not any(item.last_update_success for item in coordinators):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="no_job_board_available"
        )

    entry.runtime_data = OpenHomeJobsData(coordinators=coordinators, history=history)
    _async_remove_stale_devices(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)

    for coordinator in coordinators:
        coordinator.async_start_announcing()


async def async_unload_entry(
    hass: HomeAssistant, entry: OpenHomeJobsConfigEntry
) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, _PLATFORMS)
    # A reload reads the history again, which can be before the delayed save.
    await entry.runtime_data.history.async_save()


async def async_remove_entry(
    hass: HomeAssistant, entry: OpenHomeJobsConfigEntry
) -> None:
    """Remove the stored data of a config entry."""
    await JobHistory(hass, entry.entry_id).async_remove()


@callback
def _async_remove_stale_devices(
    hass: HomeAssistant, entry: OpenHomeJobsConfigEntry
) -> None:
    """Remove the devices of organizations that were deselected."""
    device_registry = dr.async_get(hass)
    identifiers = {(DOMAIN, board) for board in entry.data[CONF_ORGANIZATIONS]}
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if device.identifiers.isdisjoint(identifiers):
            device_registry.async_remove_device(device.id)
