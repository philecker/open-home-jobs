"""Test the notification blueprint."""

from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

from freezegun.api import FrozenDateTimeFactory
import probatio
from pytest_homeassistant.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
    mock_platform,
)
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.automation import DOMAIN as AUTOMATION_DOMAIN
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint import models
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    template,
)
from homeassistant.helpers.typing import ConfigType, TemplateVarsType
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict

from . import NABU_CASA, JobBoards, check_job_boards, setup_integration

BLUEPRINT_PATH = "open_home_jobs/new_job_notification.yaml"
BLUEPRINT_FILE = (
    Path(__file__).parent.parent / "blueprints" / AUTOMATION_DOMAIN / BLUEPRINT_PATH
)


def _mock_mobile_app(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Mock the mobile_app integration and return the notifications that it sends."""
    notifications: list[dict[str, Any]] = []

    async def async_call_action_from_config(
        hass: HomeAssistant,
        config: ConfigType,
        variables: TemplateVarsType,
        context: Context | None,
    ) -> None:
        notifications.append(
            {
                key: template.render_complex(config[key], variables)
                for key in ("title", "message", "data")
            }
        )

    mock_integration(hass, MockModule("mobile_app"))
    mock_platform(
        hass,
        "mobile_app.device_action",
        Mock(
            spec_set=["ACTION_SCHEMA", "async_call_action_from_config"],
            ACTION_SCHEMA=cv.DEVICE_ACTION_BASE_SCHEMA.extend(
                {
                    probatio.Required("type"): "notify",
                    probatio.Required("title"): cv.template,
                    probatio.Required("message"): cv.template,
                    probatio.Required("data"): cv.template_complex,
                }
            ),
            async_call_action_from_config=async_call_action_from_config,
        ),
    )
    return notifications


async def test_new_job_notification(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    job_boards: JobBoards,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    snapshot: SnapshotAssertion,
) -> None:
    """Test that a phone is notified about every job."""
    notifications = _mock_mobile_app(hass)
    phone_entry = MockConfigEntry(domain="mobile_app")
    await setup_integration(hass, phone_entry)
    phone = device_registry.async_get_or_create(
        config_entry_id=phone_entry.entry_id, identifiers={("mobile_app", "phone")}
    )
    await setup_integration(hass, mock_config_entry)

    blueprint = models.Blueprint(
        await hass.async_add_executor_job(load_yaml_dict, str(BLUEPRINT_FILE)),
        expected_domain=AUTOMATION_DOMAIN,
        path=BLUEPRINT_PATH,
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    with patch.object(
        models.DomainBlueprints, "_load_blueprint", return_value=blueprint
    ):
        assert await async_setup_component(
            hass,
            AUTOMATION_DOMAIN,
            {
                AUTOMATION_DOMAIN: {
                    "use_blueprint": {
                        "path": BLUEPRINT_PATH,
                        "input": {"notify_device": phone.id},
                    }
                }
            },
        )

    job_boards.post(NABU_CASA, "Developer")
    job_boards.post(NABU_CASA, "Nomad", location=None, secondaryLocations=None)
    await check_job_boards(hass, freezer)

    assert notifications == snapshot
