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
而官方 `roborock` 集成固定在 7.26.1 —— 2.0.0 的做法是直接站在官方组件上，本仓
`manifest.json` 声明 `python-roborock>=7.26.1`、`vacuum-map-parser-roborock>=0.1.5`（2.0.2 从 `==` 改成
`>=`），与内置组件锁的 `==7.26.1` 求交仍是 7.26.1，因此可以和内置集成同时安装。

| 维度 | 1.3.x（旧地基） | 2.0.0（traits 架构） |
| --- | --- | --- |
| 库版本 | `python-roborock==2.61.0`（上游已删除的 API） | `python-roborock>=7.26.1`（与官方同版起步） |
| 协议覆盖 | 只有 V1 | V1 / A01（Dyad、Zeo）/ B01-Q7（Q7）/ B01-Q10（Q10） |
| 设备连不上 | 全部失败 → `ConfigEntryNotReady`，整条配置项挂掉 | 逐台异步就绪，条目照常加载，设备恢复后自动出现 |
| 地图 | 自己用 Pillow 拼图，只有一张快照 | `vacuum-map-parser-roborock`，支持图层、房间、禁区、障碍物照片 |
| 实体数量 | 约 40 个 | 约 90 个（含耗材寿命、清洗/烘干、避障、洗地机、洗衣机） |
| 服务 | `send_command` 等透传 | 4 个服务：`get_maps`、`get_vacuum_current_position` 带返回值，`set_vacuum_goto_position`、`set_vacuum_zoned_cleaning` 是动作 |
| 新机型 | 需要自己在 `capabilities.py` 里兜底 dock 码、水量码、机型白名单 | 上游已内置 `roborock.vacuum.a306`（P30 Pro）、`type_49_dock`、`SMART_WATER` |
| 弃用告警 | 逐条手工清 | 跟随官方组件：被「Mop drying」开关取代的 `mop_drying` 二值传感器会发 HA「修复」提示，标注 `2027.3.0` 移除（`util.py` 的 `DEPRECATED_REMOVAL_VERSION`），用户禁用该实体且没有自动化引用后才真正删 |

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
- **单测不再需要装 Home Assistant**：`conftest.py` 直接按文件加载纯逻辑模块，CI 的 tests job 只装 pytest + pyyaml（`services.yaml` 校验要用）也能跑；
  新增 `poll_policy` 10 项断言与 `packaging` 校验（manifest 字段、翻译键一致性、真空状态键前缀）。

## 2.0.2：修掉审计出来的问题

2.0.1 之后对着官方组件做了一次逐行审计，发现的问题按严重程度修完：

| 级别 | 问题 | 处理 |
| --- | --- | --- |
| 致命 | `vacuum.py` 里 `except TypeError, ValueError, OverflowError:` 是 Python 2 写法，整个文件无法编译，真空平台加载不起来 | 改成括号元组；这类错误本地 `py_compile` 已加入检查 |
| 功能 | 状态表只覆盖 23/43 个状态码，6301–6310 的拖地状态、`washing_the_mop_2`、`patrol`、`locked` 等全部没有映射，拖地时 `vacuum.state` 显示 unknown | 状态表迁到 `activity.py`（纯数据，可单测），覆盖除 `unknown` 外的 42 个状态码 |
| 功能 | `task_active` 同样漏掉整组拖地状态与 `docking`，一次拖地全程读成「无任务」 | 补齐 13 个中间态，并把裸值 `4` 也按进行中处理（协议里 4 表示建图，但库 7.26.1 没有这个成员、会折成 `unknown`，所以 4 只是给未过枚举的裸 int 留的防御项） |
| 功能 | `status` 诊断传感器用 `display_name`（`washing_the_mop_2` 被折成 `washing_the_mop`），与 `options` 不一致；翻译表里 8 个死键、13 个缺键 | 改用枚举名，翻译表与枚举对齐（含 6301–6310） |
| 体验 | 地图实体 `unique_id` 用地图名，App 里改一次名就多一个实体 | 改用 map flag，并在建实体前把旧 id 迁移过去 |
| 体验 | 每条命令都 `async_refresh()`，连发三条命令 = 三轮全量轮询 | 换成防抖的 `async_request_refresh()` |
| 中文 | `zh-Hans` 缺 16 个实体名（集尘、洗布、烘干、耗材寿命、地图、清洁次数等） | 全部补齐，中文界面不再中英混排 |
| 元数据 | 根 `LICENSE` 是 GPL-3.0，`LICENSE-APACHE` 是 Apache-2.0，README 与 `package.yaml` 说 MIT | 统一为 **Apache-2.0**（与上游同许可），删掉重复的 `LICENSE-APACHE` |
| 元数据 | 上游残留的 `package.yaml`、`project.inlang.json`（只列 12 种语言） | 删除 |
| 元数据 | `requirements-dev.txt` 装了 `pytest-homeassistant-custom-component`，现有测试并不用 | 移除 |
| 元数据 | manifest 缺 `connectivity`；requirements 用 `==` 锁死 HA 已依赖的包，hassfest 直接判失败 | 补上 `cloud` / `network`；requirements 改成 `>=7.26.1` / `>=0.1.5` |
| CI | 分支从未跑过 CI，三个 Release 都没有 zip 产物；`release.yml` 会把 tag 名原样写进 version | 已启用 Actions；工作流去掉 `v` 前缀并校验 semver，失败即报错 |
| 文档 | README 写「与官方库版本不同会互相覆盖」，实际两边都是 7.26.1 | 改正为「今天同版可共存，等官方升级库才会冲突」 |

