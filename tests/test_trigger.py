"""Test the new job trigger, and which jobs count as new."""

from typing import Any
from unittest.mock import Mock

from aiohttp import ClientConnectionError
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator
from syrupy.assertion import SnapshotAssertion

from custom_components.open_home_jobs.const import CONF_ORGANIZATIONS
from homeassistant.components.automation import DOMAIN as AUTOMATION_DOMAIN
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.trigger import (
    async_initialize_triggers,
    async_validate_trigger_config,
)
from homeassistant.setup import async_setup_component

from . import (
    NABU_CASA,
    OPEN_HOME_FOUNDATION,
    JobBoards,
    check_job_boards,
    setup_integration,
)


async def _setup_automation(hass: HomeAssistant, **options: Any) -> None:
    """Set up an automation that passes on the job."""
    assert await async_setup_component(
        hass,
        AUTOMATION_DOMAIN,
        {
            AUTOMATION_DOMAIN: {
                "alias": "New job",
                "id": "new_job",
                "mode": "queued",
                "triggers": {
                    "trigger": "open_home_jobs.new_job_posted",
                    "options": options,
                },
                "actions": {
                    "action": "test.notify",
                    "data": {"job": "{{ trigger.job }}"},
                },
            }
        },
    )
    await hass.async_block_till_done()


def _titles(notifications: list[ServiceCall]) -> list[str]:
    return [call.data["job"]["title"] for call in notifications]


async def test_new_jobs(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
    snapshot: SnapshotAssertion,
) -> None:
    """Test that the trigger fires once for every new job, oldest first."""
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)
    await check_job_boards(hass, freezer)
    assert notifications == []

    job_boards.post(NABU_CASA, "Second", publishedAt="2026-12-12T10:00:00+00:00")
    job_boards.post(NABU_CASA, "First", publishedAt="2026-12-11T10:00:00+00:00")
    await check_job_boards(hass, freezer)
    assert _titles(notifications) == ["First", "Second"]
    assert notifications[0].data["job"] == snapshot

    await check_job_boards(hass, freezer)
    assert len(notifications) == 2


async def test_posted_while_not_running(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
) -> None:
    """Test that a job reaches the automations after the next start."""
    await setup_integration(hass, mock_config_entry)
    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    job_boards.post(NABU_CASA, "Developer")

    hass.set_state(CoreState.not_running)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await _setup_automation(hass)
    assert notifications == []

    await hass.async_start()
    await hass.async_block_till_done()
    assert _titles(notifications) == ["Developer"]


async def test_posted_during_first_start(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a job is new if it was posted after the integration was added."""
    hass.set_state(CoreState.not_running)
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)
    job_boards.post(NABU_CASA, "Developer")
    await check_job_boards(hass, freezer)
    assert notifications == []

    await hass.async_start()
    await hass.async_block_till_done()
    assert _titles(notifications) == ["Developer"]


async def test_reload_after_new_job(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a reload doesn't announce a job again."""
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)
    job_boards.post(NABU_CASA, "Developer")
    await check_job_boards(hass, freezer)

    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert _titles(notifications) == ["Developer"]


@pytest.mark.parametrize(
    "response",
    [
        pytest.param({"exc": ClientConnectionError()}, id="offline"),
        pytest.param({"json": {"jobs": []}}, id="empty-response"),
    ],
)
async def test_posted_during_outage(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
    response: dict[str, Any],
) -> None:
    """Test that only the new job is announced after a job board recovers."""
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)
    job_boards.respond(NABU_CASA, **response)
    await check_job_boards(hass, freezer)
    assert notifications == []

    job_boards.post(NABU_CASA, "Developer")
    await check_job_boards(hass, freezer)

    assert _titles(notifications) == ["Developer"]


async def test_published_again(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a closed job is new when it is published again."""
    job_boards.post(NABU_CASA, "Developer", publishedAt="2026-12-01T10:00:00+00:00")
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)
    job_boards.respond(NABU_CASA, json={"jobs": []})
    await check_job_boards(hass, freezer)

    job_boards.post(NABU_CASA, "Developer", publishedAt="2027-02-01T10:00:00+00:00")
    await check_job_boards(hass, freezer)

    assert _titles(notifications) == ["Developer"]


async def test_date_of_open_job_changes(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a job is not new if it was open all the time."""
    job_boards.post(NABU_CASA, "Developer", publishedAt="2026-12-01T10:00:00+00:00")
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)

    job_boards.post(NABU_CASA, "Developer", publishedAt="2026-12-12T10:00:00+00:00")
    await check_job_boards(hass, freezer)

    assert notifications == []


