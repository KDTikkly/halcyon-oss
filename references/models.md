# 配置便宜模型（可选）

不配置也能用：`look` 和 `do` 由 Antigravity 自己的模型决定步骤。配置后 `run` 更快、更省。

## Antigravity 轻量模型（免 Ollama / 免额外密钥）

`antigravity` 分支移除了本地 Ollama / `llama-server` / GGUF，提供两条零本地大模型、零额外 API Key 的轻量路径：

- **会话内 `alcedra-pilot` 子代理**：使用 Antigravity 内置轻量模型（推荐 `Gemini Helium (Low)` / `Hydrogen (Low)` / `flash_lite`）驱动 `ALCEDRA_look` 与 `ALCEDRA_do`，支持 v5.2.0 确定性验证计划与 `guide: true` 只读预览。
- **CLI / MCP `--tier agy`**：通过 `scripts/agy_model.py` 调用本地 `agy` CLI（默认 `gemini-helium-low`、`effort: "low"`、`--json-schema` 单轮 JSON 规划）。可在 `~/.alcedra/config.json` 中显式开启：

```json
{
  "prefer_agy": true,
  "agy": {
    "model": "gemini-helium-low",
    "effort": "low"
  }
}
```

可用低成本模型包括 `gemini-helium-low`、`gemini-4-hydrogen-low`、`gemini-helium-medium`、`gemini-4-neon-low`。详见 [antigravity-architecture.md](antigravity-architecture.md)。

## Gemini（最简单）
设置环境变量 `GEMINI_API_KEY`，重开 Antigravity 即可。默认先用 `gemini-3.1-flash-lite`，1.5 秒没有回应时同时问 `gemini-3.5-flash-lite`，谁先答用谁。

## 双 Key 智能分流与月度预算上限（v0.2.0）
可以在 `~/.alcedra/config.json`（Windows：`%USERPROFILE%\.alcedra\config.json`）里同时配置免费层 Key 与付费层 Key，并设置本地月度美元预算上限（建议不要把密钥直接写进文件，只写环境变量名 `key_env`）：

```json
{
  "free": {
    "key_env": "GEMINI_FREE_API_KEY",
    "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]
  },
  "paid": {
    "key_env": "GEMINI_API_KEY",
    "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash"]
  },
  "policy": "skydive",
  "monthly_budget_usd": 10.0,
  "paid_modes": ["watch", "play"],
  "paid_for_pictures": true,
  "hedge": false
}
```

- **智能路由规则**：
  - `run`（日常桌面操作）默认优先走 `free` 层；若未设置免费层 Key 或遇 `429` 限流/失败（冷却 60 秒），自动切到 `paid` 层。
  - `paid_modes`（默认 `["watch", "play"]`）与 `--send-picture`（当 `paid_for_pictures: true` 时）默认走 `paid` 层；可用 `--tier free` 手动指定走免费层。
  - 更新策略：默认 `require_latest: true`（检测到新版本时弹窗提示“立即更新 / 退出”，拒绝或无界面环境退出码 `4`）；设 `"auto_update": true` 可自动更新；设 `"require_latest": false` 或 `ALCEDRA_NO_UPDATE_CHECK=1` 可暂时关闭普通新版本拦截（Release `min_version` 仍生效）。
  - `hedge: false` 关闭并发竞速，避免同时请求多个模型造成多余开销；且任何情况下都不会从免费层并发竞速到付费层。
  - 运行 `run` / `watch` 时可用 `--tier auto|free|paid` 手动指定层级。
- **本地月度预算上限**：
  - 用量按月保存在 `~/.alcedra/usage.json`（只记 token 与预估美元，不存界面文字与密钥），跨月自动清零。
  - 达到 `monthly_budget_usd` 后，付费层请求会在发出前直接拦截（退出码 `2`），若已配置免费层仍可用 `--tier free` 继续免费运行。
  - 如需覆盖内置单价，可在 `config.json` 里加 `"prices": {"model-name": [input_usd_per_1m, output_usd_per_1m]}`。
