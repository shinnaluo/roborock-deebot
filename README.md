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
| `kaattz/roborock_plus` | 活跃（0.12.x） | 基于官方内置集成演化，工程质量很高，但重心是电动门协同这类专属场景，且锁定 `python-roborock` 7.x |

结论：**功能面以 humbertogontijo 版为最佳，但要能用、能长期跑，必须在它的补丁分支上继续往前走** ——
这就是 `roborock-deebot` 的起点（fork 自 `blka/homeassistant-roborock`，保留完整历史与 MIT 许可）。

## 1.3.2：本地连不上就自动走云端

之前版本默认「只走本地」：局域网广播发现（UDP 58866）→ 连设备 58867 取状态。只要有一环不通
（Docker 非 host 网络、VLAN/访客网络、防火墙、机器人刚换过 WiFi、新固件不再应答本地端口），
所有设备都会被判定为不可达，整条配置项报 `There are no devices that can currently be reached.`，
而且报错里看不出是哪一步断的。

1.3.2 改成三级兜底：

1. 先按原来的本地方式连；
2. 取不到 IP（`get_networking` 失败）就直接用云 MQTT，不再当场认输；
3. 本地连上了但刷新失败，自动用同一个云客户端重建 coordinator 再试一次，日志里会写明
   `Local connection to ... failed (...); retrying through the cloud`。

只要云端这次通了，配置项就能正常加载、实体照常出，不用你再手动去选项里改。想固定走云端，
在集成选项里勾选「使用云端模式」，下次启动就不会再浪费几秒等本地超时。

另外两处也顺手改了：

- 全部失败时，报错信息会带上**每台设备的失败原因**，例如
  `No Roborock device could be reached, locally or through the cloud (xxx: ...)`，直接指明是超时还是拒绝连接。
- 账号里出现产品库没有的 `product_id` 时不再抛 `StopIteration` 把整个配置项搞崩，只记一条警告、
  设备照常创建（能力判断已不依赖型号字符串）。

## 1.3.0：适配 P30 Pro 这一代新机型

石头 P30 Pro 的内部型号是 `roborock.vacuum.a306`，固件 `02.23.52`，**走的仍是 V1 协议**（不是 Q10 之后的
B01，也不是 A01 那一支），所以 2.x 客户端本身就能连。真正卡住的是三处「按型号写死」的旧逻辑：

1. **机型白名单**：`a306` 不在 `MODELS_VACUUM_WITH_MOP` 里，二值传感器会被整段跳过。
2. **基站动作按钮**：P30 Pro 的自动上下水基站上报 `dock_type=49`，而 2.61 的枚举只到 18，
   未知值会被折成 `unknown`，于是「清洗拖布 / 集尘」两个按钮消失。
3. **水量档位**：智能水量上报 `water_box_mode=210`，库里没有这个值，会回落成 `off`（显示成「关闭」）。

1.3.0 的做法是**不再靠型号字符串猜能力**，改为看设备自己上报了什么：

- `capabilities.py`：集中定义「基站能做什么」（洗拖布 / 集尘 / 烘干）与「有没有拖布硬件」，
  型号表只作为兜底。新增机型不用再改代码。
- 未知 `dock_type`（含 49）按「该代基站全功能」处理，按钮与烘干开关正常出现，而不是静悄悄消失。
- 拖布传感器改为看 `water_box_status` / `water_box_carriage_status` 是否上报，未知机型一样有实体。
- 诊断下载新增 `capabilities` 段（dock_type、water_box_mode、有无拖布、基站能力），
  以后适配新机型只需一份诊断文件，不用猜。

顺带补了四个日常会用到的实体：**集尘模式**（智能/轻/均衡/最大）、**当前地图**（多楼层切换）、
**拖布烘干**（手动开关）、**机身灯光**。

## 与上游的差异（1.2.0）

**架构：domain 改为 `roborock_deebot`，可与官方集成并存**

上游使用的 domain 是 `roborock`，与 HA 内置的官方石头集成同名，装上去会互相顶掉，两边都别想正常用。
1.2.0 把 domain（连同目录、日志器、服务名前缀）改为 `roborock_deebot`：

- 官方 `roborock` 集成与本集成**可以同时安装**，官方管新机型，本集成管需要额外能力的设备。
- 服务名随之变化：`roborock.vacuum_clean_segment_by_name` → `roborock_deebot.vacuum_clean_segment_by_name`。
- 实体 ID 不受影响（`vacuum.xxx` 前缀由平台决定，与集成 domain 无关）。
- 若你从 1.1.0 装过：先删除旧集成，再按新域名添加一次（配置条目不会自动迁移）。