## 2.0.3：一轮夜间的逐项对账（枚举、取值域、服务选择器）

2.0.2 发出去之后，对着 `python-roborock` 7.26.1 的源码把每个「本仓填的值」和「库真正接受的域」逐条对了一遍，
又清掉一批只在特定状态码 / 特定档位才触发的坑：

| 级别 | 问题 | 处理 |
| --- | --- | --- |
| 致命 | `sensor.status` 的 `options` 取 `RoborockStateCode.keys()`（42），而取值报的是 43 个枚举名 —— `washing_the_mop_2`(25) 与 `washing_the_mop`(23) 共用 display_name 被折叠。HA 对「值不在 options 里」直接抛 ValueError，P30 Pro 每次中途回洗都必然撞 | `options` 改用 `activity.STATE_NAMES`（43 个枚举名），与取值同源 |
| 功能 | `repeats` 原样塞进 `app_zoned_clean`：HA 服务的 `repeats` 是**额外遍数**，协议第 5 参数是**总遍数** | 改成 `repeats + 1`，与同一个文件里 Q7 分支的 `clean_count` 口径一致 |
| 功能 | `binary_sensor.in_cleaning` 直接返回 `RoborockInCleaning`，`unknown = -1` 是 truthy，库判不出时传感器亮「运行中」 | 加 `task_state.in_cleaning_is_active()`：`None` 仍为未知，`0` 与 `-1` 都是关 |
| 功能 | `resolve_dock_error` 按钮把 `unknown(-1)` 当成「有错误要解」，真给机器下发 `RESOLVE_ERROR` + `error_code=-1` | 加 `task_state.dock_error_is_resolvable()`，只接受 `ok(0)` 以外的真实错误码 |
| 功能 | 拖地强度选择器（实体键 `water_box_mode`，界面名与 entity_id 走 `mop_intensity`）的 `options` 用了成员名，而取值与命令反查的都是 display_name，水滑 8 档里 4 档名字不同 → 显示空、选这几档报 KeyError | `options` 改用 display_name（对 P30 Pro 零变化） |
| 功能 | A01 洗地机的错误传感器：`DyadError` 18 个成员只有 17 个 `keys()`（`20007`/`20008` 共用），库上报 `20008` 时抛 ValueError | 取值改用 `DYAD_ERROR_NAMES`（18 个成员名） |
| 功能 | `manifest.json` 少了 `dhcp` 匹配，`config_flow` 里的 `async_step_dhcp` 成了死代码，路由器发现不到设备 | 补回 `249E7D*`、`B04A39*`、`roborock-*` 三条 |
| 体验 | `services.yaml` 四处的 `integration: roborock` 没跟着域名改，HA 用它过滤服务实体选择器 → UI 与自动化里选不到本集成的实体 | 统一改成 `roborock_deebot` |
| 中文 | 2.0.2 换状态名列表时把 8 个 Q10 状态名（`sweeping`、`mopping`、`relocating`、`saving_map` 等）当死键删了，Q10 的状态传感器退回英文键 | 50 个语言文件按 `git show` 原文回填，`zh-Hans` 补 8 条、`zh-Hant` 补 8 + 13 条 |
| 中文 | `zh-Hans` 比 `en` 少 91 个键；`mop_intensity` 的水滑档位缺 `gentle`；`already_configured` 的 abort 无文案；若干半角引号与空格错位 | 全部补齐并加守卫测试 |
| 发布 | `hacs.json` 没声明 `zip_release` / `filename`，HACS 会去下载仓库归档，Release 里的 zip 等于白做 | 补上两项，并加测试从 `release.yml` 反查资产名 |
| 测试 | 上述每条都只靠肉眼确认 | 各加一条守卫测试（含 AST 级别校验「传感器确实接了净化函数」），单测从 134 涨到 206 |

