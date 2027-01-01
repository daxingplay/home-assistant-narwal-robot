"""Shared helper utilities for the Narwal Robot integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pynarwalrobot import NarwalDevice

from .const import (
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_FIRMWARE_VERSION,
    CONF_INNER_FIRMWARE_VERSION,
    CONF_ROBOT_ID,
    CONF_ROBOT_MODEL,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

_DEFAULT_DEVICE_NAME = "Narwal Robot"
_DEFAULT_ROBOT_MODEL = "J1"


def device_metadata_dict(device: NarwalDevice) -> dict[str, Any]:
    """Extract device metadata fields persisted in config entry data."""
    return {
        CONF_DEVICE_ID: device.device_id,
        CONF_ROBOT_ID: device.robot_id,
        CONF_DEVICE_NAME: device.name,
        CONF_ROBOT_MODEL: device.model,
        CONF_FIRMWARE_VERSION: device.firmware_version,
        CONF_INNER_FIRMWARE_VERSION: device.inner_firmware_version,
    }


def merge_device_metadata(
    existing: Mapping[str, Any], discovered: NarwalDevice
) -> NarwalDevice:
    """Merge discovered device metadata without clobbering cached values."""
    device_id = discovered.device_id

    existing_robot_id = str(existing.get(CONF_ROBOT_ID) or "")
    if discovered.robot_id and (
        discovered.robot_id != device_id
        or not existing_robot_id
        or existing_robot_id == device_id
    ):
        robot_id = discovered.robot_id
    else:
        robot_id = existing_robot_id

    existing_name = str(existing.get(CONF_DEVICE_NAME) or "")
    if discovered.name and (
        discovered.name != _DEFAULT_DEVICE_NAME or not existing_name
    ):
        name = discovered.name
    else:
        name = existing_name or _DEFAULT_DEVICE_NAME

    existing_model = str(existing.get(CONF_ROBOT_MODEL) or "")
    raw = discovered.raw
    legacy_info = (
        raw.get("legacy_info") if isinstance(raw.get("legacy_info"), dict) else {}
    )
    has_explicit_model = bool(
        legacy_info.get("robot_model")
        or raw.get("robot_model")
        or raw.get("productModel")
        or raw.get("model")
    )
    if discovered.model and (
        discovered.model != _DEFAULT_ROBOT_MODEL
        or not existing_model
        or has_explicit_model
    ):
        model = discovered.model
    else:
        model = existing_model or _DEFAULT_ROBOT_MODEL

    existing_fw = str(existing.get(CONF_FIRMWARE_VERSION) or "")
    existing_inner_fw = str(existing.get(CONF_INNER_FIRMWARE_VERSION) or "")
    firmware_version = discovered.firmware_version or existing_fw
    if discovered.inner_firmware_version:
        inner_firmware_version = discovered.inner_firmware_version
    elif discovered.firmware_version and discovered.firmware_version != existing_fw:
        inner_firmware_version = ""
    else:
        inner_firmware_version = existing_inner_fw

    return NarwalDevice(
        device_id=device_id,
        robot_id=robot_id,
        name=name,
        model=model,
        product_id=discovered.product_id,
        firmware_version=firmware_version,
        inner_firmware_version=inner_firmware_version,
        sn_number=discovered.sn_number,
        raw=dict(discovered.raw),
    )
