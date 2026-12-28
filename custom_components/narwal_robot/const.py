"""Constants for the Narwal Robot Home Assistant integration."""

from __future__ import annotations

DOMAIN = "narwal_robot"

CONF_REGION = "region"
CONF_LOGIN_TYPE = "login_type"
CONF_AREA_CODE = "area_code"
CONF_MOBILE = "mobile"
CONF_EMAIL = "email"
CONF_PASSWORD = "password"  # noqa: S105
CONF_DEVICE_ID = "device_id"
CONF_ROBOT_ID = "robot_id"
CONF_DEVICE_NAME = "device_name"
CONF_ROBOT_MODEL = "robot_model"
CONF_FIRMWARE_VERSION = "firmware_version"
CONF_INNER_FIRMWARE_VERSION = "inner_firmware_version"
CONF_POLL_INTERVAL = "poll_interval"

LOGIN_TYPE_PHONE = "phone"
LOGIN_TYPE_EMAIL = "email"

DEFAULT_POLL_INTERVAL = 30
MIN_POLL_INTERVAL = 10
MAX_POLL_INTERVAL = 300