- **查看额度消耗**：
  - 命令行：`alcedra.py usage`（或 `alcedra.py usage --json` 供 Antigravity 渲染对话内额度面板）。
  - Antigravity 内输入 `/alcedra` 或 `--alcedra` 即可显示当月额度消耗面板。

## 内置模型 Preset（v0.5.0）

只需写 `"preset"`（不写明文密钥，仅设置对应环境变量），即可开箱即用对接各家模型：

```json
{"preset": "deepseek"}
```

| preset | 默认地址 | 密钥环境变量 | 默认模型 | 视觉能力 |
|---|---|---|---|---|
| `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai` | `GEMINI_API_KEY` | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` | 支持 |
| `deepseek` | `https://api.deepseek.com/v1` | `DEEPSEEK_API_KEY` | `deepseek-chat` | 仅文本 |
| `minimax` | `https://api.minimax.chat/v1` | `MINIMAX_API_KEY` | `MiniMax-Text-01`, `MiniMax-M1` | 仅文本 |
| `kimi` | `https://api.moonshot.cn/v1` | `MOONSHOT_API_KEY` | `kimi-k2-0905-preview`, `moonshot-v1-8k` | 仅文本 |
| `qwen` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `DASHSCOPE_API_KEY` | `qwen-plus`, `qwen-vl-max` | 支持 |
| `openai` | `https://api.openai.com/v1` | `OPENAI_API_KEY` | `gpt-4.1-mini`, `gpt-4o-mini` | 支持 |
| `anthropic` | `https://api.anthropic.com` | `ANTHROPIC_API_KEY` | `claude-haiku-4-5`, `claude-sonnet-4-5` | 支持 |

一键生成各种 Harness 的配置模板（零明文密钥）：

```bash
alcedra.py init-config all          # 或指定 agy / antigravity / antigravity_dual / claude / codex / deepseek / minimax / kimi / qwen / openai
```

## 通用 MCP 与 REST Bridge（v0.5.0）

- **MCP stdio Server**：`alcedra.py mcp`（适合 Claude Code、Codex、Antigravity、Cursor、开源 Harness）
- **OpenAI-Compatible REST Bridge**：`alcedra.py serve --port 18421`（仅监听 `127.0.0.1`，自动生成 Bearer token 存入 `~/.alcedra/server.token`），暴露 `/health`、`/v1/tools`、`/v1/execute`、`/v1/frame`、`/v1/usage`、`/v1/steer`、`/v1/stop`、`/mcp`。
- **后台零抢鼠标（Windows）**：在 `config.json` 中设 `"background": true` 或调用时传 `--background` / `"background": true`。

## 其他服务
新建 `~/.alcedra/config.json`（Windows：`%USERPROFILE%\.alcedra\config.json`）。模型从便宜到贵排列。

```json
{"api": "openai", "base_url": "https://api.example.com/v1", "key_env": "MY_API_KEY", "models": ["cheap-model", "better-model"]}
```

- `api`：`openai`（/chat/completions）或 `anthropic`（/v1/messages）。
- `key_env`：存放密钥的环境变量名。也可以写 `key`，但密钥会留在文件里。
- `extra`：每次请求都附加的参数；`model_extra`：只给某个模型附加的参数。

## 沿用 Claude Code 的网关
地址和令牌读自 `~/.claude/settings.json` 的 `ANTHROPIC_BASE_URL` 和 `ANTHROPIC_AUTH_TOKEN`，不用再填：

```json
{"from_claude_settings": true,
 "models": ["cheapest-model", "better-model"],
 "extra": {"thinking": {"type": "disabled"}, "tool_choice": {"type": "tool", "name": "act"}}}
```

关掉“思考”很重要：实测能把每一步的时间减半。
