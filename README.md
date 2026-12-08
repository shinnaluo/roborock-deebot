# Roborock Deebot（Home Assistant 石头扫地机集成）

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

面向 Home Assistant 的石头（Roborock）扫地机器人自定义集成。domain 为 `roborock_deebot`，与 HA 内置的
`roborock` 并存不冲突；直接对接石头 App 的账号体系，不经过小米 MIoT。

2.0.0 起本项目**以 Home Assistant 官方 `roborock` 组件为基线**（Apache-2.0），改域名为
`roborock_deebot` 后叠加自己的增量，运行在 `python-roborock` 7.x 的 traits 架构上。

---

## 2.0.0：换到官方那套地基

1.3.x 建立在 `blka/homeassistant-roborock` 之上，用的是 `python-roborock` 2.61.0 的旧客户端 API
（`RoborockClientV1` / `RoborockMqttClient` / `CacheableAttribute`）。这套 API 在上游 v7 里已被整体删除，
而官方 `roborock` 集成固定在 7.26.1 —— 两份集成装在同一台 HA 上会互相降级库版本。2.0.0 的做法是
直接站在官方组件上：

| 维度 | 1.3.x（旧地基） | 2.0.0（traits 架构） |
| --- | --- | --- |
| 库版本 | `python-roborock==2.61.0`（上游已删除的 API） | `python-roborock==7.26.1` |
| 协议覆盖 | 只有 V1 | V1 / A01（Dyad、Zeo）/ B01-Q7（Q7）/ B01-Q10（Q10） |
| 设备连不上 | 全部失败 → `ConfigEntryNotReady`，整条配置项挂掉 | 逐台异步就绪，条目照常加载，设备恢复后自动出现 |
| 地图 | 自己用 Pillow 拼图，只有一张快照 | `vacuum-map-parser-roborock`，支持图层、房间、禁区、障碍物照片 |
| 实体数量 | 约 40 个 | 约 90 个（含耗材寿命、清洗/烘干、避障、洗地机、洗衣机） |
| 服务 | `send_command` 等透传 | 4 个带返回值的服务：`get_maps`、`get_vacuum_current_position`、`set_vacuum_goto_position`、`set_vacuum_zoned_cleaning` |
| 新机型 | 需要自己在 `capabilities.py` 里兜底 dock 码、水量码、机型白名单 | 上游已内置 `roborock.vacuum.a306`（P30 Pro）、`type_49_dock`、`SMART_WATER` |
| 弃用告警 | 逐条手工清 | 跟随官方组件，本身不带弃用写法 |

P30 Pro 这一代机型（`a306`、固件 02.23.52、V1 协议、`dock_type=49`）在 7.26.1 里已经是原生支持，
1.3.0 里那三处「未知码兜底」的补丁不再需要——这也是换地基最直接的收益。

## 2.0.1：把每轮请求和地图解析的开销压下来

官方基线为了「数据永远最新」，每轮刷新都会把 11 个 trait 挨个拉一遍，状态一变就重拉整张地图。
本机只有一台 P30 Pro，这些重复请求里大部分换不来新信息，2.0.1 做了三件事：

| 改动 | 之前 | 之后 |
| --- | --- | --- |
| 每轮轮询的 trait | 11 个串行请求（`status`、耗材、清洁记录 + DND、音量、童锁、指示灯、谷电、集尘/洗布模式、智能洗布） | 3 个动态 trait 每轮刷，8 个设置类 trait 每 10 分钟一轮；命令回执与 trait 推送仍即时更新 |
| 地图刷新 | 清扫中每 30 秒 + 每次状态跳变各刷一次（每次都要拉地图列表、地图图、房间表再解析 PNG） | 清扫中每 30 秒；状态跳变触发的刷新加 20 秒下限，一次清扫的连跳只刷一次 |
| 轮询间隔 | 15/30/60 秒三档 | 不变（本机走本地连接，15 秒有意义） |

设置类 trait 降频后每轮请求从 11 个降到 3 个，云端连接时大约省掉七成往返；实体不会因此变旧，
因为改设置的那条命令本身会带回新值并触发 trait 监听。

同版一起修的质量问题（都不是性能，但迟早会咬人）：

- **43 个语言文件里的 `entity.vacuum.roborock` 键**：域名改成 `roborock_deebot` 时漏改，运行时真空实体的
  状态文案（清扫中、回充、错误码、风量档位）会全部退回到原始英文键。
