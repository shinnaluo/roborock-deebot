# Roborock Deebot（Home Assistant 石头扫地机集成）

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Roborock Deebot 是一个面向 Home Assistant 的石头（Roborock）扫地机器人自定义集成：本地优先、云端兜底，
直接对接石头 App 的账号体系，不经过小米 MIoT，因此没有小米云那套地图请求次数限制。

本项目是 [`humbertogontijo/homeassistant-roborock`](https://github.com/humbertogontijo/homeassistant-roborock)（743 ★）
的维护分支，已合并同类集成的成熟做法并修掉了上游遗留的几个坑，详见「与上游的差异」。

---

## 为什么选这个基座

| 仓库 | 状态 | 说明 |
| --- | --- | --- |
| `humbertogontijo/homeassistant-roborock` | 已归档（2025-03） | 功能最完整、用户最多，但作者已停止维护，README 建议转官方内置集成 |
| `blka/homeassistant-roborock` | 活跃（仅 1 次提交） | 上面仓库的补丁分支，只加了新版库的兼容修复，本质仍是 2023 年的代码 |
| `xiamy-summer/ha-ecovacs-deebot` | 活跃 | 科沃斯 Deebot 的集成，品牌不同，但基站动作按钮、中文翻译等设计值得借鉴 |

结论：**功能面以 humbertogontijo 版为最佳，但要能用、能长期跑，必须在它的补丁分支上继续往前走** ——
这就是 `roborock-deebot` 的起点（fork 自 `blka/homeassistant-roborock`，保留完整历史与 MIT 许可）。

## 与上游的差异（1.1.0）

**依赖与兼容性**

- `python-roborock` 2.12.1 → **2.61.0**（2.x 最终版），修掉 “Attempting to create a future with an existing id”
  与 4 秒超时后设备掉线的问题，并兼容新版 HA 的 asyncio 行为。
- 跟随新版库调整导入：设备发现协议 `RoborockProtocol` 已从 `roborock.protocol` 迁到 `roborock.broadcast_protocol`（保留旧版回退）。
- 移除未在 `manifest.json` 声明的第三方 `python-slugify` 依赖，统一改用 `homeassistant.util.slugify`，避免安装时缺包。

**新能力（借鉴同类集成）**

- **诊断下载**（设置 → 设备与服务 → 集成 → 下载诊断信息）：输出设备 props、房间映射、地图列表与刷新状态，账号/密码/令牌自动脱敏。参照官方 core 集成的 diagnostics 实现。
- **简体中文翻译**：全部实体名、运行状态、故障码、风扇/水量档位、配置与选项流程中文化。
- **基站动作按钮**：`清洗拖布`、`集尘`，按 `dock_type` 自动判断是否创建（无基站/不支持该动作的机型不会出现空按钮）。思路来自 `ha-ecovacs-deebot` 的基站动作按钮。
- **按房间名清扫服务** `roborock.vacuum_clean_segment_by_name`：直接用 App 里的房间名（如 `客厅`、`厨房`）下发选区清扫，无需记 segment id。
- **刷新间隔可配置**：通用设置里 10–600 秒可选，默认 30 秒。

**修复的 Bug**

- 设备不可达时，原代码把 `devices[device_id]` 置为 `None`，之后各平台初始化会 `TypeError` 崩溃 → 改为移除该设备并记录日志。
- 推送更新（MQTT 回调）后 `coordinator.data` 被错误地赋成 `props`，导致所有读取 `coordinator.data.props` 的实体报错 → 恢复为 `RoborockHassDeviceInfo`。
- 云端/本地超时只捕获 `RoborockException`，`asyncio.TimeoutError` 会变成未处理异常 → 统一转成 `UpdateFailed`，实体正常变为不可用。

## 支持的实体

| 类型 | 内容 |
| --- | --- |
| vacuum | 启动 / 暂停 / 停止 / 回充 / 定点清扫 / 定位 / 风扇档位 / 状态 / 电量 |
| camera | 实时地图（房间、路径、禁区、障碍物、拖布路径等图层） |
| sensor | 电量、当前/上次/累计清扫时长与面积、清扫次数、集尘次数、耗材剩余、当前房间、当前地图、清扫进度、基站状态、拖布烘干剩余时间、故障码 |
| binary_sensor | 拖布已安装、水箱已安装、缺水 |
| select | 清扫路线（快速/标准/深度）、拖布水量 |
| number | 音量 |
| switch | 童锁、状态指示灯、勿扰、谷电充电 |
| time | 勿扰起止、谷电充电起止 |
| button | 重置主刷/边刷/滤网/传感器寿命、清洗拖布、集尘 |

## 安装

1. HACS → 集成 → 右上角菜单 → 自定义存储库，添加 `https://github.com/shinnaluo/roborock-deebot`，类别选「集成」。
2. 搜索 `Roborock Deebot` 安装，重启 Home Assistant。
3. 设置 → 设备与服务 → 添加集成 → 搜索 `Roborock`（domain 仍是 `roborock`，可直接覆盖升级原有自定义组件）。
4. 输入石头 App 的邮箱，选择验证码或密码登录。

网络要求（本地模式）：HA 能收到 58866 端口的设备广播，并能访问设备的 58867 端口；不满足时在选项里打开「使用云端模式」。

## 服务示例

```yaml
service: roborock.vacuum_clean_segment_by_name
target:
  entity_id: vacuum.roborock_s7
data:
  rooms:
    - 客厅
    - 厨房
  repeats: 2
```

其他可用服务：`vacuum_clean_segment`、`vacuum_clean_zone`、`vacuum_goto`、`vacuum_load_multi_map`、
`vacuum_remote_control_start/stop/move/move_step`。

## 与官方内置集成的关系

Home Assistant 内置的 `roborock` 集成由原班维护者继续开发，日常使用优先推荐它。本项目面向需要
自定义组件形态的场景：更细的地图图层配置、额外的选区/遥控服务、按房间名清扫、可调刷新间隔，
以及愿意自己改代码的用户。

## Roadmap

- 跟随 `python-roborock` 8.x/最新主线重构客户端层（当前锁定 2.x 末版以保持稳定）。
- 地图相机支持按房间着色与自定义图层开关的前端化配置。
- 繁体中文（zh-Hant）翻译。

## 致谢

- [humbertogontijo](https://github.com/humbertogontijo) —— 原始集成与 `python-roborock`
- [blka](https://github.com/blka) —— 兼容性补丁分支
- [xiamy-summer/ha-ecovacs-deebot](https://github.com/xiamy-summer/ha-ecovacs-deebot) —— 基站按钮与中文翻译的参考
- [rovo89](https://gist.github.com/rovo89/dff47ed19fca0dfdda77503e66c2b7c7)、[PiotrMachowski](https://github.com/PiotrMachowski/Home-Assistant-custom-components-Xiaomi-Cloud-Map-Extractor) —— 协议与地图解析

## License

MIT，与原项目一致。

---

## English summary

A maintained fork of `humbertogontijo/homeassistant-roborock` for Roborock vacuums in Home Assistant.
Compared with upstream it ships: python-roborock 2.61.0 (fixes future-id collisions and 4 s timeouts),
diagnostics support with redacted credentials, Simplified Chinese translations, dock action buttons
(wash mop / empty dustbin, gated by `dock_type`), a `vacuum_clean_segment_by_name` service that cleans
rooms by the names used in the Roborock app, a configurable polling interval (10–600 s), and fixes for
three long-standing bugs (unreachable devices crashing platform setup, `coordinator.data` being replaced
by `props` after push updates, and unhandled `asyncio.TimeoutError`).