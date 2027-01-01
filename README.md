# Narwal Robot for Home Assistant

[![GitHub Release][releases-shield]][releases]
[![Tests][tests-shield]][tests]
[![Coverage][coverage-shield]][coverage]
[![Validate][validate-shield]][validate]
[![Lint][lint-shield]][lint]
[![License][license-shield]][license]

[![HACS Default][hacs-shield]][hacs]
[![Home Assistant][ha-shield]][ha]
[![GitHub Activity][commits-shield]][commits]
[![Maintainer][maintainer-shield]][maintainer]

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

[releases-shield]: https://img.shields.io/github/v/release/daxingplay/home-assistant-narwal-robot?style=flat-square
[releases]: https://github.com/daxingplay/home-assistant-narwal-robot/releases
[tests-shield]: https://img.shields.io/github/actions/workflow/status/daxingplay/home-assistant-narwal-robot/test.yml?branch=main&label=tests&style=flat-square
[tests]: https://github.com/daxingplay/home-assistant-narwal-robot/actions/workflows/test.yml
[coverage-shield]: https://img.shields.io/coverallsCoverage/github/daxingplay/home-assistant-narwal-robot?style=flat-square
[coverage]: https://coveralls.io/github/daxingplay/home-assistant-narwal-robot?branch=main
[validate-shield]: https://img.shields.io/github/actions/workflow/status/daxingplay/home-assistant-narwal-robot/validate.yml?branch=main&label=validate&style=flat-square
[validate]: https://github.com/daxingplay/home-assistant-narwal-robot/actions/workflows/validate.yml
[lint-shield]: https://img.shields.io/github/actions/workflow/status/daxingplay/home-assistant-narwal-robot/lint.yml?branch=main&label=lint&style=flat-square
[lint]: https://github.com/daxingplay/home-assistant-narwal-robot/actions/workflows/lint.yml
[license-shield]: https://img.shields.io/github/license/daxingplay/home-assistant-narwal-robot?style=flat-square
[license]: https://github.com/daxingplay/home-assistant-narwal-robot/blob/main/LICENSE
[hacs-shield]: https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=flat-square
[hacs]: https://github.com/hacs/integration
[ha-shield]: https://img.shields.io/badge/Home%20Assistant-2025.1%2B-41BDF5.svg?style=flat-square&logo=home-assistant
[ha]: https://www.home-assistant.io/
[commits-shield]: https://img.shields.io/github/commit-activity/y/daxingplay/home-assistant-narwal-robot?style=flat-square
[commits]: https://github.com/daxingplay/home-assistant-narwal-robot/commits/main
[maintainer-shield]: https://img.shields.io/badge/maintainer-%40daxingplay-blue.svg?style=flat-square
[maintainer]: https://github.com/daxingplay
