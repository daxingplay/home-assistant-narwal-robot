"""Home Assistant integration tests for Narwal Robot."""

from __future__ import annotations

import json
import pathlib
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.components.diagnostics import REDACTED
from homeassistant.components.vacuum import VacuumActivity
from homeassistant.const import STATE_UNKNOWN
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers.selector import TextSelector, TextSelectorType
from homeassistant.helpers.update_coordinator import UpdateFailed
from pynarwalrobot import (
    LANGUAGE_TYPES,
    VOLUME_MODES,
    NarwalAuthError,
    NarwalCommandError,
    NarwalConnectionError,
    NarwalDevice,
    NarwalError,
    NarwalRobotState,
)

from custom_components.narwal_robot import async_unload_entry
from custom_components.narwal_robot.const import (
    CONF_AREA_CODE,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_EMAIL,
    CONF_FIRMWARE_VERSION,
    CONF_INNER_FIRMWARE_VERSION,
    CONF_MOBILE,
    CONF_PASSWORD,
    CONF_POLL_INTERVAL,
    CONF_REGION,
    CONF_ROBOT_ID,
    DOMAIN,
)
from custom_components.narwal_robot.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.narwal_robot.helpers import merge_device_metadata
from custom_components.narwal_robot.sensor import (
    _CLEAN_MODE_OPTIONS,
    _ERROR_OPTIONS,
    _STATUS_OPTIONS,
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("robot_status", "station_contact", "expected_action"),
    [
        (100, True, "start"),
        (100, False, "start"),
        (301, False, "resume"),
        (300, False, "noop"),
        (600, False, "noop"),
        (901, False, "noop"),
    ],
)
async def test_vacuum_start_idempotent_and_resume(
    hass: HomeAssistant,
    *,
    robot_status: int,
    station_contact: bool,
    expected_action: str,
) -> None:
    """Verify vacuum.start does not toggle active cleaning/returning tasks."""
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
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.start_clean",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_start,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.pause_or_resume",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_resume,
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

        await hass.services.async_call(
            "vacuum", "start", {"entity_id": "vacuum.narwal_j1"}, blocking=True
        )
        if expected_action == "start":
            mock_start.assert_awaited_once()
            mock_resume.assert_not_awaited()
        elif expected_action == "resume":
            mock_resume.assert_awaited_once()
            mock_start.assert_not_awaited()
        else:
            mock_start.assert_not_awaited()
            mock_resume.assert_not_awaited()

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.asyncio
async def test_coordinator_disconnect_on_action_error_reboot_and_push_poll(
    hass: HomeAssistant,
) -> None:
    """Verify coordinator disconnects on error/reboot and reconciles push frames."""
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
            "station_contact": True,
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
        ) as mock_disconnect,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.poll_status",
            new=AsyncMock(return_value=mock_state),
        ) as mock_poll,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.locate",
            new=AsyncMock(side_effect=NarwalConnectionError("socket dead")),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.reboot",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_reboot,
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
        assert mock_poll.await_count == 1

        # Action failing with NarwalConnectionError must disconnect ws and raise error
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                "vacuum", "locate", {"entity_id": "vacuum.narwal_j1"}, blocking=True
            )
        expected_disconnects = 1
        assert mock_disconnect.await_count == expected_disconnects

        # Reboot action must disconnect cleanly and NOT immediately poll_status
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.narwal_j1_reboot_robot"},
            blocking=True,
        )
        mock_reboot.assert_awaited_once()
        expected_disconnects = 2
        assert mock_disconnect.await_count == expected_disconnects
        assert mock_poll.await_count == 1

        # Push arriving after poll_interval elapsed must trigger reconciliation poll
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        coordinator = hass.data[DOMAIN][entry.entry_id]
        coordinator._last_full_poll -= 60.0
        coordinator._handle_push_state(
            NarwalRobotState.from_payload(
                {"robot_status": 300, "clean_mode": 3, "battery_per": 95}
            )
        )
        await hass.async_block_till_done()
        expected_polls = 2
        assert mock_poll.await_count == expected_polls

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.asyncio
async def test_sensor_unknown_values_and_diagnostics_redaction(
    hass: HomeAssistant,
) -> None:
    """Verify sensors avoid literal 'unknown' and diagnostics redact PII."""
    mock_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v01.15.20",
        raw={
            "deviceId": "11-04-fa-1f",
            "snNumber": "SN-SECRET-123",
            "token": "tok-secret",
            "model": "J1",
        },
    )
    mock_state = NarwalRobotState.from_payload(
        {
            "robot_status": 0,
            "clean_mode": 99,
            "battery_per": 75,
            "error_code": 9999,
            "machine_id": "11-04-fa-1f",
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
                CONF_EMAIL: "user@example.com",
                CONF_PASSWORD: "super-secret-password",
            },
        )
        assert result2["type"] == "create_entry"
        await hass.async_block_till_done()

        # Unknown status/clean_mode should produce HA STATE_UNKNOWN (None native_value)
        status_state = hass.states.get("sensor.narwal_j1_status")
        assert status_state is not None
        assert status_state.state == STATE_UNKNOWN

        clean_mode_state = hass.states.get("sensor.narwal_j1_installed_module")
        assert clean_mode_state is not None
        assert clean_mode_state.state == STATE_UNKNOWN

        # Unrecognized error code falls back to enum option 'unknown_error'
        error_state = hass.states.get("sensor.narwal_j1_error")
        assert error_state is not None
        assert error_state.state == "unknown_error"

        # Diagnostics must redact all credentials/PII while keeping safe telemetry
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert diag["entry"]["data"][CONF_PASSWORD] == REDACTED
        assert diag["entry"]["data"][CONF_MOBILE] == REDACTED
        assert diag["entry"]["data"][CONF_EMAIL] == REDACTED
        assert diag["entry"]["data"][CONF_DEVICE_ID] == REDACTED
        assert diag["entry"]["data"][CONF_ROBOT_ID] == REDACTED
        assert diag["device"]["raw"]["deviceId"] == REDACTED
        assert diag["device"]["raw"]["snNumber"] == REDACTED
        assert diag["device"]["raw"]["token"] == REDACTED
        assert diag["device"]["model"] == "J1"
        assert diag["device"]["firmware_version"] == "v4.2.0"
        assert diag["state"]["machine_id"] == REDACTED
        expected_battery = 75
        assert diag["state"]["battery_per"] == expected_battery

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.asyncio
async def test_reauth_verifies_device_prefills_and_refreshes_metadata(
    hass: HomeAssistant,
) -> None:
    """Verify reauth pre-fills fields, checks device ownership, and updates firmware."""
    initial_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.1.0",
        inner_firmware_version="v01.14.00",
    )
    wrong_account_device = NarwalDevice(
        device_id="99-99-99-99",
        robot_id="uuid_other",
        name="Other Robot",
        model="J1",
        firmware_version="v4.1.0",
        inner_firmware_version="v01.14.00",
    )
    upgraded_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_002",
        name="Narwal J1 Updated",
        model="J1",
        firmware_version="v4.3.0",
        inner_firmware_version="v01.16.00",
    )
    mock_state = NarwalRobotState.from_payload(
        {"robot_status": 100, "clean_mode": 3, "battery_per": 100}
    )

    devices_mock = AsyncMock(
        side_effect=[
            [initial_device],  # config flow setup
            [initial_device],  # async_setup_entry metadata refresh
            [wrong_account_device],  # reauth attempt with wrong account
            [upgraded_device],  # reauth attempt with right account
            NarwalConnectionError("transient"),  # reload falls back to cached data
        ]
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
            new=devices_mock,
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
                CONF_PASSWORD: "old-password",
            },
        )
        assert result2["type"] == "create_entry"
        await hass.async_block_till_done()

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        reauth_init = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_REAUTH,
                "entry_id": entry.entry_id,
            },
            data=dict(entry.data),
        )
        assert reauth_init["type"] == "form"

        # Existing account details should be pre-filled in schema defaults
        defaults = {
            key.schema: key.default()
            for key in reauth_init["data_schema"].schema
            if hasattr(key, "default") and callable(key.default)
        }
        assert defaults[CONF_MOBILE] == "13800000000"
        assert defaults[CONF_AREA_CODE] == "86"
        assert defaults[CONF_REGION] == "cn"

        # Reauth with an account that doesn't own the device must show mismatch error
        mismatch_res = await hass.config_entries.flow.async_configure(
            reauth_init["flow_id"],
            {
                CONF_REGION: "cn",
                CONF_AREA_CODE: "86",
                CONF_MOBILE: "13900000000",
                CONF_PASSWORD: "other-password",
            },
        )
        assert mismatch_res["type"] == "form"
        assert mismatch_res["errors"] == {"base": "reauth_device_mismatch"}
        assert entry.data[CONF_PASSWORD] == "old-password"

        # Reauth with the matching account updates credentials and firmware metadata
        ok_res = await hass.config_entries.flow.async_configure(
            reauth_init["flow_id"],
            {
                CONF_REGION: "cn",
                CONF_AREA_CODE: "86",
                CONF_MOBILE: "13800000000",
                CONF_PASSWORD: "new-password",
            },
        )
        assert ok_res["type"] == "abort"
        assert ok_res["reason"] == "reauth_successful"
        await hass.async_block_till_done()

        assert entry.data[CONF_PASSWORD] == "new-password"
        assert entry.data[CONF_ROBOT_ID] == "uuid_j1_002"
        assert entry.data[CONF_DEVICE_NAME] == "Narwal J1 Updated"
        assert entry.data[CONF_FIRMWARE_VERSION] == "v4.3.0"
        assert entry.data[CONF_INNER_FIRMWARE_VERSION] == "v01.16.00"

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def test_translations_cover_all_enum_options_and_errors() -> None:
    """Verify strings.json, en.json, and zh-Hans.json cover all state options."""
    base = (
        pathlib.Path(__file__).resolve().parent.parent
        / "custom_components"
        / "narwal_robot"
    )
    files = [
        base / "strings.json",
        base / "translations" / "en.json",
        base / "translations" / "zh-Hans.json",
    ]
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert "reauth_device_mismatch" in data["config"]["error"]
        sensors = data["entity"]["sensor"]
        assert set(sensors["status"]["state"]) == set(_STATUS_OPTIONS)
        assert set(sensors["clean_mode"]["state"]) == set(_CLEAN_MODE_OPTIONS)
        assert set(sensors["error"]["state"]) == set(_ERROR_OPTIONS)
        selects = data["entity"]["select"]
        assert set(selects["volume"]["state"]) == set(VOLUME_MODES.values())
        assert set(selects["language"]["state"]) == set(LANGUAGE_TYPES.values())


