# Roborock Deebot

石头（Roborock）扫地机器人的 Home Assistant 自定义集成，本地优先、云端兜底，不经过小米 MIoT。

基于 `humbertogontijo/homeassistant-roborock` 的维护分支，已升级到 `python-roborock` 2.61.0 并补齐：

- 简体中文翻译（实体、状态、故障码、配置流程）
- 诊断信息下载（账号字段自动脱敏）
- 基站动作按钮：清洗拖布、集尘（按机型自动出现）
- 按房间名清扫服务 `roborock.vacuum_clean_segment_by_name`
- 可调刷新间隔（10–600 秒）
- 修复：设备不可达导致平台初始化崩溃、推送更新后实体报错、超时未捕获

安装：HACS → 自定义存储库 → 添加本仓库 URL（类别：集成）→ 搜索 `Roborock Deebot` → 重启 HA →
设置 → 设备与服务 → 添加集成 → `Roborock` → 用石头 App 邮箱登录。

完整说明见 [README](https://github.com/shinnaluo/roborock-deebot)。

## Credits

humbertogontijo（原始集成与 python-roborock）、blka（兼容补丁分支）、xiamy-summer/ha-ecovacs-deebot（基站按钮与中文翻译参考）。
MIT License.