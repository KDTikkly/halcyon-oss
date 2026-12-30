<p align="center">
  <img src="assets/logo.png" width="128" height="128" alt="Halcyon anime kingfisher logo" />
</p>

# Halcyon · 翠鸟

给 Google Antigravity 与任意 AI Agent Harness 用的跨平台桌面操作插件：读界面文字（及可选局部 OCR / 视觉）来操作 Mac、Windows 应用、画布小游戏和长视频。

## 安装

先下载：`git clone https://github.com/KDTikkly/halcyon-oss`，或点 Code → Download ZIP（解压后把文件夹改名为 `halcyon`）。

### 方式一：作为 Antigravity Plugin 安装（推荐，v0.5.0）

打包目录内置 `plugin.json`、`mcp_config.json`、`rules/AGENTS.md`、`skills/halcyon/SKILL.md` 与 `assets/logo.png`，一键开启技能 + MCP 工具 + 安全护栏：

macOS：

```bash
mkdir -p ~/.gemini/config/plugins && cp -R halcyon ~/.gemini/config/plugins/ && python3 ~/.gemini/config/plugins/halcyon/scripts/halcyon.py setup
```

Windows（PowerShell）：

```powershell
New-Item -ItemType Directory -Force "$HOME\.gemini\config\plugins" | Out-Null; Copy-Item -Recurse -Force halcyon "$HOME\.gemini\config\plugins\"; py -3 "$HOME\.gemini\config\plugins\halcyon\scripts\halcyon.py" setup
```

### 方式二：作为 Python 包安装（CLI / MCP / REST）

```bash
pip install .          # 或 uv tool install . / pipx install .
halcyon setup
halcyon mcp            # 启动标准 MCP stdio server
halcyon serve          # 启动 127.0.0.1 OpenAI 兼容 REST + HTTP MCP Bridge
halcyon init-config    # 生成各家模型与 Harness 的配置模板
```

### 方式三：独立技能目录（旧版兼容）

放到 `~/.gemini/config/skills/halcyon`（或项目级 `.agents/skills/halcyon`）。

然后在 Antigravity 里输入 `/halcyon 要做的事`，或直接描述任务。输入 `/halcyon` 或 `--halcyon` 可查看本月额度消耗面板（也可运行 `halcyon.py usage`）。

### 接入其他 Harness 与国产/国际大模型（v0.5.0）

- **MCP Server（零依赖）**：`halcyon.py mcp` 暴露 `halcyon_look`、`halcyon_do`、`halcyon_run`、`halcyon_play`、`halcyon_watch`、`halcyon_steer`、`halcyon_usage`、`halcyon_stop`，兼容 Claude Code、Codex、OpenAI Agents、LangGraph、CrewAI 与开源 Harness。
- **REST Bridge（零依赖）**：`halcyon.py serve --port 18421` 仅绑定本机 `127.0.0.1`，随机 Bearer token 写入 `~/.halcyon/server.token`，提供 `/v1/tools`、`/v1/execute`、`/v1/frame`、`/v1/usage`、`/v1/steer`、`/v1/stop`、`/mcp`。
- **开箱即用 Preset**：支持 `gemini`、`deepseek`、`minimax`、`kimi`、`qwen`、`openai`、`anthropic`、`ollama`，只需设 `{"preset": "deepseek"}` 与环境变量（见 `references/models.md`）。

### 插件市场上架就绪（v0.5.0）

