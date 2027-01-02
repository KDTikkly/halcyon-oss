<p align="center">
  <img src="assets/logo.png" width="128" height="128" alt="Halcyon anime mascot avatar" />
</p>

# Halcyon · 翠鸟 v5.3.0 · Antigravity Edition

专为 Google Antigravity 打造的超轻量跨平台桌面操作插件（`antigravity` 分支）：**零 Ollama、零本地 Qwen / GGUF / 语音依赖**，读界面文字（及可选局部 OCR / 视觉）来操作 Mac、Windows 应用、画布小游戏和长视频。

## 整体架构

```mermaid
flowchart TB
    client["Google Antigravity · 其他 Agent · 终端"] --> entry["MCP · REST · CLI"]
    client -.->|零额外 Key 轻量委派| pilot["Antigravity 子 Agent<br/>halcyon-pilot · Helium Low"]
    pilot --> direct
    entry --> core["Halcyon · Python 任务调度"]

    core --> direct["look / do<br/>读取界面或执行指定步骤"]
    direct -->|steps + verify| plan["本地计划<br/>检查前置条件 · 按需操作 · 回读"]
    core --> runMode["run (--guide 只读引导)<br/>桌面任务规划或纯步骤预览"]
    core --> playMode["play (--min-change)<br/>变化触发跳帧 · 连续操作反馈"]
    core --> watchMode["watch<br/>视频或窗口分析"]

    runMode & playMode & watchMode --> router["模型路由 (--tier auto|agy|free|paid)<br/>双 API 路由 / 零配置 agy · 预算检查"]
    router <--> agy["agy CLI (--tier agy)<br/>gemini-helium-low · 零配置"]
    router <--> api["可选双 Gemini API<br/>免费优先 / $10 兜底"]
    router -.-> usage["用量记录 · 实时看板"]
    router -->|watch| answer["时间线与问答"]
    router -->|run --guide| guideOut["只读步骤清单（不点击不输入）"]
    router -->|run / play 动作| guard["动作检查<br/>应用限制 · 敏感操作确认 · 停止信号"]
    direct -->|do| guard
    plan --> guard
    direct -->|look| backend{"执行通道"}
    guard --> backend
    backend -->|默认| native["本机助手 · JSON 消息<br/>读取控件 · OCR · 采集画面 · 执行输入"]
    backend -->|指定 CDP 目标| chrome["Chrome · Node.js<br/>绑定单个标签页 · DOM 操作"]
    native --> win["Windows · C#<br/>UI Automation / Win32"]
    native --> mac["macOS · Swift<br/>Accessibility / 系统事件"]
    native & chrome -.->|回读| feedback["状态与网址核验"]
    feedback -.->|计划继续或停止| plan
    feedback -.-> core
```

`look` 和 `do` 无需 Halcyon 额外调用模型；搭配内置 `halcyon-pilot` 子 Agent（`Model: "Gemini Helium (Low)"` / `"Gemini Hydrogen (Low)"`）即可做到**零 Ollama、零额外 API Key**。`run` 默认使用脱敏后的界面文字（加 `--guide` 仅预览步骤不动手），`play` 支持 `--min-change` 变化触发跳帧以节省配额，`watch` 可使用本机助手采集的视频画面。下文以桌面任务为例说明一次操作如何完成。

## 与 `main` 分支及 Skydive 开源生态的关系

- **与 `main` 分支的关系**：`main` 分支保留完整的通用发行形态（包括多模型与本地模型选项）；`antigravity` 分支面向 Google Antigravity 宿主精简重构，**彻底移除 Ollama、本地 Qwen、GGUF 权重和本地语音依赖**，保持零臃肿、开箱即用，通过内置 `halcyon-pilot` 子 Agent 与 `agy` CLI（`--tier agy`，默认 `gemini-helium-low`）即可零配置跑通，同时兼容双 Gemini API（免费层 + `$10/月` 付费兜底）。
- **借鉴 Skydive 开源替代生态**：吸收了开源社区项目 **Freefall**、**DeskDive**、**Dive Makeup** 的实用交互思路，将其无缝集成进 Halcyon：
  - **`--guide` / `guide: true`（只读引导预览）**：参考 Dive Makeup / Freefall，仅观察当前界面并输出可执行的步骤清单，绝不触发点击或输入，方便人工核对与教学引导。
  - **`--min-change` / `min_change`（变化触发跳帧）**：参考 Freefall / DeskDive，在 `play` 连续帧循环中当画面变化低于阈值时自动跳过重复推理，显著降低无效 Token 消耗。

