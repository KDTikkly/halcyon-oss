# 配置便宜模型（可选）

不配置也能用：`look` 和 `do` 由 Antigravity 自己的模型决定步骤。配置后 `run` 更快、更省。

## Gemini（最简单）
设置环境变量 `GEMINI_API_KEY`，重开 Antigravity 即可。默认先用 `gemini-3.1-flash-lite`，1.5 秒没有回应时同时问 `gemini-3.5-flash-lite`，谁先答用谁。

## 其他服务
新建 `~/.halcyon/config.json`（Windows：`%USERPROFILE%\.halcyon\config.json`）。模型从便宜到贵排列。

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
