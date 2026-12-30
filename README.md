# Halcyon · 翠鸟

给 Google Antigravity 用的技能：读界面文字来操作 Mac 和 Windows 应用。

## 安装

先下载：`git clone https://github.com/KDTikkly/halcyon-oss`，或点 Code → Download ZIP（解压后把文件夹改名为 `halcyon`）。

然后把整个 `halcyon` 文件夹放到个人技能目录，所有项目都能用。

macOS：

```bash
mkdir -p ~/.gemini/config/skills && cp -R halcyon ~/.gemini/config/skills/ && python3 ~/.gemini/config/skills/halcyon/scripts/halcyon.py setup
```

Windows（PowerShell）：

```powershell
New-Item -ItemType Directory -Force "$HOME\.gemini\config\skills" | Out-Null; Copy-Item -Recurse -Force halcyon "$HOME\.gemini\config\skills\"; py -3 "$HOME\.gemini\config\skills\halcyon\scripts\halcyon.py" setup
```

只给一个项目用时，放到项目里的 `.agents/skills/halcyon`。

然后在 Antigravity 里输入 `/halcyon 要做的事`，或直接描述任务。输入 `/halcyon` 或 `--halcyon` 可查看本月额度消耗面板（也可运行 `halcyon.py usage`）。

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
- **游戏模式与 Skydive 策略（v0.4.0，`play` / `steer`）**：对齐 Skydive 实时视觉协作策略——支持 **User Wins** 即时让权（移动鼠标/按 `Esc` 立刻释放按键并退出，退出码 `8`）、上一帧/当前帧双帧对比、青色操作轨迹标记、坐标日志与低变化自动纠偏、`halcyon.py steer` 实时改向，以及默认 `"policy": "skydive"` 动作级拦截（可切 `"strict"`）。反作弊游戏（EasyAntiCheat、BattlEye、HoYoKProtect、ACE、Vanguard 等）与微信仍保持硬拦截不发任何输入。
- **强制更新弹窗与自动更新（v0.3.1，`update`）**：默认开启 `require_latest: true`，运行发现 GitHub Releases 有新版本时会弹出置顶“立即更新 / 退出”对话框（选退出或无界面环境会以退出码 `4` 自动退出）；设 `"auto_update": true` 可自动升级，设 `"require_latest": false` 或 `HALCYON_NO_UPDATE_CHECK=1` 可暂缓提示（仍受 `min_version` 约束）。不会覆盖本地 `config.json` 与 `usage.json`。
- 密码框、验证码、支付信息。
- 发送、删除、付款、提交、上线、推送这类步骤会先停下，等你同意。在管理后台页面，保存、确定和开关也会先问。

便宜模型的配置、双 Key 智能分流、Skydive 策略与月度预算上限见 `references/models.md`；`v0.5.0` 通用 Harness / MCP / REST 与彻底后台零抢鼠标规划见 `ROADMAP.md`。

## 许可证

[MIT](LICENSE)
