"""Config flow for Narwal Robot integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from pynarwalrobot import (
    DEFAULT_AREA_CODE,
    DEFAULT_REGION,
    NarwalAuthError,
    NarwalCloudClient,
    NarwalConnectionError,
    NarwalDevice,
    NarwalError,
)

from .const import (
    CONF_AREA_CODE,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_EMAIL,
    CONF_FIRMWARE_VERSION,
    CONF_INNER_FIRMWARE_VERSION,
    CONF_LOGIN_TYPE,
    CONF_MOBILE,
    CONF_PASSWORD,
    CONF_POLL_INTERVAL,
    CONF_REGION,
    CONF_ROBOT_ID,
    CONF_ROBOT_MODEL,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    LOGIN_TYPE_EMAIL,
    LOGIN_TYPE_PHONE,
    MAX_POLL_INTERVAL,
    MIN_POLL_INTERVAL,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.config_entries import ConfigFlowResult

_LOGGER = logging.getLogger(__name__)


def _device_metadata_dict(device: NarwalDevice) -> dict[str, Any]:
    """Extract device metadata fields persisted in config entry data."""
    return {
        CONF_DEVICE_ID: device.device_id,
        CONF_ROBOT_ID: device.robot_id,
        CONF_DEVICE_NAME: device.name,
        CONF_ROBOT_MODEL: device.model,
        CONF_FIRMWARE_VERSION: device.firmware_version,
        CONF_INNER_FIRMWARE_VERSION: device.inner_firmware_version,
    }


class NarwalRobotConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Narwal Robot."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow state."""
        self._auth_data: dict[str, Any] = {}
        self._devices: list[NarwalDevice] = []
        self._reauth_entry: config_entries.ConfigEntry | None = None

    async def _async_finish_login(
        self, devices: list[NarwalDevice]
    ) -> tuple[ConfigFlowResult | None, str | None]:
        """Complete reauth or advance initial setup after login succeeds."""
        if self._reauth_entry is not None:
            target_id = self._reauth_entry.data.get(CONF_DEVICE_ID)
            matched = next((d for d in devices if d.device_id == target_id), None)
            if matched is None:
                return None, "reauth_device_mismatch"
            data_updates = {
                **self._auth_data,
                **_device_metadata_dict(matched),
            }
            return (
                self.async_update_reload_and_abort(
                    self._reauth_entry,
                    data_updates=data_updates,
                ),
                None,
            )
        if len(devices) == 1:
            return await self._create_device_entry(devices[0]), None
        return await self.async_step_select_device(), None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle initial login step (phone+password or email+password)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            region = str(user_input.get(CONF_REGION, DEFAULT_REGION)).strip().lower()
            area_code = str(user_input.get(CONF_AREA_CODE, DEFAULT_AREA_CODE)).strip()
            mobile = str(user_input.get(CONF_MOBILE, "")).strip()
            email = str(user_input.get(CONF_EMAIL, "")).strip()
            password = str(user_input.get(CONF_PASSWORD, ""))

            if not mobile and not email:
                errors["base"] = "missing_account"
            else:
                login_type = LOGIN_TYPE_PHONE if mobile else LOGIN_TYPE_EMAIL
                session = async_get_clientsession(self.hass)
                cloud = NarwalCloudClient(
                    session,
                    region=region,
                    mobile=mobile or None,
                    area_code=area_code,
                    email=email or None,
                    password=password,
                )
                try:
                    await cloud.login()
                    devices = await cloud.get_devices()
                except NarwalAuthError:
                    errors["base"] = "invalid_auth"
                except NarwalConnectionError:
                    errors["base"] = "cannot_connect"
                except NarwalError as err:
                    _LOGGER.warning("Narwal setup error: %s", err)
                    errors["base"] = "unknown"
                else:
                    if not devices:
                        errors["base"] = "no_devices"
                    else:
                        self._auth_data = {
                            CONF_REGION: region,
                            CONF_LOGIN_TYPE: login_type,
                            CONF_AREA_CODE: area_code,
                            CONF_MOBILE: mobile,
                            CONF_EMAIL: email,
                            CONF_PASSWORD: password,
                        }
                        self._devices = devices
                        flow_result, err_key = await self._async_finish_login(devices)
                        if flow_result is not None:
                            return flow_result
                        if err_key is not None:
                            errors["base"] = err_key

        defaults: Mapping[str, Any] = (
            user_input
            if user_input is not None
            else (self._reauth_entry.data if self._reauth_entry is not None else {})
        )
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_REGION, default=defaults.get(CONF_REGION, DEFAULT_REGION)
                ): vol.In(["cn", "us", "eu"]),
                vol.Optional(
                    CONF_AREA_CODE,
                    default=defaults.get(CONF_AREA_CODE, DEFAULT_AREA_CODE),
                ): str,
                vol.Optional(CONF_MOBILE, default=defaults.get(CONF_MOBILE, "")): str,
                vol.Optional(CONF_EMAIL, default=defaults.get(CONF_EMAIL, "")): str,
                vol.Required(CONF_PASSWORD): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_select_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose which robot to configure when multiple exist."""
        device_map = {
            d.device_id: f"{d.name} ({d.model} - {d.device_id})" for d in self._devices
        }
        if user_input is not None:
            chosen_id = user_input[CONF_DEVICE_ID]
            chosen = next(d for d in self._devices if d.device_id == chosen_id)
            return await self._create_device_entry(chosen)

        schema = vol.Schema({vol.Required(CONF_DEVICE_ID): vol.In(device_map)})
        return self.async_show_form(step_id="select_device", data_schema=schema)

    async def async_step_reauth(
        self, _entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication when credentials expire."""
        self._reauth_entry = self._get_reauth_entry()
        return await self.async_step_user()

    async def _create_device_entry(self, device: NarwalDevice) -> ConfigFlowResult:
        await self.async_set_unique_id(device.device_id)
        self._abort_if_unique_id_configured()
        data = {
            **self._auth_data,
            **_device_metadata_dict(device),
        }
        return self.async_create_entry(
            title=f"{device.name} ({device.model})", data=data
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        _config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow handler."""
        return NarwalRobotOptionsFlow()


class NarwalRobotOptionsFlow(config_entries.OptionsFlow):
    """Handle options for Narwal Robot."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the integration options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self.config_entry.options.get(
            CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_POLL_INTERVAL, default=current): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_POLL_INTERVAL, max=MAX_POLL_INTERVAL),
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
