"""Test setting up and removing the integration."""

from typing import Any

from aiohttp import ClientConnectionError
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

from . import (
    NABU_CASA,
    OPEN_HOME_FOUNDATION,
    JobBoards,
    check_job_boards,
    setup_integration,
)

NABU_CASA_SENSOR = "sensor.nabu_casa_jobs_open_positions"
OPEN_HOME_FOUNDATION_SENSOR = "sensor.open_home_foundation_jobs_open_positions"

ERRORS = [
    pytest.param({"exc": ClientConnectionError()}, id="offline"),
    pytest.param({"status": 500}, id="http-status"),
]


@pytest.mark.usefixtures("job_boards")
async def test_unload_and_remove(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test that the history is kept on unload, but not on removal."""
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    storage_key = f"open_home_jobs.{mock_config_entry.entry_id}"
    assert storage_key in hass_storage

    await hass.config_entries.async_remove(mock_config_entry.entry_id)
    assert storage_key not in hass_storage


@pytest.mark.parametrize("response", ERRORS)
async def test_all_job_boards_fail(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    response: dict[str, Any],
) -> None:
    """Test that the setup is tried again if there is nothing to show."""
    job_boards.respond(NABU_CASA, **response)
    job_boards.respond(OPEN_HOME_FOUNDATION, **response)

    await setup_integration(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize("response", ERRORS)
async def test_one_job_board_fails(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    response: dict[str, Any],
) -> None:
    """Test that the other job board works, and the failing one recovers."""
    job_boards.respond(NABU_CASA, **response)
    await setup_integration(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(NABU_CASA_SENSOR).state == STATE_UNAVAILABLE
    assert hass.states.get(OPEN_HOME_FOUNDATION_SENSOR).state == "1"

    job_boards.recover(NABU_CASA)
    await check_job_boards(hass, freezer)

    assert hass.states.get(NABU_CASA_SENSOR).state == "1"
