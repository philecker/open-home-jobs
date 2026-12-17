"""Test the event platform."""

from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.const import STATE_UNKNOWN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import NABU_CASA, JobBoards, check_job_boards, setup_integration


@pytest.mark.usefixtures("job_boards")
async def test_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the registration and state of the event entities."""
    with patch("custom_components.open_home_jobs._PLATFORMS", [Platform.EVENT]):
        await setup_integration(hass, mock_config_entry)

    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


async def test_new_job(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that only the organization that posted the job gets an event."""
    await setup_integration(hass, mock_config_entry)

    job_boards.post(NABU_CASA, "Developer")
    await check_job_boards(hass, freezer)

    state = hass.states.get("event.nabu_casa_jobs_new_job")
    assert state.attributes["event_type"] == "posted"
    assert state.attributes["title"] == "Developer"
    state = hass.states.get("event.open_home_foundation_jobs_new_job")
    assert state.state == STATE_UNKNOWN