@pytest.mark.asyncio
async def test_partial_discovery_preserves_metadata_and_updates_later(
    hass: HomeAssistant,
) -> None:
    """Verify partial cloud discovery keeps cached metadata and real updates apply."""
    initial_device = NarwalDevice(
        device_id="m",
        robot_id="uuid_real",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v01.15.20",
    )
    partial_device = NarwalDevice(
        device_id="m",
        robot_id="m",
        name="Narwal Robot",
        model="J1",
        firmware_version="",
        inner_firmware_version="",
        raw={"deviceId": "m"},
    )
    upgraded_device = NarwalDevice(
        device_id="m",
        robot_id="uuid_real",
        name="Narwal J1 Pro",
        model="J1",
        firmware_version="v4.3.0",
        inner_firmware_version="v01.16.00",
        raw={"deviceId": "m", "legacy_info": {"robot_model": "J1"}},
    )
    mock_state = NarwalRobotState.from_payload(
        {"robot_status": 100, "clean_mode": 3, "battery_per": 100}
    )

    devices_mock = AsyncMock(
        side_effect=[
            [initial_device],  # initial config flow
            [partial_device],  # initial setup partial discovery
            [partial_device],  # reauth partial discovery
            [upgraded_device],  # reload after reauth with genuine firmware update
        ]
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
            new=devices_mock,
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

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        coordinator = hass.data[DOMAIN][entry.entry_id]
        # Partial discovery on setup must preserve cached UUID, name, and firmware
        assert entry.data[CONF_ROBOT_ID] == "uuid_real"
        assert entry.data[CONF_DEVICE_NAME] == "Narwal J1"
        assert entry.data[CONF_FIRMWARE_VERSION] == "v4.2.0"
        assert entry.data[CONF_INNER_FIRMWARE_VERSION] == "v01.15.20"
        assert coordinator.device.robot_id == "uuid_real"
        assert coordinator.device.version_for_check == "01.15.20"

        # Partial discovery during reauth must also preserve cached metadata,
        # and the subsequent reload with a genuine firmware update applies new values
        reauth_init = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_REAUTH,
                "entry_id": entry.entry_id,
            },
            data=dict(entry.data),
        )
        reauth_done = await hass.config_entries.flow.async_configure(
            reauth_init["flow_id"],
            {
                CONF_REGION: "cn",
                CONF_AREA_CODE: "86",
                CONF_MOBILE: "13800000000",
                CONF_PASSWORD: "new-secret",
            },
        )
        assert reauth_done["type"] == "abort"
        assert reauth_done["reason"] == "reauth_successful"
        await hass.async_block_till_done()

        coordinator = hass.data[DOMAIN][entry.entry_id]
        assert entry.data[CONF_ROBOT_ID] == "uuid_real"
        assert entry.data[CONF_DEVICE_NAME] == "Narwal J1 Pro"
        assert entry.data[CONF_FIRMWARE_VERSION] == "v4.3.0"
        assert entry.data[CONF_INNER_FIRMWARE_VERSION] == "v01.16.00"
        assert coordinator.device.version_for_check == "01.16.00"

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.asyncio
async def test_failed_platform_unload_keeps_coordinator_until_success(
    hass: HomeAssistant,
) -> None:
    """Verify failed platform unload does not pop or shut down the coordinator."""
    mock_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    mock_state = NarwalRobotState.from_payload(
        {"robot_status": 100, "clean_mode": 3, "battery_per": 100}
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

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        coordinator = hass.data[DOMAIN][entry.entry_id]
        orig_shutdown = coordinator.async_shutdown
        shutdown_mock = AsyncMock(side_effect=orig_shutdown)
        coordinator.async_shutdown = shutdown_mock

        # First unload fails: coordinator must stay registered and running
        with patch.object(
            hass.config_entries,
            "async_unload_platforms",
            new=AsyncMock(return_value=False),
        ):
            assert await async_unload_entry(hass, entry) is False
        assert hass.data[DOMAIN][entry.entry_id] is coordinator
        shutdown_mock.assert_not_awaited()
        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert diag["device"]["model"] == "J1"

        # Retry succeeds: coordinator is removed and shut down exactly once
        assert await hass.config_entries.async_unload(entry.entry_id) is True
        await hass.async_block_till_done()
        assert entry.entry_id not in hass.data[DOMAIN]
        shutdown_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_command_start_clean_validation(hass: HomeAssistant) -> None:
    """Verify start_clean validates params before sending any WebSocket command."""
    mock_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    mock_state = NarwalRobotState.from_payload(
        {"robot_status": 100, "clean_mode": 3, "battery_per": 100}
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

        # Invalid string boolean / string clean_order must raise without sending
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {
                    "entity_id": "vacuum.narwal_j1",
                    "command": "start_clean",
                    "params": {"quick": "false", "clean_order": "12"},
                },
                blocking=True,
            )

        # Non-mapping params (list) must raise without sending
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {
                    "entity_id": "vacuum.narwal_j1",
                    "command": "start_clean",
                    "params": [1, 2],
                },
                blocking=True,
            )

        # Boolean items inside clean_order / non-list floor_type must raise
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {
                    "entity_id": "vacuum.narwal_j1",
                    "command": "start_clean",
                    "params": {"clean_order": [True]},
                },
                blocking=True,
            )

        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {
                    "entity_id": "vacuum.narwal_j1",
                    "command": "start_clean",
                    "params": {"floor_type": "0,0"},
                },
                blocking=True,
            )

        # Unrecognized/typo keys must raise without starting a saved-plan clean
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {
                    "entity_id": "vacuum.narwal_j1",
                    "command": "start_clean",
                    "params": {"cleanOrder": [2]},
                },
                blocking=True,
            )
        mock_start.assert_not_awaited()

        # README example succeeds with exact validated arguments
        await hass.services.async_call(
            "vacuum",
            "send_command",
            {
                "entity_id": "vacuum.narwal_j1",
                "command": "start_clean",
                "params": {
                    "clean_order": [1, 2],
                    "floor_type": [0, 0],
                    "quick": False,
                },
            },
            blocking=True,
        )
        mock_start.assert_awaited_with(
            clean_order=[1, 2], floor_type=[0, 0], quick=False
        )

        # Intentional no-params start_clean succeeds
        await hass.services.async_call(
            "vacuum",
            "send_command",
            {
                "entity_id": "vacuum.narwal_j1",
                "command": "start_clean",
            },
            blocking=True,
        )
        mock_start.assert_awaited_with(clean_order=None, floor_type=None, quick=False)

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def test_merge_device_metadata_clears_stale_inner_on_outer_update() -> None:
    """Verify outer firmware update without inner version clears stale inner version."""
    existing = {
        CONF_DEVICE_ID: "m",
        CONF_ROBOT_ID: "uuid_real",
        CONF_DEVICE_NAME: "Narwal J1",
        CONF_FIRMWARE_VERSION: "4.2.0",
        CONF_INNER_FIRMWARE_VERSION: "4.2.0",
    }

    # Discovery reports neither firmware version -> preserve both cached versions
    neither = merge_device_metadata(
        existing,
        NarwalDevice(
            device_id="m",
            robot_id="m",
            name="Narwal Robot",
            firmware_version="",
            inner_firmware_version="",
        ),
    )
    assert neither.firmware_version == "4.2.0"
    assert neither.inner_firmware_version == "4.2.0"
    assert neither.version_for_check == "4.2.0"

    # Discovery reports updated outer version without inner -> invalidate stale inner
    outer_only_update = merge_device_metadata(
        existing,
        NarwalDevice(
            device_id="m",
            robot_id="m",
            name="Narwal Robot",
            firmware_version="4.3.0",
            inner_firmware_version="",
        ),
    )
    assert outer_only_update.firmware_version == "4.3.0"
    assert outer_only_update.inner_firmware_version == ""
    assert outer_only_update.version_for_check == "4.3.0"


