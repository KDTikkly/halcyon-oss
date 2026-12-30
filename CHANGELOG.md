# Changelog

## v0.3.1 (2026-12-30)

### Added
- **强制更新弹窗与退出码 `4`**：默认启用 `require_latest: true`，检测到 `KDTikkly/halcyon-oss` GitHub Releases 有新版本时弹出系统置顶对话框（Windows `MessageBoxW` / macOS `osascript`）供用户点击「立即更新」或「退出」；拒绝、关闭或无界面环境下自动以退出码 `4`（`UPDATE_REQUIRED`）停止运行。
- **`SKILL.md` 对话内更新卡片规范**：当命令返回退出码 `4` 时，在对话内渲染紧凑更新卡片引导用户更新。
- 支持 `"require_latest": false` 开发者暂缓普通版本拦截（仍受 `min_version` 约束），并扩展 `tests/test_game.py` 覆盖弹窗同意/拒绝/暂缓分支。

## v0.3.0 (2026-12-30)

### Added
- **游戏模式（`play`）**：
  - Windows 助手 [HalcyonWin.cs](scripts/win/HalcyonWin.cs) 新增快速抓屏 `frame`（前景优先 `CopyFromScreen` 并叠加 `0..1000` 坐标网格）、`click_xy`、`drag`（平滑插值拖拽）、`move`、`move_rel`（相对鼠标移动）、`hold`（硬件扫描码 `KEYEVENTF_SCANCODE` 持续按键，异常自动释放）及可选 `key.scan`。
  - 支持扫描用户与公共桌面 `.lnk` 快捷方式以启动未写入 `App Paths` 的启动器与游戏。
  - `scripts/halcyon.py` 新增 `Player` 循环、`GAME_SYSTEM`/`GAME_TOOL` 与 `play` 子命令，默认纳入 `paid_modes`（支持 `--tier free` 免费测试）；严格保留反作弊 `Fair()` 拦截与聊天/设置/只读保护。
- **检查更新与可选强制/自动更新（`update`）**：
  - 新增 `halcyon.py update [--check] [--force]`，从 `KDTikkly/halcyon-oss` GitHub Releases 拉取更新包原地升级技能文件（保留本地 `config.json` 与 `usage.json`）。
  - 支持每 24 小时后台版本检测、`"auto_update": true` 自动更新及 Release 说明中的 `min_version` 最低版本要求。
- **测试与 CI**：新增 `tests/test_game.py`（加入 Windows / macOS 双端 CI）与 Windows 画布小游戏 `tests/GameApp.cs`。

## v0.2.0 (2026-12-30)

### Added
- **双 Key 智能路由**：支持在 `~/.halcyon/config.json` 中同时配置 `free` 与 `paid` 层级（或直接设置 `GEMINI_FREE_API_KEY` + `GEMINI_API_KEY` 自动分流），并新增 `--tier auto|free|paid` 参数；日常 `run` 优先免费层、遇 `429`/失败自动切换付费层（冷却 60 秒），`watch` 与 `--send-picture` 默认走付费层，支持 `hedge: false` 关闭并发竞速且禁止从免费层跨层竞速到付费层。
- **本地月度美元预算上限**：支持 `monthly_budget_usd` 与自定义 `prices`，按月原子写入 `~/.halcyon/usage.json`（只保存 token 与预估美元，不保存界面文字或密钥，跨月自动清零），超额时在发请求前拦截付费调用（退出码 `2`）。
- **额度查询与对话内面板**：新增 `halcyon.py usage [--json]` 子命令、`--version` 标志，并更新 `SKILL.md` 以支持 `/halcyon` / `--halcyon` 内联额度消耗面板。
- **路由单元测试与 CI**：新增 `tests/test_routing.py` 并加入 GitHub Actions Windows / macOS 测试流程。
- **`.gitignore`**：忽略 Python 缓存、本地 `config.json` / `usage.json` / 运行态文件及构建产物。

### Changed
- 清理 `scripts/halcyon.py` 与 `tests/test_rules.py` 中的具体商业/业务词，统一替换为通用风控与后台菜单示例。
- 更新 `README.md` 与 `references/models.md`，补充双 Key 路由、预算上限与 Windows 实测记录。