**认证：token 失效走 reauth，不再删库重建**

上游的 `async_step_reauth` 会把整个 config entry **删掉**再重新引导一遍，等于每次令牌过期都要重配、
实体全丢。现在改为标准做法：保留 entry，只输入一次密码刷新 `user_data` 与 `base_url`，然后自动重载。
云端返回 `RoborockInvalidCredentials`（token 失效）时，setup 直接抛 `ConfigEntryAuthFailed`，
HA 会自动弹出「重新认证」提示，而不是拿着过期缓存继续跑。

**依赖与兼容性**

- `python-roborock` 2.12.1 → **2.61.0**（2.x 最终版），修掉 “Attempting to create a future with an existing id”
  与 4 秒超时后设备掉线的问题，并兼容新版 HA 的 asyncio 行为。
- 跟随新版库调整导入：设备发现协议 `RoborockProtocol` 已从 `roborock.protocol` 迁到 `roborock.broadcast_protocol`（保留旧版回退）。
- 移除未在 `manifest.json` 声明的第三方 `python-slugify` 依赖，统一改用 `homeassistant.util.slugify`，避免安装时缺包。

**新能力（借鉴同类集成）**

- **`任务进行中` 二值传感器**（`binary_sensor.<机器人>_task_active`）：`vacuum.state` 分不清「暂停/中途回充」
  和「已经干完了」，这个传感器补上这层语义——暂停、回充、回程都算 `on`，真正结束才 `off`。
  自动化的触发条件应该用它，而不是 `vacuum.state`。语义参考 `kaattz/roborock_plus`。
- **诊断下载**（设置 → 设备与服务 → 集成 → 下载诊断信息）：输出设备 props、房间映射、地图列表与刷新状态，账号/密码/令牌自动脱敏。参照官方 core 集成的 diagnostics 实现。
- **简体中文翻译**：全部实体名、运行状态、故障码、风扇/水量档位、配置与选项流程中文化。
- **基站动作按钮**：`清洗拖布`、`集尘`，按 `dock_type` 自动判断是否创建（无基站/不支持该动作的机型不会出现空按钮）。思路来自 `ha-ecovacs-deebot` 的基站动作按钮。
- **按房间名清扫服务** `roborock_deebot.vacuum_clean_segment_by_name`：直接用 App 里的房间名（如 `客厅`、`厨房`）下发选区清扫，无需记 segment id。
- **刷新间隔可配置**：通用设置里 10–600 秒可选，默认 30 秒。
- **集成图标**：`brand/` 目录自带图标，HA 设置页与 HACS 里显示石头 logo。

**修复的 Bug**

- 设备不可达时，原代码把 `devices[device_id]` 置为 `None`，之后各平台初始化会 `TypeError` 崩溃 → 改为移除该设备并记录日志。
- 推送更新（MQTT 回调）后 `coordinator.data` 被错误地赋成 `props`，导致所有读取 `coordinator.data.props` 的实体报错 → 恢复为 `RoborockHassDeviceInfo`。
- 云端/本地超时只捕获 `RoborockException`，`asyncio.TimeoutError` 会变成未处理异常 → 统一转成 `UpdateFailed`，实体正常变为不可用。
- `base_url` 在 python-roborock 2.x 是 async property，旧代码直接把它塞进 config entry，存进去的是 coroutine 对象（不可序列化）→ 改为 `await` 后再存。
- 多台设备时，只要有一台不是带拖布机型，二值传感器平台会直接 `return`，导致其余设备的实体全部不创建 → 改为 `continue`。

## 支持的实体

| 类型 | 内容 |
| --- | --- |
| vacuum | 启动 / 暂停 / 停止 / 回充 / 定点清扫 / 定位 / 风扇档位 / 状态 / 电量 |
| camera | 实时地图（房间、路径、禁区、障碍物、拖布路径等图层） |
| sensor | 电量、当前/上次/累计清扫时长与面积、清扫次数、集尘次数、耗材剩余、当前房间、当前地图、清扫进度、基站状态、拖布烘干剩余时间、故障码 |
| binary_sensor | 任务进行中、拖布已安装、水箱已安装、缺水 |
| select | 清扫路线（快速/标准/深度）、拖布水量、集尘模式（智能/轻/均衡/最大）、当前地图（多楼层） |
| number | 音量 |
| switch | 童锁、状态指示灯、机身灯光、勿扰、谷电充电、拖布烘干 |
| time | 勿扰起止、谷电充电起止 |
| button | 重置主刷/边刷/滤网/传感器寿命、清洗拖布、集尘 |

## 安装