@pytest.mark.asyncio
async def test_config_flow_errors_multi_device_and_options_flow(
    hass: HomeAssistant,
) -> None:
    """Cover config flow error branches, multi-device selection, and options flow."""
    dev1 = NarwalDevice(
        device_id="dev-1",
        robot_id="rid-1",
        name="Narwal One",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    dev2 = NarwalDevice(
        device_id="dev-2",
        robot_id="rid-2",
        name="Narwal Two",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    mock_state = NarwalRobotState.from_payload(
        {"robot_status": 100, "clean_mode": 3, "battery_per": 100}
    )

    login_mock = AsyncMock(
        side_effect=[
            NarwalAuthError("bad creds"),
            NarwalConnectionError("offline"),
            NarwalError("unexpected"),
            "tok",
            "tok",
        ]
    )
    devices_mock = AsyncMock(
        side_effect=[
            [],  # no_devices error
            [dev1, dev2],  # select_device step
            [dev1, dev2],  # initial setup
            [dev1, dev2],  # reload after options change
        ]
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
            new=login_mock,
        ),
        patch(
            "custom_components.narwal_robot.config_flow.NarwalCloudClient.get_devices",
            new=devices_mock,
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
    ):
        init_res = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )

        # Missing both mobile and email
        res = await hass.config_entries.flow.async_configure(
            init_res["flow_id"],
            {CONF_REGION: "cn", CONF_PASSWORD: "secret"},
        )
        assert res["type"] == "form"
        assert res["errors"] == {"base": "missing_account"}

        # Invalid auth, connection error, unexpected error, and no devices
        for expected_err in ("invalid_auth", "cannot_connect", "unknown", "no_devices"):
            res = await hass.config_entries.flow.async_configure(
                init_res["flow_id"],
                {
                    CONF_REGION: "cn",
                    CONF_EMAIL: "user@example.com",
                    CONF_PASSWORD: "secret",
                },
            )
            assert res["type"] == "form"
            assert res["errors"] == {"base": expected_err}

        # Multiple devices -> select_device step
        select_res = await hass.config_entries.flow.async_configure(
            init_res["flow_id"],
            {
                CONF_REGION: "cn",
                CONF_EMAIL: "user@example.com",
                CONF_PASSWORD: "secret",
            },
        )
        assert select_res["type"] == "form"
        assert select_res["step_id"] == "select_device"

        created = await hass.config_entries.flow.async_configure(
            select_res["flow_id"],
            {CONF_DEVICE_ID: "dev-2"},
        )
        assert created["type"] == "create_entry"
        assert created["data"][CONF_DEVICE_ID] == "dev-2"
        await hass.async_block_till_done()

        # Options flow updates poll_interval and triggers reload
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        opt_init = await hass.config_entries.options.async_init(entry.entry_id)
        assert opt_init["type"] == "form"
        opt_done = await hass.config_entries.options.async_configure(
            opt_init["flow_id"],
            {CONF_POLL_INTERVAL: 60},
        )
        assert opt_done["type"] == "create_entry"
        await hass.async_block_till_done()

        coordinator = hass.data[DOMAIN][entry.entry_id]
        expected_poll_seconds = 60
        assert coordinator.update_interval is not None
        assert int(coordinator.update_interval.total_seconds()) == expected_poll_seconds

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.asyncio
async def test_setup_auth_error_and_coordinator_error_paths(
    hass: HomeAssistant,
) -> None:
    """Cover setup auth failure and coordinator update/action error paths."""
    mock_device = NarwalDevice(
        device_id="11-04-fa-1f",
        robot_id="uuid_j1_001",
        name="Narwal J1",
        model="J1",
        firmware_version="v4.2.0",
        inner_firmware_version="v4.2.0",
    )
    mock_state = NarwalRobotState.from_payload(
        {"robot_status": 100, "clean_mode": 3, "battery_per": 100}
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
            new=AsyncMock(return_value="tok"),
        ),
        patch(
            "custom_components.narwal_robot.config_flow.NarwalCloudClient.get_devices",
            new=AsyncMock(
                side_effect=[
                    [mock_device],  # config flow
                    [mock_device],  # initial setup
                    NarwalAuthError("expired"),  # reload triggers ConfigEntryAuthFailed
                ]
            ),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.connect",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.disconnect",
            new=AsyncMock(),
        ) as mock_disconnect,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.poll_status",
            new=AsyncMock(
                side_effect=[
                    mock_state,
                    NarwalAuthError("token invalid"),
                    NarwalConnectionError("socket lost"),
                ]
            ),
        ),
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

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        coordinator = hass.data[DOMAIN][entry.entry_id]

        # _async_update_data maps NarwalAuthError -> ConfigEntryAuthFailed
        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()

        # _async_update_data maps NarwalConnectionError -> disconnect + UpdateFailed
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()
        assert mock_disconnect.await_count == 1

        # async_send_action maps NarwalAuthError -> ConfigEntryAuthFailed
        async def _raise_auth() -> dict[str, int]:
            msg = "expired"
            raise NarwalAuthError(msg)

        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator.async_send_action("test", _raise_auth())

        # async_send_action maps generic NarwalCommandError -> HomeAssistantError
        # without disconnecting ws
        async def _raise_cmd() -> dict[str, int]:
            msg = "code=2013"
            raise NarwalCommandError(msg)

        with pytest.raises(HomeAssistantError):
            await coordinator.async_send_action("test", _raise_cmd())
        assert mock_disconnect.await_count == 1

        # _handle_push_state safely returns when update_interval is None
        coordinator.update_interval = None
        coordinator._handle_push_state(mock_state)

        # Reload with NarwalAuthError during _async_resolve_device triggers reauth
        assert await hass.config_entries.async_reload(entry.entry_id) is False
        await hass.async_block_till_done()
        assert entry.state == config_entries.ConfigEntryState.SETUP_ERROR