async def test_first_check_fails(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that the jobs of the first successful check are not new."""
    job_boards.respond(NABU_CASA, status=500)
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)

    job_boards.recover(NABU_CASA)
    await check_job_boards(hass, freezer)
    assert notifications == []

    job_boards.post(NABU_CASA, "Developer")
    await check_job_boards(hass, freezer)
    assert _titles(notifications) == ["Developer"]


async def test_organization_selected_again(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
) -> None:
    """Test that jobs are not new if they were posted while not following."""
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass)

    for organizations in ([OPEN_HOME_FOUNDATION], [NABU_CASA, OPEN_HOME_FOUNDATION]):
        job_boards.post(NABU_CASA, f"Developer {len(organizations)}")
        flow = await mock_config_entry.start_reconfigure_flow(hass)
        await hass.config_entries.flow.async_configure(
            flow["flow_id"], {CONF_ORGANIZATIONS: organizations}
        )
        await hass.async_block_till_done()

    assert notifications == []


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({}, id="no-options"),
        pytest.param({"organizations": ["nabucasa"]}, id="organization"),
        pytest.param({"keywords": ["designer", "develop"]}, id="any-keyword"),
        pytest.param({"keywords": "linux"}, id="single-keyword"),
        pytest.param({"keywords": ["support"]}, id="team"),
        pytest.param({"keywords": ["c++"]}, id="special-characters"),
        pytest.param({"keywords": [" "]}, id="blank-keyword"),
        pytest.param({"locations": ["latvia"]}, id="secondary-location"),
    ],
)
async def test_matching_options(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    freezer: FrozenDateTimeFactory,
    options: dict[str, Any],
) -> None:
    """Test options that match a job."""
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass, **options)

    job_boards.post(NABU_CASA, "Linux C++ Developer")
    await check_job_boards(hass, freezer)

    assert _titles(notifications) == ["Linux C++ Developer"]


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        pytest.param(
            {"organizations": ["openhomefoundation"]},
            "organizations_mismatch",
            id="organization",
        ),
        pytest.param(
            {"keywords": ["ux"]}, "keywords_mismatch", id="keyword-inside-word"
        ),
        pytest.param({"keywords": ["."]}, "keywords_mismatch", id="no-regex"),
        pytest.param(
            {"keywords": ["linux"], "locations": ["United States"]},
            "locations_mismatch",
            id="all-options-have-to-match",
        ),
    ],
)
async def test_mismatching_options(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    notifications: list[ServiceCall],
    options: dict[str, Any],
    reason: str,
) -> None:
    """Test that the automation trace tells which option excluded a job."""
    job_boards.post(NABU_CASA, "Linux Developer")
    await setup_integration(hass, mock_config_entry)
    await _setup_automation(hass, **options)

    await hass.services.async_call(
        BUTTON_DOMAIN,
        SERVICE_PRESS,
        {ATTR_ENTITY_ID: "button.nabu_casa_jobs_test_with_latest_job"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert notifications == []
    client = await hass_ws_client()
    trace_id = {"domain": AUTOMATION_DOMAIN, "item_id": "new_job"}
    await client.send_json_auto_id({"type": "trace/list", **trace_id})
    (trace,) = (await client.receive_json())["result"]
    assert trace["not_triggered"] is True
    await client.send_json_auto_id(
        {"type": "trace/get", "run_id": trace["run_id"], **trace_id}
    )
    trace = (await client.receive_json())["result"]
    assert reason in str(trace)


async def test_trigger_without_trace(
    hass: HomeAssistant,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test listening without a trace, like a script that waits for the trigger."""
    await setup_integration(hass, mock_config_entry)
    action = Mock()
    config = await async_validate_trigger_config(
        hass,
        cv.TRIGGER_SCHEMA(
            {
                "trigger": "open_home_jobs.new_job_posted",
                "options": {"keywords": ["developer"]},
            }
        ),
    )
    await async_initialize_triggers(hass, config, action, "test", "test", Mock())

    job_boards.post(NABU_CASA, "Designer")
    job_boards.post(NABU_CASA, "Developer")
    await check_job_boards(hass, freezer)

    action.assert_called_once()
    assert action.call_args[0][0]["trigger"]["job"]["title"] == "Developer"


@pytest.mark.usefixtures("job_boards")
async def test_invalid_options(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that an automation with an unknown organization is not accepted."""
    await setup_integration(hass, mock_config_entry)

    await _setup_automation(hass, organizations=["unknown"])

    assert hass.states.get("automation.new_job").state == STATE_UNAVAILABLE