## 本地计划与自动核验

已知目标状态时，给 `do` 传入含 `steps` 和 `verify` 的 JSON 对象。CLI 支持标准输入和 `@文件`。MCP 与 REST 的 `halcyon_do` 接受同名的两个字段。原有动作数组仍可用。

下面的计划适用于已打开的 Excel 工作簿，要求工作表名为 LabStats，B1 和 B2 分别显示均值和总体标准差。用 `look` 核对本机显示的控件名和数值格式，再调整条件。

```json
{
  "steps": [
    {"do":"ensure","role":"Tab","label":"LabStats","selected":"true"},
    {"do":"read","role":"Row","label":"B1"},
    {"do":"read","role":"Row","label":"B2"}
  ],
  "verify": [
    {"role":"Tab","label":"LabStats","selected":"true"},
    {"role":"Row","label":"B1","value":"5"},
    {"role":"Row","label":"B2","value":"2"}
  ]
}
```

- `ensure` 检查当前值，达标就跳过。支持文本框、组合框、选项卡和可读出 0/1 的开关。控件必须能唯一定位。
- `read` 返回指定控件的脱敏内容。`assert` 检查中间状态。计划还支持 `press`、`set` 和原生通道的 `url`。
- `verify` 至少包含一项。可检查控件值、选中状态、可见文字（`text`）或地址（`url`）。所有条件须在同一次前台窗口回读中成立。等待时只重复读取，失败后停止，已经执行的动作不会回滚。
- 普通动作也会自动回读可识别的选项卡、复选框和部分输入框。没有可推断结果的按钮仍需 `expect` 或计划终检。程序无法单凭点击证明远端业务已完成。

## Chrome DOM 通道（可选）

在本机已开启调试的独立 Chrome 测试配置中，选择一个 HTTP(S) 页面。从该实例的 `http://127.0.0.1:端口/json/list` 取得目标页面的 `id`。仅在本机使用，避免在日常登录配置上开放调试。需要 Node.js 22 或更新版本，无需额外 npm 包。

```powershell
halcyon look --app Chrome --cdp "端口:标签页ID"
halcyon do --app Chrome --cdp "端口:标签页ID" --on "arxiv.org" '[{"do":"press","label":"View PDF"}]'
```

`look`、`do`、`run` 及对应 MCP / REST 工具均支持 `cdp`。该通道只读取指定标签页主文档中的可见控件与部分正文，支持 `press` 和 `set`。页面变化时重新观察。不会自动接管新标签页或回退到系统鼠标。跨域框架、画布、截图和键盘快捷键不在此通道的支持范围内。

## 桌面操作原理

以打开论文为例，Halcyon 先读取当前窗口里的控件。浏览器可能同时返回一行名为 “View PDF” 的内容和其中的同名链接。知道链接地址后，程序可以直接选中链接，再检查地址栏是否进入目标页面。

1. **读取界面**。Windows 助手用 UI Automation 读取控件类型、名称、值和选中状态。可读元素太少或指定 `--see` 时，再用本机 OCR 补充。默认的文本模式不需要把桌面截图发给模型。
2. **决定下一步**。`look` 读取界面，`do` 执行调用方给出的动作，两者不需要 Halcyon 额外调用模型。`run` 把任务、近期操作和脱敏后的界面信息交给模型。模型可以一次返回多步，遇到失败时停止该批次并重新观察。
3. **执行动作**。程序先检查窗口和敏感操作，再尝试调用控件的点击、切换或选择接口。某些控件只接受模拟输入，Windows 下的点击回退路径可能把窗口切到前台。后台模式无法保证所有应用都不抢焦点。
4. **核验结果**。普通按钮的 `dispatched` 表示已发出动作。可为 `press` 或 `url` 提供 `expect`，让程序等待前台窗口出现包含指定文本的新内容。未指定 `expect` 时，带 HTTP(S) 地址的链接和网址导航会检查地址栏变化。重定向、后台新标签页或下载可能导致核验失败，应先查看界面，避免重复提交。

