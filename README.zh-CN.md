# Home Assistant 云鲸机器人集成（Narwal Robot）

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

基于 [`pynarwalrobot`](https://github.com/daxingplay/pynarwalrobot) 开发的 Home Assistant 自定义集成，用于直接接入并控制**云鲸（Narwal）**扫拖机器人。

[English README](./README.md)

## 支持型号

- **云鲸 J1（中国大陆版）**：通过云端认证与加密 WebSocket 实现实时状态推送与控制

## 功能特性

- **图形化配置（Config Flow）**：支持手机号/邮箱 + 密码登录、自动发现绑定设备、凭证失效自动重新认证、可调轮询间隔。
- **扫地机实体（`vacuum.<name>`）**：
  - 支持开始清洁、暂停/继续、停止、回充、定位
  - 支持 `vacuum.send_command` 指定房间与湿度清洁（`start_clean`）、洗拖布（`wash_mop`）、建图（`build_map`）、重启（`reboot`）
- **传感器实体**：电量、详细状态（扫地中/拖地中/洗拖布/烘干等）、当前模块（扫地/拖地）、故障状态、清洁进度、清洁面积、清洁时长、清水箱/污水箱/尘盒状态。
- **按钮实体**：清洗拖布、定位机器人、建图、重启机器人。
- **选择实体**：语音音量（静音/低/中/高）、语音语言（中文/英文）。

## 安装方式

### 通过 HACS 安装（推荐）

1. 在 Home Assistant 中打开 **HACS**，直接搜索 **Narwal Robot**。
2. 点击 **下载（Download）**，然后重启 Home Assistant。
3. 前往 **设置 → 设备与服务 → 添加集成 → 搜索 Narwal Robot**，输入云鲸账号登录即可。

*（如果在搜索中尚未出现，可在 **HACS → 右上角菜单 → 自定义存储库** 中手动添加 `https://github.com/daxingplay/home-assistant-narwal-robot`，类别选择 **集成（Integration）**。）*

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
