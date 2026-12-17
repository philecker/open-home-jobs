"""Test the config flow."""

from typing import Any

from aiohttp import ClientConnectionError
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.open_home_jobs.const import CONF_ORGANIZATIONS, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr

from . import NABU_CASA, OPEN_HOME_FOUNDATION, JobBoards, setup_integration

USER_INPUT = {CONF_ORGANIZATIONS: [NABU_CASA, OPEN_HOME_FOUNDATION]}

CONNECTION_ERRORS = [
    pytest.param({"exc": ClientConnectionError()}, id="offline"),
    pytest.param({"status": 500}, id="http-status"),
]


@pytest.mark.usefixtures("job_boards")
async def test_user(hass: HomeAssistant) -> None:
    """Test the setup by a user."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Open Home Jobs"
    assert result["data"] == USER_INPUT


async def test_user_without_organization(
    hass: HomeAssistant, job_boards: JobBoards
) -> None:
    """Test that at least one organization is needed."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data={CONF_ORGANIZATIONS: []}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_ORGANIZATIONS: "no_organization"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("response", CONNECTION_ERRORS)
async def test_user_cannot_connect(
    hass: HomeAssistant, job_boards: JobBoards, response: dict[str, Any]
) -> None:
    """Test recovering from a job board that can't be read."""
    job_boards.respond(OPEN_HOME_FOUNDATION, **response)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    job_boards.recover(OPEN_HOME_FOUNDATION)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.usefixtures("job_boards")
async def test_single_instance(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that the integration can only be set up once."""
    await setup_integration(hass, mock_config_entry)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


@pytest.mark.parametrize("response", CONNECTION_ERRORS)
async def test_reconfigure(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
    response: dict[str, Any],
) -> None:
    """Test deselecting an organization, which also removes its device."""
    await setup_integration(hass, mock_config_entry)
    user_input = {CONF_ORGANIZATIONS: [OPEN_HOME_FOUNDATION]}

    job_boards.respond(OPEN_HOME_FOUNDATION, **response)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    job_boards.recover(OPEN_HOME_FOUNDATION)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == user_input
    assert [
        device.name
        for device in dr.async_entries_for_config_entry(
            device_registry, mock_config_entry.entry_id
        )
    ] == ["Open Home Foundation jobs"]
