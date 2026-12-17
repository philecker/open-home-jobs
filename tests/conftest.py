"""Fixtures for the Open Home Jobs tests."""

import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_mock_service,
    load_json_object_fixture,
)
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.open_home_jobs.const import CONF_ORGANIZATIONS, DOMAIN
from homeassistant.core import HomeAssistant, ServiceCall

from . import NABU_CASA, OPEN_HOME_FOUNDATION, JobBoards


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Use a temporary configuration folder."""
    return hass_tmp_config_dir


@pytest.fixture
def job_boards(aioclient_mock: AiohttpClientMocker) -> JobBoards:
    """Mock the API with a shortened copy of its real responses."""
    return JobBoards(
        aioclient_mock,
        {
            board: load_json_object_fixture(f"{board}.json")["jobs"]
            for board in (NABU_CASA, OPEN_HOME_FOUNDATION)
        },
    )


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a config entry that follows both organizations."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Open Home Jobs",
        data={CONF_ORGANIZATIONS: [NABU_CASA, OPEN_HOME_FOUNDATION]},
        entry_id="01JOBS",
    )


@pytest.fixture
def notifications(hass: HomeAssistant) -> list[ServiceCall]:
    """Return the calls of the action that the test automations use."""
    return async_mock_service(hass, "test", "notify")