例如，在已打开的论文摘要页上，可以把以下动作传给 `do`。若同名链接指向不同地址，用 `href` 或本次观察到的控件编号指定目标。

```json
[{"do":"press","label":"View PDF","href":"https://arxiv.org/pdf/1706.03762"}]
```

**速度与准确性**。已知步骤可批量执行，只有需要判断界面内容时才需模型参与。评估速度时应分别记录端到端耗时和模型等待时间。评估准确性时应检查最终的文档、单元格或目标页面，单看调用成功次数会高估任务完成率。

## 安装

先下载：`git clone https://github.com/KDTikkly/halcyon-oss`，或点 Code → Download ZIP（解压后把文件夹改名为 `halcyon`）。

### 方式一：作为 Antigravity Plugin 安装（推荐，v5.3.0 · Antigravity Edition）

打包目录内置 `plugin.json`、`mcp_config.json`、`rules/AGENTS.md`、`agents/halcyon-pilot.md`、`skills/halcyon/SKILL.md` 与 `assets/logo.png`，一键开启技能 + MCP 工具 + 轻量委派子 Agent + 安全护栏：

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
halcyon init-config    # 生成 agy / antigravity_dual 及各家模型配置模板
```

### 方式三：独立技能目录（旧版兼容）

放到 `~/.gemini/config/skills/halcyon`（或项目级 `.agents/skills/halcyon`）。

然后在 Antigravity 里输入 `/halcyon 要做的事`，或直接描述任务。输入 `/halcyon` 或 `--halcyon` 可查看本月额度消耗面板（也可运行 `halcyon.py usage`）。

### 接入其他 Harness 与国产/国际大模型（v0.5.0）

- **MCP Server（零依赖）**：`halcyon.py mcp` 暴露 `halcyon_look`、`halcyon_do`、`halcyon_run`、`halcyon_play`、`halcyon_watch`、`halcyon_steer`、`halcyon_usage`、`halcyon_stop`，兼容 Claude Code、Codex、OpenAI Agents、LangGraph、CrewAI 与开源 Harness。
- **REST Bridge（零依赖）**：`halcyon.py serve --port 18421` 仅绑定本机 `127.0.0.1`，随机 Bearer token 写入 `~/.halcyon/server.token`，提供 `/v1/tools`、`/v1/execute`、`/v1/frame`、`/v1/usage`、`/v1/steer`、`/v1/stop`、`/mcp`。
- **开箱即用 Preset（零 Ollama）**：支持 `agy`、`antigravity_dual`、`gemini`、`deepseek`、`minimax`、`kimi`、`qwen`、`openai`、`anthropic`，已移除 `ollama`；无 API Key 时可用 `--tier agy` 零配置直连 `gemini-helium-low`，或设 `{"preset": "deepseek"}` 与环境变量（见 `references/models.md`）。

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

- Windows 桌面办公复测中，Word 和 Excel 通过 Office 自动化接口准备临时文档并独立核验结果。Halcyon 操作了 Word 加粗按钮和 Excel 工作表标签。另一次限定可见字段和可执行动作的免费模型测试中，模型切换到统计工作表并读出均值 5、总体标准差 2。单次用时 12.67 秒，其中模型等待 10.78 秒。这个样本不能用于推算通用提速比例。
- Chrome 复测覆盖两篇 arXiv 论文的 PDF 地址跳转和 Canva 同名模板链接的选择。核验范围为目标地址，不包含 PDF 全文解析或画布编辑。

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
