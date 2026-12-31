"""Home Assistant integration tests for Narwal Robot."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers.selector import TextSelector, TextSelectorType
from pynarwalrobot import NarwalDevice, NarwalRobotState

from custom_components.narwal_robot.const import (
    CONF_AREA_CODE,
    CONF_DEVICE_ID,
    CONF_MOBILE,
    CONF_PASSWORD,
    CONF_REGION,
    CONF_ROBOT_ID,
    DOMAIN,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom_components from workspace."""
    return enable_custom_integrations


@pytest.mark.asyncio
async def test_config_flow_and_setup(hass: HomeAssistant) -> None:
    """Verify UI config flow, entity registration, and vacuum/button/select actions."""
    mock_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    mock_state = NarwalRobotState.from_payload(
        {
            "robot_status": 100,
            "clean_mode": 3,
            "battery_per": 100,
            "charge_status": False,
            "station_contact": True,
            "working_progress": 0.0,
            "cleaned_area": 0.0,
            "duration": 0,
            "error_code": 0,
            "clean_bucket": 0,
            "slop_bucket": 0,
            "dust_box": 1,
            "volume": 1,
            "language": 0,
            "clean_order": [2, 1],
            "humidity": [0, 0],
        }
    )

    with (
        patch(
            "custom_components.narwal_robot.async_get_clientsession",
            return_value=None,
        ),
        patch(
            "custom_components.narwal_robot.config_flow.async_get_clientsession",
            return_value=None,
        ),
        patch(
            "custom_components.narwal_robot.coordinator.async_get_clientsession",
            return_value=None,
        ),
        patch(
            "custom_components.narwal_robot.config_flow.NarwalCloudClient.login",
            new=AsyncMock(return_value="mock-token"),
        ),
        patch(
            "custom_components.narwal_robot.config_flow.NarwalCloudClient.get_devices",
            new=AsyncMock(return_value=[mock_device]),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.connect",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.disconnect",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.poll_status",
            new=AsyncMock(return_value=mock_state),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.start_clean",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_start,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.return_to_base",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_dock,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.wash_mop",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_wash,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.set_volume",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_volume,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        assert result["type"] == "form"
        pw_validator = next(
            val
            for key, val in result["data_schema"].schema.items()
            if getattr(key, "schema", None) == CONF_PASSWORD
        )
        assert isinstance(pw_validator, TextSelector)
        assert pw_validator.config["type"] == TextSelectorType.PASSWORD

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_REGION: "cn",
                CONF_AREA_CODE: "86",
                CONF_MOBILE: "13800000000",
                CONF_PASSWORD: "secret",
            },
        )
        assert result2["type"] == "create_entry"
        assert result2["data"][CONF_DEVICE_ID] == "11-04-fa-1f"
        assert result2["data"][CONF_ROBOT_ID] == "uuid_j1_001"
        await hass.async_block_till_done()

        vac_state = hass.states.get("vacuum.narwal_j1")
        assert vac_state is not None
        assert vac_state.state == "docked"
        assert vac_state.attributes["clean_mode"] == "mop"

        bat_state = hass.states.get("sensor.narwal_j1_battery")
        assert bat_state is not None
        assert bat_state.state == "100"

        status_state = hass.states.get("sensor.narwal_j1_status")
        assert status_state is not None
        assert status_state.state == "idle"

        await hass.services.async_call(
            "vacuum", "start", {"entity_id": "vacuum.narwal_j1"}, blocking=True
        )
        mock_start.assert_awaited_once()

        await hass.services.async_call(
            "vacuum", "return_to_base", {"entity_id": "vacuum.narwal_j1"}, blocking=True
        )
        mock_dock.assert_awaited_once()

        await hass.services.async_call(
            "button", "press", {"entity_id": "button.narwal_j1_wash_mop"}, blocking=True
        )
        mock_wash.assert_awaited_once()

        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": "select.narwal_j1_voice_volume", "option": "high"},
            blocking=True,
        )
        mock_volume.assert_awaited_once_with(3)

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("robot_status", "station_contact", "expected_state", "should_call_pause"),
    [
        (100, True, "docked", False),
        (100, False, "idle", False),
        (301, False, "paused", False),
        (300, False, "cleaning", True),
        (600, False, "returning", True),
    ],
)
async def test_vacuum_pause_only_when_pausable(
    hass: HomeAssistant,
    *,
    robot_status: int,
    station_contact: bool,
    expected_state: str,
    should_call_pause: bool,
) -> None:
    """Verify vacuum.pause only sends cmd=3 when the robot is actively pausable."""
    mock_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    mock_state = NarwalRobotState.from_payload(
        {
            "robot_status": robot_status,
            "clean_mode": 3,
            "battery_per": 80,
            "charge_status": False,
            "station_contact": station_contact,
            "error_code": 0,
        }
    )

    with (
        patch(
            "custom_components.narwal_robot.async_get_clientsession",
            return_value=None,
        ),
        patch(
            "custom_components.narwal_robot.config_flow.async_get_clientsession",
            return_value=None,
        ),
        patch(
            "custom_components.narwal_robot.coordinator.async_get_clientsession",
            return_value=None,
        ),
        patch(
            "custom_components.narwal_robot.config_flow.NarwalCloudClient.login",
            new=AsyncMock(return_value="mock-token"),
        ),
        patch(
            "custom_components.narwal_robot.config_flow.NarwalCloudClient.get_devices",
            new=AsyncMock(return_value=[mock_device]),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.connect",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.disconnect",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.poll_status",
            new=AsyncMock(return_value=mock_state),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.pause_or_resume",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_pause,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_REGION: "cn",
                CONF_AREA_CODE: "86",
                CONF_MOBILE: "13800000000",
                CONF_PASSWORD: "secret",
            },
        )
        assert result2["type"] == "create_entry"
        await hass.async_block_till_done()

        vac_state = hass.states.get("vacuum.narwal_j1")
        assert vac_state is not None
        assert vac_state.state == expected_state

        await hass.services.async_call(
            "vacuum", "pause", {"entity_id": "vacuum.narwal_j1"}, blocking=True
        )
        if should_call_pause:
            mock_pause.assert_awaited_once()
        else:
            mock_pause.assert_not_awaited()

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
