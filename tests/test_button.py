"""Test the button platform."""

from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import NABU_CASA, JobBoards, check_job_boards, setup_integration

BUTTON = "button.nabu_casa_jobs_test_with_latest_job"
EVENT = "event.nabu_casa_jobs_new_job"


async def _press(hass: HomeAssistant) -> None:
    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: BUTTON}, blocking=True
    )


@pytest.mark.usefixtures("job_boards")
async def test_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the registration and state of the buttons."""
    with patch("custom_components.open_home_jobs._PLATFORMS", [Platform.BUTTON]):
        await setup_integration(hass, mock_config_entry)

    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


async def test_press(
    hass: HomeAssistant, job_boards: JobBoards, mock_config_entry: MockConfigEntry
) -> None:
    """Test that the job with the latest publication date is announced."""
    job_boards.post(NABU_CASA, "Latest", publishedAt="2026-12-12T10:00:00+00:00")
    job_boards.post(NABU_CASA, "Older", publishedAt="2026-12-11T10:00:00+00:00")
    await setup_integration(hass, mock_config_entry)

    await _press(hass)

    assert hass.states.get(EVENT).attributes["title"] == "Latest"


async def test_press_without_open_positions(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that the user learns why nothing happens."""
    await setup_integration(hass, mock_config_entry)
    job_boards.respond(NABU_CASA, json={"jobs": []})
    await check_job_boards(hass, freezer)

    with pytest.raises(HomeAssistantError) as exc_info:
        await _press(hass)

    assert exc_info.value.translation_key == "no_open_positions"
