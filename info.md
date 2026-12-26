# Roborock Deebot

石头（Roborock）扫地机器人的 Home Assistant 自定义集成，domain `roborock_deebot`，与内置 `roborock` 并存不冲突。

2.0.0 起以 **Home Assistant 官方 `roborock` 组件为基线**（Apache-2.0），运行在 `python-roborock` 7.26.1 的
traits 架构上，因此自带：

- 协议全覆盖：V1 / A01（Dyad 洗地机、Zeo 洗衣机）/ B01-Q7 / B01-Q10
- 逐台异步就绪：某台设备暂时连不上，配置项照常加载，设备恢复后自动出现（不再整条报错）
- 地图用 `vacuum-map-parser-roborock` 渲染，支持图层、房间、禁区、障碍物照片
- 约 90 个实体：耗材寿命、清洗/烘干、集尘、避障、洗地机与洗衣机
- 4 个服务：`get_maps`、`get_vacuum_current_position` 带返回值，`set_vacuum_goto_position`、`set_vacuum_zoned_cleaning` 是动作
- 新机型免改代码：P30 Pro（`roborock.vacuum.a306`）、`type_49_dock`、智能水量都在库里

在官方组件之上保留的自有增量：

- `task_active` 二值传感器：暂停、中途回充、返航、洗拖布都算「任务进行中」，真正结束才变 off
- 独立 domain `roborock_deebot`：实体、服务、存储键全部带前缀
- 简体中文翻译（50 个语言文件来自官方构建，新实体键补齐中文）
- 品牌图标、ruff + pytest 的 CI
- 2.0.1 起轮询分组降频：设置类 trait 每 10 分钟一轮、地图刷新有下限，每轮请求从 11 个降到 3 个
- 2.0.2 起：拖地状态（6301–6310）与 `task_active` 补全、修掉真空平台的语法错误、许可证统一为 Apache-2.0、CI 已启用
- 2.0.3 起：状态传感器 options 与取值同源、分区清扫 `repeats` 不再少一遍、`in_cleaning`/dock error 的 `unknown` 不再误判、
  服务选择器指向本 domain、`hacs.json` 声明 zip 资产，单测从 134 涨到 206

**需要 HA 2026.12 或更高。** 从 1.3.x 升级需删除旧条目后重新添加（库版本跨大代，`user_data` 结构不兼容）。