仓库已按 [Antigravity Build Plugins](https://antigravity.google/docs/build-plugins) 规范包含 `plugin.json`（含官方 `$schema`）、`assets/logo.png`（512×512 透明底二次元翠鸟徽标）、`mcp_config.json`、`rules/AGENTS.md` 与 `skills/halcyon/SKILL.md`，可通过 `agy plugin validate --strict .` 本地校验并提交官方合作伙伴表单。

## 需要什么

| | macOS | Windows 10 / 11 |
|---|---|---|
| Python | 3.8 以上（装了命令行工具就有） | 3.8 以上，从 python.org 或应用商店安装 |
| 编译 | 有 `swiftc` 时在本机编译，否则用自带的成品 | 系统自带的 .NET Framework 编译器，不用安装 |
| 权限 | 给 Antigravity 打开“辅助功能” | 不需要；操作以管理员运行的应用时除外 |
| 识别画面（可选） | macOS 14 以上，另给“屏幕录制”权限 | 系统自带的文字识别，需要装有对应语言包 |

界面助手第一次使用时在本机编译，放在 `~/.halcyon`。卸载时删掉技能文件夹和 `~/.halcyon`。

## 测试情况

- macOS：在 macOS 26（Apple 芯片）上实际用过。
- Windows：每次提交都在 GitHub 的 Windows Server 2025 上自动编译，并在 Windows 11 个人电脑上实测了 `setup`、自绘窗口 OCR/脱敏/点击、安全拦截，以及真实 Gemini API（`gemini-3.1-flash-lite`）的计算器 `run`（3 次调用、约 5.5k tokens）和 1 分钟视频 `watch`（2 次调用、约 8.7k tokens）。
- 识别画面：macOS 上用一张真实计算器截图测过，10 个数字全部认对，用时约 0.5 秒；“±”“=”这类符号认不出，会当作没有名字的图标。截屏和点击这一段还没有在授予“屏幕录制”权限后实测；Windows 上每次提交都用一个自绘窗口实测识别、点击、图标和涂黑。
- 看长视频：macOS 上用一段自制的 40 分钟视频测过，只出现 20 秒的物体和三次变化都找到了，时间大多差 3 秒以内，有时只给出一个十几秒的范围，每个问题用时约 20–35 秒（1280×720，画面简单）。真实的长视频还没有系统测过，内容越复杂，漏看的可能越大。Windows 上已用 1 分钟测试视频通过真实 Gemini API 实测。
- Gemini 接口：已在 Windows 上使用真实 `GEMINI_API_KEY` 实测 `gemini-3.1-flash-lite` 跑通 `run` 与 `watch`。
- Antigravity：已安装到 Windows 个人技能目录并验证加载。

## 隐私和安全

- 手机号、邮箱、银行卡号、身份证号、验证码和密钥先换成 `[phone-1]` 这样的标记，再交给模型。靠格式识别，可能漏掉；姓名、住址和金额不会遮住。
- 本地不保存界面文字，只留加盐的摘要，用来核对编号。
- 识别画面在本机完成，截图不写入磁盘，也不外发。例外有两个，都要主动加参数：`--picture 文件` 存一张标注图，`--send-picture` 把标注图发给模型。识别到的个人信息会先涂黑；没识别出来的文字、照片和头像不会涂黑。
- `watch` 会把视频画面发给你配置的模型，识别到的个人信息先涂黑；人脸、姓名和没识别出来的文字不会涂黑。
- `--read-only` 只看不动；`--on "文字"` 每一步之前核对窗口标题或网址；`--allow` 每个只放行一步；`halcyon.py stop` 让正在运行的任务停下。
- 便宜模型的地址必须是 https，本机地址除外。

## 做不了什么

- 微信和企业微信（会封号），没有放行参数。
- 听视频里的声音；没有字幕时只看画面。
- **默认虚拟外设 + 放宽停止热键 + 实时额度看板（v0.5.1）**：Windows 上 `play` 默认走 `input_mode: "virtual"`（`PostMessage` 虚拟鼠标/键）且支持可选 `--gamepad`（ViGEmBus + `vgamepad` 虚拟 Xbox 360 手柄，`pad_btn` / `pad_stick` / `pad_trigger`，强制保留 `Fair()` 反作弊校验），绝不接管物理光标；默认停止策略改为 **`stop_policy: "hotkey"`**（仅 `Ctrl+Shift+F12` / `Pause` / `halcyon stop` 中断，不再因日常动鼠标或游戏内 `Esc` 误停）；新增 `halcyon.py dashboard` 一键开启 `http://127.0.0.1:18429/` 实时看板。
- **后台零抢鼠标模式（v0.5.0，Windows `--background`）**：对 Win32/WPF/Canvas 等支持消息驱动的窗口优先走 `PostMessage`（`WM_MOUSEMOVE` / `WM_LBUTTONDOWN` / `WM_LBUTTONUP` / `WM_KEYDOWN` / `WM_KEYUP`），完全不移动物理鼠标指针也不抢前台焦点；抓帧走 `PrintWindow`。若连续 2 轮画面变化 `< 0.5`，自动提示切换 `--gamepad` 或 `--input physical`。
- **游戏模式与 Skydive 策略（v0.4.0，`play` / `steer`）**：对齐 Skydive 实时视觉协作策略——支持 **User Wins** 即时让权（移动鼠标/按 `Esc` 立刻释放按键并退出，退出码 `8`）、上一帧/当前帧双帧对比、青色操作轨迹标记、坐标日志与低变化自动纠偏、`halcyon.py steer` 实时改向，以及默认 `"policy": "skydive"` 动作级拦截（可切 `"strict"`）。反作弊游戏（EasyAntiCheat、BattlEye、HoYoKProtect、ACE、Vanguard 等）与微信仍保持硬拦截不发任何输入。
- **强制更新弹窗与自动更新（v0.3.1，`update`）**：默认开启 `require_latest: true`，运行发现 GitHub Releases 有新版本时会弹出置顶“立即更新 / 退出”对话框（选退出或无界面环境会以退出码 `4` 自动退出）；设 `"auto_update": true` 可自动升级，设 `"require_latest": false` 或 `HALCYON_NO_UPDATE_CHECK=1` 可暂缓提示（仍受 `min_version` 约束）。不会覆盖本地 `config.json` 与 `usage.json`。
- 密码框、验证码、支付信息。
- 发送、删除、付款、提交、上线、推送这类步骤会先停下，等你同意。在管理后台页面，保存、确定和开关也会先问。

便宜模型的配置、双 Key 智能分流、Skydive 策略与月度预算上限见 `references/models.md`；`v0.5.0` 通用 Harness / MCP / REST 与彻底后台零抢鼠标规划见 `ROADMAP.md`。

## 许可证

[MIT](LICENSE)
