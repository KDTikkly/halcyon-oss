# Changelog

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
