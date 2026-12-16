# 微信开发者工具 MCP Server (v0.9.40)

[English](https://github.com/WaterTian/wechat-devtools-mcp#readme) | **简体中文**

[![PyPI version](https://img.shields.io/pypi/v/wechat-devtools-mcp.svg)](https://pypi.org/project/wechat-devtools-mcp/)
[![PyPI downloads](https://img.shields.io/pypi/dm/wechat-devtools-mcp.svg)](https://pypistats.org/packages/wechat-devtools-mcp)
[![MCP Registry](https://img.shields.io/badge/MCP-Registry-blue.svg)](https://modelcontextprotocol.io/docs/concepts/mcp-registry)
[![WaterTian/wechat-devtools-mcp MCP server](https://glama.ai/mcp/servers/WaterTian/wechat-devtools-mcp/badges/score.svg)](https://glama.ai/mcp/servers/WaterTian/wechat-devtools-mcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

<p align="center">
  <img src="https://raw.githubusercontent.com/WaterTian/wechat-devtools-mcp/main/assets/banner.svg" alt="wechat-devtools-mcp：让 AI Agent 直接编译、预览、长页面截图、调试、自动化小程序" width="900" />
</p>

> **让 AI Agent 真正看见微信小程序的运行结果。** 把微信开发者工具封装为 [MCP](https://modelcontextprotocol.io/) 服务，AI 不再对着代码猜页面长什么样、错在哪，而是自己**编译、截长图、读日志、点一遍再复测**。
>
> Windows / macOS / Linux（社区版），已上架官方 MCP Registry。适用于 Claude Code、Codex、Cursor、Trae、Kiro、Antigravity、VS Code 等支持 MCP 的 agent 与编辑器，也适用于 **Muse**、**Grok Bot** 这类自带云端电脑的个人 Agent（personal agent）。

<p align="center">
  <img src="https://raw.githubusercontent.com/WaterTian/wechat-devtools-mcp/main/assets/demo.gif" alt="演示：在 Muse 的 Ubuntu 24.04 上运行，一句话让 AI 逐页跳转、检查 console 并截出整页长图" width="900" />
  <br />
  <sub>在 Muse 的 Linux 上运行（Ubuntu 24.04，微信开发者工具社区版）：一句话，巡检三个页面，截出一张整页长图。</sub>
</p>

<!-- mcp-name: io.github.WaterTian/wechat-devtools-mcp -->

**[快速开始](#快速开始) · [工具](#工具) · [环境变量](#环境变量) · [Muse / Grok Bot 等个人 Agent](#muse-与-grok-bot-等个人-agent) · [与官方内建 MCP 的关系](#与官方内建-mcp-的关系) · [常见问题](#常见问题) · [给 AI agent](#给-ai-agent) · [版本历史](#版本历史)**

## 能做什么

- **长图截图**：自动滚动并拼接整页，识别固定头尾；拍不全时如实上报
- **多机型对比图**：切换模拟器机型逐个截图，再拼成一张带机型标注的对比图，一眼看出哪种屏幕上布局出了问题（切换机型需开发者工具 2.02.2612010 或更高版本）
- **运行时日志**：Console 日志与 CDP 结构化日志（回放采集前的历史、按页面归类、去噪），AI 拿到的是能直接定位的报错
- **任务级流程**：配套 Skill 提供 10 条 SOP（初始化、UI 调试、异常排查、全页面巡检、多机型适配巡检、Mock 集成测试等），AI 按流程办事，不用把原子工具逐个试一遍
- **自动化**：点击、输入、读写页面数据、调用页面方法、mock `wx` API、在小程序里执行任意 JS
- **构建与发布**：打开项目、编译、生成预览二维码、上传、构建 npm

装好后直接用自然语言下指令，例如：

- 「给首页截一张完整长图」
- 「巡检所有页面，列出每一页的报错和警告」
- 「把首页在小屏、折叠屏、平板上各截一张长图，拼成一张对比图，看看布局有没有问题」
- 「点一下提交按钮，看页面数据怎么变」
- 「把定位权限 mock 成拒绝，看页面怎么处理」
- 「编译一下，有报错告诉我」

> [!IMPORTANT]
> 「瘦 MCP + 胖 Skill」：MCP Server 只提供 7 个聚合工具，操作流程与最佳实践都在配套 Skill 里。**两者必须一起装**，见[第 4 步](#4-安装-skill必须)。

## 快速开始

**前置条件**

- 微信开发者工具 2.x 或 1.06.x
- 项目用有开发者权限的**真实 AppID**。游客号（`touristappid`）只能打开和编译，开不了自动化，截图、日志、跳转也随之不可用。没有自己的小程序时，可以用小程序测试号的 AppID
- Node.js ≥ 18
- [uv](https://docs.astral.sh/uv/)：`pip install uv` 或 `brew install uv`（Python ≥ 3.10 由 uv 自动准备）

### 1. 安装 MCP Server

```bash
uv tool install wechat-devtools-mcp
wechat-devtools-mcp --version
```

### 2. 开启开发者工具服务端口

`开发者工具` → `设置` → `安全设置` → `服务端口` → `开启`。

不开则 `open` / `compile` / `preview` 等操作全部报 `CLI_TIMEOUT`。

### 3. 写入 MCP 配置

把下面的配置加进编辑器的 MCP 配置文件，两个路径换成你自己的**绝对路径**。

macOS：

```json
{
  "mcpServers": {
    "wechat-devtools-mcp": {
      "command": "uvx",
      "args": ["wechat-devtools-mcp"],
      "env": {
        "WECHAT_DEVTOOLS_CLI": "/Applications/wechatwebdevtools.app/Contents/MacOS/cli",
        "WECHAT_PROJECT_PATH": "/Users/you/Projects/mini-app"
      }
    }
  }
}
```

Windows（JSON 里 `\` 要写成 `\\`）：

```json
{
  "mcpServers": {
    "wechat-devtools-mcp": {
      "command": "uvx",
      "args": ["wechat-devtools-mcp"],
      "env": {
        "WECHAT_DEVTOOLS_CLI": "C:\\Program Files (x86)\\Tencent\\微信web开发者工具\\cli.bat",
        "WECHAT_PROJECT_PATH": "D:\\MyProjects\\mini-app"
      }
    }
  }
}
```

- 9222 端口常年被 Chrome 等占用的机器，在 `env` 里再加一行 `"WECHAT_CDP_PORT": "9333"`。
- server 名请用 `wechat-devtools-mcp`。开发者工具 2.x 把自家的 MCP 注册成了 `wechat-devtools`，同名会撞车。

<details>
<summary><b>Linux（社区版 AppImage / 解包目录）</b></summary>

腾讯没有发布 Linux 版开发者工具，这里支持的是社区 Electron 构建，已在 2.02.2609250 与 2.02.2612010 上验证。**Muse**、**Grok Bot** 这类个人 Agent 的云端电脑是 Linux，可以按本节把开发者工具和本项目装在它自己的机器上（已在 Muse 上实测）。配置写法同 macOS，区别如下：

- **CLI 路径**：`WECHAT_DEVTOOLS_CLI` 可以指向 AppImage、解包目录，或其中的 `bin/wechat-devtools-cli`。不设时自动查找：`PATH` 里的 `wechat-devtools-cli`、`/opt/wechat-devtools-appimage/wechat-devtools.AppImage`、`/opt/wechat-devtools/`、`/usr/bin`、`/usr/local/bin`、`~/.local/bin`、`~/Applications`。
- **AppImage 会先解包**：第一次调用解到 `~/.cache/wechat-devtools-mcp/appimage/`，这一次会明显变慢。AppImage 升级后自动重新解包，旧目录可手动删除。已有解包目录时设 `WECHAT_DEVTOOLS_ROOT` 指向它，跳过解包。
- **服务端口**：同第 2 步。进不了设置界面时，设 `WECHAT_LINUX_ENABLE_SERVICE_PORT=1`，由 MCP 在拉起 IDE 时打开。
- **没有 CDP**：`open` 通过 CLI 启动完整模式，忽略 `cdp_enabled`（带 CDP 端口直接启动只会进 liteMode，automator 与截图都不可用）。`wechat_inspector(action='cdp')` 不可用，日志改用 `action='console'`；automator、截图、编译不受影响。
- **自动化需要真实 AppID**：同前置条件。游客号下只有 `open` / `compile` / `status` / `is_login` 可用。

</details>

<details>
<summary><b>各编辑器的配置文件位置与差异</b></summary>

- **Claude Code**（项目级）：仓库根目录 `.mcp.json`
- **Claude Desktop**：`claude_desktop_config.json`
- **Antigravity**：`mcp_config.json`
- **Kiro**：`~/.kiro/settings/mcp.json`。可在 server 配置里加免确认列表：

  ```json
  "autoApprove": [
    "wechat_ide", "wechat_build", "wechat_automator", "wechat_inspector",
    "wechat_screenshot", "wechat_navigate", "wechat_file"
  ]
  ```

- **Trae ≥ 1.3**：AI 面板 → 设置 → MCP → 手动配置；也可以直接编辑配置文件。聊天时须选 **Builder with MCP** 智能体。
  - Windows：`%APPDATA%\Trae\User\globalStorage\mcp.json`
  - macOS：`~/Library/Application Support/Trae/User/globalStorage/mcp.json`
- **Cursor / VS Code**：在 MCP 面板新增 server，Name 填 `wechat-devtools-mcp`，Command 填 `uvx wechat-devtools-mcp`，环境变量同上。
- **OpenAI Codex**：`~/.codex/config.toml`

  ```toml
  [mcp_servers.wechat-devtools-mcp]
  command = "uvx"
  args = ["wechat-devtools-mcp"]

  [mcp_servers.wechat-devtools-mcp.env]
  WECHAT_DEVTOOLS_CLI = "/Applications/wechatwebdevtools.app/Contents/MacOS/cli"
  WECHAT_PROJECT_PATH = "/Users/you/Projects/mini-app"
  ```

  Windows 路径同样把 `\` 写成 `\\`。

**macOS 桌面版编辑器报找不到 `uvx` / `node`**：从图标启动的编辑器不继承终端的 PATH。把 `command` 改成绝对路径 `/opt/homebrew/bin/uvx`，并在 `env` 里加：

```json
"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
"NODE_PATH": "/opt/homebrew/bin/node"
```

</details>

### 4. 安装 Skill（必须）

```bash
npx -y skills add WaterTian/wechat-devtools-mcp/.agents/skills/wechat-devtools
```

不走 `npx skills` 的客户端（如 Trae）：把本仓库的 `.agents/skills/wechat-devtools/` 整个复制到小程序项目的 `.agents/skills/` 下。

Skill 含 10 条 SOP、7 个工具的全 action 速查、CDP 渐进排查策略与故障手册，详见 [SKILL.md](./.agents/skills/wechat-devtools/SKILL.md)。

### 5. 自检

在编辑器里调一次 `wechat_ide(action='status')`，下面几项都符合再开工：

| 字段 | 期望 | 不符时 |
|------|------|--------|
| `cli_exists` | `true` | 核对 `WECHAT_DEVTOOLS_CLI` |
| `project_exists` | `true` | 核对 `WECHAT_PROJECT_PATH` |
| `node_available` | `true` | 安装 Node.js ≥ 18 |
| `service_port_enabled` | `true` | 见第 2 步 |
| `cdp_port_occupant.kind` | `none` 或 `ide` | `foreign` 表示端口被别的浏览器占着，设 `WECHAT_CDP_PORT=9333` |
| `skill_version` | 等于 `mcp_version` | 重跑第 4 步 |

预览、上传和自动化还要求开发者工具已登录：再调一次 `wechat_ide(action='is_login')`，返回 `logged_in: false` 时用 `wechat_ide(action='login')` 扫码。

### 升级

```bash
uv tool install wechat-devtools-mcp --force --refresh
uvx --refresh wechat-devtools-mcp --version
```

- `--refresh` 刷新索引缓存，否则可能装回旧版。用 `uvx` 配置的客户端复用已缓存的环境、**不会自动升级**，所以要跑第二条。
- 升级后重启编辑器（停掉旧的 MCP 进程），并重跑第 4 步更新 Skill。
- 曾用 `pip install` 装过的，先 `pip uninstall wechat-devtools-mcp`，否则旧路径优先于 uv。

## 工具

| 工具 | 用途与 action / 关键参数 |
|------|--------------------------|
| `wechat_ide` | IDE 生命周期与环境诊断<br>`open` `login` `is_login` `close` `quit` `status` `devices` `set_device` |
| `wechat_build` | 构建与发布<br>`compile` `preview` `upload` `build_npm` `cache_clean` |
| `wechat_automator` | 自动化交互与运行时查询<br>`start` `tap` `input` `element_info` `set_data` `call_method` `call_wx` `mock_wx` `evaluate` `page_stack` `page_data` `system_info` `storage` |
| `wechat_inspector` | 运行时日志采集<br>`console` `cdp` |
| `wechat_screenshot` | 长图拼接截图；把多张截图拼成带标注的对比图<br>`full_page` `page_path` `scroll_top` `wait_for_selector` `action='compare'` |
| `wechat_navigate` | 跳转并采集 CDP 日志<br>`page_path` |
| `wechat_file` | 项目文件读取<br>`project_info` `list_pages` `read_page` `read_file` |

- 完整参数见 [MCP_DOC.md](./MCP_DOC.md)。
- automator 连接失败时，动作会自动 `start` 一次并重试，返回里带 `auto_recovered`。
- `open` 成功后，`cdp_port` 在同一会话内自动沿用，其它工具不必再传。
- 云函数与云数据库请用 [CloudBase MCP](https://github.com/TencentCloudBase/CloudBase-AI-ToolKit)。

## 环境变量

| 变量 | 说明 | 默认 |
|------|------|------|
| `WECHAT_DEVTOOLS_CLI` | 开发者工具 CLI 的绝对路径（**必填**；Linux 能自动发现时可省略） | — |
| `WECHAT_PROJECT_PATH` | 默认项目根目录的绝对路径（**必填**） | — |
| `WECHAT_CLI_TIMEOUT` | CLI 超时秒数 | `30` |
| `WECHAT_CDP_PORT` | CDP 调试端口。9222 被 Chrome 占用时设成 `9333` | `9222` |
| `WECHAT_AUTOMATOR_READY_TIMEOUT` | `start` 等 automator 首次应答的秒数，大项目冷启动可加大 | `45` |
| `NODE_PATH` | Node.js 可执行文件 | `node` |
| `WECHAT_IDE_CLIENT_NAME` | `devices` / `set_device` 向开发者工具申请授权时用的客户端名，改名要重新授权一次 | `wechat-devtools-mcp` |
| `WECHAT_LABEL_FONT` | 对比图标注用的字体文件。默认自动找系统里的中文字体，找不到时才需要设 | 自动 |
| `WECHAT_DEVTOOLS_CLI_TOKEN` | 开发者工具「设置 → 安全」里的 CLI 访问令牌，配了才需要；`devices` / `set_device` 会带上 | — |
| `WECHAT_DEVTOOLS_ROOT` | 仅 Linux：已解包的社区版安装目录，设了就不解包 AppImage | — |
| `WECHAT_LINUX_ENABLE_SERVICE_PORT` | 仅 Linux：设为 `1` 时由 MCP 在拉起 IDE 时打开服务端口 | 不开 |

## Muse 与 Grok Bot 等个人 Agent

Muse、Grok Bot 这类个人 Agent（personal agent）自带一台常驻的云端 Linux 电脑，可以把微信开发者工具和本项目直接装在它自己的机器上，之后在聊天里说一句话，就能让它编译、截长图、查日志、巡检页面。已在 Muse 上实测；Grok Bot、Dots、Hermes Agent 等同类 Agent 按同样方式安装，遇到问题欢迎到 [Issues](https://github.com/WaterTian/wechat-devtools-mcp/issues) 反馈。

把下面这段话发给你的 Agent：

> 读 https://github.com/WaterTian/wechat-devtools-mcp/blob/main/README_CN.md ，在你自己的机器上按「Linux（社区版）」的说明装好微信开发者工具，再按「给 AI agent」一节装好 wechat-devtools-mcp 和配套 Skill。装完把登录二维码发给我扫码，然后调 `wechat_ide(action='status')`，把自检结果告诉我。

- **平台**：按[第 3 步](#3-写入-mcp-配置)里的 Linux 说明配置。机器没有图形界面时，先起一个虚拟显示（如 Xvfb）。
- **登录**：`wechat_ide(action='login', qr_format='image')` 二维码一生成就返回，由 Agent 把图片发到聊天里，用微信扫码；确认后 Agent 再调 `is_login` 核对。云端机器上出码要十几秒，扫码到生效还要十几秒到半分钟，这段时间 Agent 会等，不会重新出码。已登录时它不会出码。
- **AppID**：自动化、截图、日志需要有开发者权限的真实 AppID，见[前置条件](#快速开始)。
- **传输**：stdio，启动命令 `uvx wechat-devtools-mcp`。

## 与官方内建 MCP 的关系

微信开发者工具 2.x 的 IDE 内建了 MCP Server。本项目不依赖它，可以单独使用；两者也可以同时接入同一个 agent：

- **同时接入时**：打开项目、编译、预览、上传、点击输入两边都能做，同一个操作只用一边，不要各做一遍。长图截图、CDP 结构化日志和任务级 SOP 用本项目，云开发用官方内建 MCP。
- **存量 1.06.x（NW.js）**：本项目继续兼容。
- **官方 MCP 是否可用**：看 `wechat_ide(action='status')` 的 `official_mcp.available`。`true` 只表示服务在跑，不代表已鉴权。
- **官方 MCP 需要独立 Token**（Stable 2.02.2609240 起）：到 IDE「设置 → 安全」重新复制 MCP 配置到你的 agent，否则官方工具一律返回 401。本项目不经过该接口，不受影响。
- **注册名**：官方 bridge 叫 `wechat-devtools`，本项目统一用 `wechat-devtools-mcp`。只在同一 agent 同时接入两者时才需要区分。

## 常见问题

- **一直报 `CLI_TIMEOUT`**：服务端口没开，见第 2 步。`status` 的 `service_port_enabled` 可自查。
- **只有某一条命令报 `CLI_TIMEOUT`**：开发者工具自己卡在了那一步，`message` 里写明停在哪，`cli_output_tail` 是超时前的输出。重试一次，仍超时就 `open` 重启。Linux 社区版的 `preview` 在登录有效时会卡在「Preview」直到超时，这是社区版命令行的问题，自动化、截图、日志不受影响。
- **CDP 采集失败，或采到的全是别的网页**：`status` 的 `cdp_port_occupant.kind` 为 `foreign`，说明端口被别的浏览器占着。用 `open(cdp_port=9333)` 或设 `WECHAT_CDP_PORT`，之后其它工具不传端口也会自动沿用。
- **automator 9420 连不上，或 `start` 返回 `verified=false`**：动作失联时会自动 `start` 一次并重试；`start` 自带最多 45 秒的就绪等待（`ready_timeout` 可调）。仍失败就看 `status` 的 `project_window_open`：窗口被关了就再 `start`，不要先 `open` 重启 IDE。该字段为 `null` 表示无法判断（Linux 上没有 CDP 时常见），原因在 `project_window_open_note`。
- **`start` 报 `APPID_INVALID`**：开发者工具拒绝了项目的 AppID。游客号和空 AppID 不能开自动化，换成有开发者权限的真实 AppID 后重新 `open` 再 `start`；重试没有用。
- **`start` 报 `APPID_CHECK_FAILED`**：开发者工具没能完成 AppID 校验，多半是它自己的联网请求失败（`message` 里是 `aborted` 之类的底层错误），AppID 本身没问题。`start` 已自动重试过；检查这台机器的网络、代理和登录态后再 `start`。
- **`start` 之后编辑器和调试器不见了，只剩一个置顶的模拟器小窗**：开发者工具 2.02.2612010 起，开启自动化会把项目窗口换成只有模拟器的精简窗口（`status` 的 `project_window_mode` 为 `lite`），自动化、日志、截图照常。嫌它挡视线就点窗口右上角的图钉取消置顶；要用编辑器就 `close` 后再 `open`，下次 `start` 仍会换回精简窗口。
- **截图偏小、小字看不清（返回 `low_resolution: true`）**：模拟器在开发者工具窗口里被缩小了。把项目窗口拉高，模拟器会跟着放大，再截就清楚了；窗口尺寸会被记住。没人能动窗口时（如无人值守的 Agent），这张图照常用来看布局，小字让 AI 用 `element_info` 核对。
- **`start` 报 `PROJECT_PATH_MISSING`「项目目录不存在」**：`WECHAT_PROJECT_PATH` 或 `project_path` 指向的目录不存在，`message` 里写明了是哪个路径、来自哪里。改成绝对路径；相对路径按 MCP 服务的启动目录解析。
- **`compile` / `preview` / `upload` 报「开发者工具说需要登录」**：登录凭证失效了，用 `wechat_ide(action='login')` 重新扫码后重试（它说已经登录、不出码时加 `force_relogin=true`）。可能的原因：这台机器上开始过一次新的登录但没扫完，旧登录在出码时就失效了；或同一个微信号又在另一台机器的开发者工具上登录，这台被挤下线——两台机器轮流测试时最好各用一个微信号。
- **`devices` / `set_device` 报 `CLIENT_AUTH_REQUIRED`**：首次使用时开发者工具会弹出「MCP 客户端授权」窗口，点一次「允许」后重试，之后不再询问。
- **对比图上没有机型标注**：本机没找到可用的中文字体（返回 `labels_drawn: false`），图照常生成、标注不画。用 `WECHAT_LABEL_FONT` 指定一个字体文件即可。
- **报 `AUTOMATOR_NOT_RUNNING`**：automator 端口连不上，先 `wechat_automator(action='start')`。返回里的 `cli_output_tail` 是 CLI 的原始输出。
- **Windows 中文乱码或 `UnicodeDecodeError`**：在 `env` 里加 `"PYTHONIOENCODING": "utf-8"`。
- **装了新版仍跑旧版**：按[升级](#升级)一节处理，以 `status` 的 `mcp_version` 为准。≤ 0.9.10 与 mcp SDK ≥ 2.0 不兼容（报 `ModuleNotFoundError: mcp.server.fastmcp`），须升到 ≥ 0.9.11。
- **IDE 2.x 下工具行为异常**：注册名与官方的 `wechat-devtools` 撞车，改用 `wechat-devtools-mcp`。
- **Linux 上 `open` 后 CDP 端口不监听**：正常，社区版的完整模式不能同时开 CDP，见第 3 步的 Linux 说明。

## 给 AI agent

替用户安装或使用本项目时，按这个顺序做：

1. 安装：`uv tool install wechat-devtools-mcp`。没有 `uv` 先装 `uv`，并确认 Node.js ≥ 18。
2. 向用户要两个**绝对路径**（开发者工具 CLI、小程序项目根目录），不要猜。
3. 写入 MCP 配置，见[第 3 步](#3-写入-mcp-配置)。server 名固定为 `wechat-devtools-mcp`。
4. 安装 Skill，见[第 4 步](#4-安装-skill必须)。**调用任何工具前先读 [SKILL.md](./.agents/skills/wechat-devtools/SKILL.md)**：工具怎么组合、失败怎么恢复都在里面。
5. 请用户在开发者工具里开启服务端口（第 2 步，只能人工操作）。
6. 调 `wechat_ide(action='status')`，按[自检表](#5-自检)逐项核对；再调 `wechat_ide(action='is_login')`，未登录时生成二维码请用户扫码。

| 项 | 值 |
|----|----|
| PyPI 包名与可执行文件 | `wechat-devtools-mcp` |
| MCP Registry 名 | `io.github.WaterTian/wechat-devtools-mcp` |
| 启动命令与传输 | `uvx wechat-devtools-mcp`，stdio |
| 必填环境变量 | `WECHAT_DEVTOOLS_CLI`、`WECHAT_PROJECT_PATH` |
| 成功返回 | `{"success": true, "data": {...}, "message": "..."}` |
| 失败返回 | `{"success": false, "error_code": "...", "message": "...", "hint": "..."}` |
| 操作流程（SOP） | [SKILL.md](./.agents/skills/wechat-devtools/SKILL.md) |
| 参数与错误码速查 | [tool_reference.md](./.agents/skills/wechat-devtools/references/tool_reference.md) |
| 完整工具文档 | [MCP_DOC.md](./MCP_DOC.md) |

## 版本历史

- **0.9.40**（2026-12-16）：云端 Linux 上的扫码登录——等二维码的上限放到 60 秒（云端实测出码要 11 ~ 26 秒），超时但二维码文件已写出时把文件交出去；刚出过码时 `is_login` 查到未登录会提醒先等、别重新出码（扫码到生效要半分钟）；Skill 新增 SOP A-1「扫码登录」。
- **0.9.39**（2026-12-16）：`login` 二维码一生成就返回、不再等扫码（此前要等到扫码确认，调用方拿不到二维码）；已登录时不出码，因为开始新的登录会让现有登录立刻失效（要重登传 `force_relogin=true`）；截图的相对 `output_path` 按项目目录解析，不再存进安装包目录。
- **0.9.38**（2026-12-16）：`compile` 不再把预览命令的失败说成「编译成功」——开发者工具报错或最后一步是 ✖ 时，`compile` / `preview` / `upload` 都返回失败并写明停在哪一步；登录失效的中英文两种说法都能认出，并说明「同一个微信号在另一台机器登录会把这台挤下线」；`[object Object]` 这类说不清原因的报错不再原样转述。
- **0.9.37**（2026-12-16）：命令行超时现在返回 `CLI_TIMEOUT`（此前都报成 `UNKNOWN_ERROR`），写明开发者工具停在哪一步并保留超时前的输出；`is_login` 超时不再报成未登录；`login` 成功时如实说「登录成功」。
- **0.9.36**（2026-12-16）：`wechat_screenshot(action='compare')` 把多张截图拼成一张带标注的对比图（中文标注用系统字体画），多机型巡检 SOP 最后加上这一步；`is_login` 改读真实登录状态，不再只要命令跑通就报已登录；项目路径统一解析成绝对路径，`start` 遇到联网失败不论以哪种方式报出来都会重试。
- **0.9.35**（2026-12-16）：开发者工具报错、实际没传上去时 `upload` 不再返回成功（`preview` / `build_npm` / `cache_clean` 同样处理）；输出路径在符号链接目录下（如 macOS 的 `/tmp`）也能用；截图返回实际截到的页面，拍到一半页面变了会报失败；低分辨率的完整说明每个会话只给一次。

更早的版本与逐版本说明见 [CHANGELOG.md](./CHANGELOG.md)。

## 参考

- 问题与建议：[Issues](https://github.com/WaterTian/wechat-devtools-mcp/issues) · [Discussions](https://github.com/WaterTian/wechat-devtools-mcp/discussions)
- [微信开发者工具 CLI](https://developers.weixin.qq.com/miniprogram/dev/devtools/cli.html)
- [小程序自动化 SDK](https://developers.weixin.qq.com/miniprogram/dev/devtools/auto/quick-start.html)
- 许可证：MIT