1. HACS → 集成 → 右上角菜单 → 自定义存储库，添加 `https://github.com/shinnaluo/roborock-deebot`，类别选「集成」。
2. 搜索 `Roborock Deebot` 安装，重启 Home Assistant。
3. 设置 → 设备与服务 → 添加集成 → 搜索 `Roborock Deebot`（domain 为 `roborock_deebot`，与官方 `Roborock` 集成互不冲突）。
4. 输入石头 App 的邮箱，选择验证码或密码登录。

网络要求（本地模式）：HA 能收到 58866 端口的设备广播，并能访问设备的 58867 端口；不满足时在选项里打开「使用云端模式」。

## 服务示例

```yaml
service: roborock_deebot.vacuum_clean_segment_by_name
target:
  entity_id: vacuum.roborock_s7
data:
  rooms:
    - 客厅
    - 厨房
  repeats: 2
```

其他可用服务：`vacuum_clean_segment`、`vacuum_clean_zone`、`vacuum_goto`、`vacuum_load_multi_map`、
`vacuum_remote_control_start/stop/move/move_step`，全部挂在 `roborock_deebot.` 前缀下。

## 与官方内置集成的关系

Home Assistant 内置的 `roborock` 集成由原班维护者继续开发，日常使用优先推荐它。本项目面向需要
自定义组件形态的场景：更细的地图图层配置、额外的选区/遥控服务、按房间名清扫、`task_active` 语义、
可调刷新间隔，以及愿意自己改代码的用户。两者 domain 不同，可以同时安装。

## 开发与测试

```bash
python -m pip install -r requirements-dev.txt
```

只需一个装了 `homeassistant` 与 `python-roborock` 的环境即可跑纯逻辑测试（不需要完整 HA 测试桩）：

```bash
pytest tests/test_task_state.py tests/test_room_names.py
```

`task_state.py` 与 `room_names.py` 刻意不依赖设备对象，规则（暂停算不算任务、房间名写错怎么办）
都在这里集中定义并被单测覆盖——这两块出错的代价是自动化误触发，光靠读日志发现不了。

## Roadmap

- **B01 / A01 协议通道**：Q10 之后的部分机型和 A01 那一支（洗地机、洗衣机）走的是另一套客户端，
  本集成目前只覆盖 V1；要做需要把 coordinator 按机型分流，工作量明显大于补实体。
- 跟随 `python-roborock` 7.x/最新主线重构客户端层（当前锁定 2.x 末版以保持稳定）。
- 智能水量（`water_box_mode=210`）的显示名：库里没有这个档位，目前只能显示为关闭，等上游补映射。
- 地图相机支持按房间着色与自定义图层开关的前端化配置。
- 繁体中文（zh-Hant）翻译。
- 暂停后恢复原任务的命令细分（`app_resume` 与分类型 resume 的兜底顺序，参考 `roborock_plus`）。

## 致谢

- [humbertogontijo](https://github.com/humbertogontijo) —— 原始集成与 `python-roborock`
- [blka](https://github.com/blka) —— 兼容性补丁分支
- [xiamy-summer/ha-ecovacs-deebot](https://github.com/xiamy-summer/ha-ecovacs-deebot) —— 基站按钮与中文翻译的参考
- [kaattz/roborock_plus](https://github.com/kaattz/roborock_plus) —— `task_active` 语义与「domain 避让官方集成」的做法
- [rovo89](https://gist.github.com/rovo89/dff47ed19fca0dfdda77503e66c2b7c7)、[PiotrMachowski](https://github.com/PiotrMachowski/Home-Assistant-custom-components-Xiaomi-Cloud-Map-Extractor) —— 协议与地图解析

## License

MIT，与原项目一致。

---

## English summary

A maintained fork of `humbertogontijo/homeassistant-roborock` for Roborock vacuums in Home Assistant.
Compared with upstream it ships: the domain is renamed to `roborock_deebot` so it can coexist with the
built-in `roborock` integration, a proper re-authentication flow that keeps the config entry (upstream
deleted it), `python-roborock` 2.61.0 (fixes future-id collisions and 4 s timeouts), a `task_active`
binary sensor that tells a paused/recharging robot apart from a finished one, diagnostics support with
redacted credentials, Simplified Chinese translations, dock action buttons (wash mop / empty dustbin,
gated by `dock_type`), a `vacuum_clean_segment_by_name` service that cleans rooms by the names used in
the Roborock app, a configurable polling interval (10–600 s), unit tests for the logic that automation
conditions depend on, and fixes for the long-standing bugs (unreachable devices crashing platform setup,
`coordinator.data` being replaced by `props` after push updates, unhandled `asyncio.TimeoutError`,
a coroutine being stored as `base_url`, and non-mop models aborting binary sensor setup for everyone).