## 保留的自有增量

换地基不等于放弃之前做的东西，下面这些是官方组件没有、继续保留的：

- **独立 domain**：`roborock_deebot`，与内置 `roborock` 同时安装互不影响（实体、服务、存储键都带前缀）。
- **`task_active` 二值传感器**：回答「这次清扫还没结束吧」。官方的 `in_cleaning` 只看一个字段，
  暂停、回充、去洗拖布时都会读成关；`task_active` 会把暂停、返航、洗拖布、集尘这些中间态都算作「进行中」，
  逻辑放在 `task_state.py` 里可单测。
- **中文翻译**：`translations/` 下 50 个语言文件来自 HA 官方构建，`zh-Hans` 额外补了新实体的键。
- **品牌图标**：`custom_components/roborock_deebot/brand/` 下的 `icon.png` 与 `icon@2x.png`（仓库根没有 `brand/` 目录），HACS 与设备页面能正常显示。
- **单测与 CI**：`tests/` 下 `activity`、`task_state`、`poll_policy`、`packaging`、`select_options`、`segment_ids` 六组纯逻辑测试 + GitHub Actions（ruff + pytest），改逻辑不再靠肉眼。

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

- **尚未在真机上跑过**：功能按 `python-roborock` 7.26.1 的库行为与协议码表实现，P30 Pro（`a306`）只是目标机型；B01/A01 的代码来自官方，同样没有设备可测。装机后按诊断文件逐项校准。
- **与官方 `roborock` 集成可以共存**：两边用的是同一套库、同一版本（manifest 写 `>=7.26.1`，
  当前都解析到 `7.26.1`；这里不写死 `==` 是为了不跟内置组件抢同一个包的具体版本），
  今天装在同一台 HA 上互不影响。官方将来升级库时本项目跟着走；README 旧版本里「库版本不同会互相覆盖」的说法是错的。
- 官方组件把地图做成了 `image` 实体而不是 `camera`，老自动化里引用 `camera.*` 的地方需要改。
- 洗地机（Dyad）、洗衣机（Zeo）的实体只做了编译期校验，没有设备可测。
- `.devcontainer` 用的 `ghcr.io/ludeeus/devcontainer/integration:stable` 镜像里的 HA 版本可能低于
  2026.12，本集成在该容器里会加载失败；开发时请用 2026.12 以上的环境。

## 与官方集成的关系

2.0.0 的代码 95% 来自 `home-assistant/core` 的 `roborock` 组件，当时差异只有：domain 改名、`task_active`
传感器、中文键、品牌图、CI；2.0.1 之后又叠了轮询降频、把「设备当前报出的档位」并进可选列表、
段位 ID 严格校验这三处，都拆成了不带 Home Assistant 依赖的纯逻辑模块（见上方「保留的自有增量」）。
换句话说，**官方修好的 bug 我这边可以直接跟，不用再自己扛协议细节**。
如果你只需要官方已有的一切、且不介意 domain 叫 `roborock`，用内置集成即可；这个项目的价值在于
「官方那一套 + 一点自己的判断」，且不受 HA 内置组件发布节奏约束。

## Roadmap

- 真机验证 P30 Pro 的 `task_active`、地图图层、烘干/集尘实体，按诊断文件校准；拖地状态表已按 43 个
  状态码补全，但真机上的实际上报仍需装机后核对；
- 把官方组件的实体级测试搬进来（需要单独安装 `pytest-homeassistant-custom-component` 与 fixtures，
  默认的开发依赖里不再强制它）；
- 上游跟版：官方每次升级 `python-roborock` 时同步一次，不再自己写协议兼容层。

## 致谢与许可

- 基线代码来自 Home Assistant 官方 `roborock` 集成，© Home Assistant 项目贡献者，Apache License 2.0。
- 1.x 阶段的基座来自 `blka/homeassistant-roborock`（MIT），历史与思路保留在 git log 与 1.3.x 分支上。
- 协议实现来自 [`Python-roborock/python-roborock`](https://github.com/Python-roborock/python-roborock)。
- 本仓库整体（上游基线 + 本项目新增代码）统一以 Apache License 2.0 发布，见 [`LICENSE`](LICENSE)；
  上游署名见 [`NOTICE`](NOTICE)。