@pytest.mark.asyncio
async def test_vacuum_commands_select_language_and_edge_states(
    hass: HomeAssistant,
) -> None:
    """Cover vacuum stop/send_command shortcuts, language select, and None/error."""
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
            "clean_mode": None,
            "battery_per": 100,
            "error_code": 3018,
            "language": 0,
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
            new=AsyncMock(return_value="tok"),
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
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.stop_clean",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_stop,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.wash_mop",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_wash,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.build_map",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_map,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.reboot",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_reboot,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.send_command",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_raw,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.start_clean",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_start,
        patch(
            "custom_components.narwal_robot.coordinator.NarwalJ1WebSocketClient.set_language",
            new=AsyncMock(return_value={"code": 0}),
        ) as mock_lang,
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

        # Error code while idle -> VacuumActivity.ERROR; clean_mode None -> unknown
        vac = hass.states.get("vacuum.narwal_j1")
        assert vac is not None
        assert vac.state == VacuumActivity.ERROR
        clean_mode_sensor = hass.states.get("sensor.narwal_j1_installed_module")
        assert clean_mode_sensor is not None
        assert clean_mode_sensor.state == STATE_UNKNOWN

        # Stop & send_command shortcuts + raw service + quick=None/non-bool
        await hass.services.async_call(
            "vacuum", "stop", {"entity_id": "vacuum.narwal_j1"}, blocking=True
        )
        mock_stop.assert_awaited_once()

        for cmd, mock_fn in (
            ("wash_mop", mock_wash),
            ("build_map", mock_map),
            ("reboot", mock_reboot),
        ):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {"entity_id": "vacuum.narwal_j1", "command": cmd},
                blocking=True,
            )
            mock_fn.assert_awaited_once()

        await hass.services.async_call(
            "vacuum",
            "send_command",
            {
                "entity_id": "vacuum.narwal_j1",
                "command": "/pita/custom",
                "params": {"a": 1},
            },
            blocking=True,
        )
        mock_raw.assert_awaited_once_with("/pita/custom", {"a": 1})

        await hass.services.async_call(
            "vacuum",
            "send_command",
            {
                "entity_id": "vacuum.narwal_j1",
                "command": "start_clean",
                "params": {"quick": None},
            },
            blocking=True,
        )
        mock_start.assert_awaited_once_with(
            clean_order=None, floor_type=None, quick=False
        )

        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "vacuum",
                "send_command",
                {
                    "entity_id": "vacuum.narwal_j1",
                    "command": "start_clean",
                    "params": {"quick": 1},
                },
                blocking=True,
            )

        # Language select
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": "select.narwal_j1_voice_language", "option": "english"},
            blocking=True,
        )
        mock_lang.assert_awaited_once_with(1)

        # Unknown status code (800 upgrading) -> IDLE, and coordinator.data=None -> None
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        coordinator = hass.data[DOMAIN][entry.entry_id]
        coordinator.async_set_updated_data(
            NarwalRobotState.from_payload({"robot_status": 800, "error_code": 0})
        )
        await hass.async_block_till_done()
        vac_upgrading = hass.states.get("vacuum.narwal_j1")
        assert vac_upgrading is not None
        assert vac_upgrading.state == VacuumActivity.IDLE

        coordinator.data = None
        coordinator.async_update_listeners()
        await hass.async_block_till_done()
        vac_none = hass.states.get("vacuum.narwal_j1")
        assert vac_none is not None
        assert vac_none.state == STATE_UNKNOWN
        bat_none = hass.states.get("sensor.narwal_j1_battery")
        assert bat_none is not None
        assert bat_none.state == STATE_UNKNOWN

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