- **`manifest.json` 里的 `homeassistant` 键**：它不是 manifest 的合法字段，hassfest 会判失败；版本门槛只该写在 `hacs.json`。
- **旧条目迁移失败不再抛裸 `KeyError`**：1.3.x 留下的条目现在会明确提示「请删除后重新添加」。
- **单测不再需要装 Home Assistant**：`conftest.py` 直接按文件加载纯逻辑模块，CI 的 tests job 只装 pytest 也能跑；
  新增 `poll_policy` 11 项断言与 `packaging` 校验（manifest 字段、翻译键一致性、真空状态键前缀）。

## 保留的自有增量

换地基不等于放弃之前做的东西，下面这些是官方组件没有、继续保留的：

- **独立 domain**：`roborock_deebot`，与内置 `roborock` 同时安装互不影响（实体、服务、存储键都带前缀）。
- **`task_active` 二值传感器**：回答「这次清扫还没结束吧」。官方的 `in_cleaning` 只看一个字段，
  暂停、回充、去洗拖布时都会读成关；`task_active` 会把暂停、返航、洗拖布、集尘这些中间态都算作「进行中」，
  逻辑放在 `task_state.py` 里可单测。
- **中文翻译**：`translations/` 下 50 个语言文件来自 HA 官方构建，`zh-Hans` 额外补了新实体的键。
- **品牌图标**：`brand/icon.png`、`icon@2x.png`，HACS 与设备页面能正常显示。
- **单测与 CI**：`tests/` 下 `task_state`、`poll_policy`、`packaging` 三组纯逻辑测试 + GitHub Actions（ruff + pytest），改逻辑不再靠肉眼。

## 安装

需要 **Home Assistant 2026.12 或更高**（官方组件用了这一版的 API），Python 3.14 环境由 HA 自带。

1. HACS → 集成 → 右上角菜单 → 自定义存储库，填入 `https://github.com/shinnaluo/roborock-deebot`，类别选「集成」；
2. 搜索 Roborock Deebot 安装，重启 HA；
3. 设置 → 设备与服务 → 添加集成 → Roborock Deebot，用石头 App 的邮箱账号登录（国区会自动识别）。

## 从 1.3.x 升级

**需要删除旧条目再重新添加**，原因有两个：库版本跨了大代，旧条目里存的 `user_data` 结构不再匹配；
另外 1.3.x 的实体 unique_id 与官方组件的命名规则不同，留着会得到一堆「不可用」的僵尸实体。

1. 先在 HACS 里把本集成更新到 2.0.0（或直接覆盖 `custom_components/roborock_deebot`），重启；
2. 设置 → 设备与服务 → 找到原来的 Roborock Deebot 条目 → 删除；
3. 重新添加集成并登录。设备重新上线后实体与设备会自动建回来，历史统计按 entity_id 继承（同名则延续）。

## 已知限制

- **只在这一个 P30 Pro 上验证过**（并且真机验证仍在进行中）。B01/A01 的代码来自官方，未经本地实测。
- **与官方 `roborock` 集成不要同时启用**：两者的库版本不同（7.26.1 vs 官方锁定版本），会互相覆盖；
  domain 层面能共存，但库层面不能。
- 官方组件把地图做成了 `image` 实体而不是 `camera`，老自动化里引用 `camera.*` 的地方需要改。
- 洗地机（Dyad）、洗衣机（Zeo）的实体只做了编译期校验，没有设备可测。

## 与官方集成的关系

2.0.0 的代码 95% 来自 `home-assistant/core` 的 `roborock` 组件，差异只有：domain 改名、`task_active`
传感器、中文键、品牌图、CI。换句话说，**官方修好的 bug 我这边可以直接跟，不用再自己扛协议细节**。
如果你只需要官方已有的一切、且不介意 domain 叫 `roborock`，用内置集成即可；这个项目的价值在于
「官方那一套 + 一点自己的判断」，且不受 HA 内置组件发布节奏约束。

## Roadmap

- 真机验证 P30 Pro 的 `task_active`、地图图层、烘干/集尘实体，按诊断文件校准；
- 把官方组件的实体级测试搬进来（需要 `pytest-homeassistant-custom-component` 与 fixtures）；
- 上游跟版：官方每次升级 `python-roborock` 时同步一次，不再自己写协议兼容层。

## 致谢与许可

- 基线代码来自 Home Assistant 官方 `roborock` 集成，© Home Assistant 项目贡献者，Apache License 2.0，
  许可见 [`LICENSE-APACHE`](LICENSE-APACHE)。
- 1.x 阶段的基座来自 `blka/homeassistant-roborock`（MIT），历史与思路保留在 git log 与 1.3.x 分支上。
- 协议实现来自 [`Python-roborock/python-roborock`](https://github.com/Python-roborock/python-roborock)。
- 本项目自身的新增代码以 MIT 许可发布，见 [`LICENSE`](LICENSE)。