# Narwal Robot for Home Assistant

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration)
[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=daxingplay&repository=home-assistant-narwal-robot&category=integration)

Custom Home Assistant integration for **Narwal (云鲸)** floor-cleaning robots, powered by [`pynarwalrobot`](https://github.com/daxingplay/pynarwalrobot).

[简体中文文档](./README.zh-CN.md)

## Supported Models

- **Narwal J1** (CN mainland cloud + encrypted WebSocket real-time push & control)

## Features

- **UI Config Flow & Options Flow**: Sign in with your Narwal CN phone number (or email) and password; automatic device discovery and re-authentication support.
- **Vacuum Entity (`vacuum.<name>`)**:
  - Live state (`cleaning`, `docked`, `returning`, `paused`, `idle`, `error`) via encrypted WebSocket push + periodic polling
  - Actions: `start`, `pause`, `stop`, `return_to_base`, `locate`
  - Custom `vacuum.send_command` support (`start_clean` with `clean_order`/`floor_type`/`quick`, `wash_mop`, `build_map`, `reboot`, or raw `/pita/...` service)
- **Sensors**: Battery, Status (`sweeping`, `mopping`, `washing_mop`, `drying_mop`, `returning`, etc.), Installed Module (`sweep` / `mop`), Error, Cleaning Progress, Cleaned Area, Cleaning Duration, Clean/Dirty Water Tanks, Dust Box.
- **Buttons**: Wash Mop, Locate Robot, Build Map, Reboot Robot.
- **Selects**: Voice Volume (`mute` / `low` / `medium` / `high`), Voice Language (`chinese` / `english`).

## Installation

### Via HACS (Recommended)

1. Open **HACS** in Home Assistant and search for **Narwal Robot**.
2. Click **Download** and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Narwal Robot**.

*(If it does not appear in search yet, add `https://github.com/daxingplay/home-assistant-narwal-robot` via **HACS → ⋮ → Custom repositories** with category **Integration**.)*

### Manual

Copy `custom_components/narwal_robot` into your Home Assistant `config/custom_components/narwal_robot` directory and restart Home Assistant.

## Automation Example

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.narwal
data:
  command: start_clean
  params:
    clean_order: [1, 2]
    floor_type: [0, 0]
    quick: false
```

## Development

```bash
python3 -m pip install -r requirements_test.txt
pytest -v tests
```
