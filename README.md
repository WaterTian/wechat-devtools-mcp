# WeChat DevTools MCP Server (v0.9.40)

**English** | [简体中文文档](https://github.com/WaterTian/wechat-devtools-mcp/blob/main/README_CN.md) · 微信开发者工具 MCP：让 AI 编译、预览、截图、调试、自动化微信小程序

[![PyPI version](https://img.shields.io/pypi/v/wechat-devtools-mcp.svg)](https://pypi.org/project/wechat-devtools-mcp/)
[![PyPI downloads](https://img.shields.io/pypi/dm/wechat-devtools-mcp.svg)](https://pypistats.org/packages/wechat-devtools-mcp)
[![MCP Registry](https://img.shields.io/badge/MCP-Registry-blue.svg)](https://modelcontextprotocol.io/docs/concepts/mcp-registry)
[![WaterTian/wechat-devtools-mcp MCP server](https://glama.ai/mcp/servers/WaterTian/wechat-devtools-mcp/badges/score.svg)](https://glama.ai/mcp/servers/WaterTian/wechat-devtools-mcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)


<p align="center">
  <img src="https://raw.githubusercontent.com/WaterTian/wechat-devtools-mcp/main/assets/banner.svg" alt="wechat-devtools-mcp: let your AI agent compile, preview, take long-page screenshots of, debug and automate WeChat Mini Programs" width="900" />
</p>

> **Let your AI agent actually see what a WeChat Mini Program does at runtime.** Wraps WeChat DevTools as an [MCP](https://modelcontextprotocol.io/) server, so the agent stops guessing from the code what a page looks like or where it breaks: it **compiles, takes full-page screenshots, reads the logs, taps through and re-tests** by itself.
>
> Windows / macOS / Linux (community build), listed in the official MCP Registry. Works with Claude Code, Codex, Cursor, Trae, Kiro, Antigravity, VS Code and other MCP-capable agents and editors, and with personal agents that have their own cloud computer, such as **Muse** and **Grok Bot**.

<p align="center">
  <img src="https://raw.githubusercontent.com/WaterTian/wechat-devtools-mcp/main/assets/demo.gif" alt="Demo: running in Muse on Ubuntu 24.04. One prompt, and the agent navigates every page, checks the console and captures a full-page long screenshot" width="900" />
  <br />
  <sub>Running in Muse on Linux (Ubuntu 24.04, WeChat DevTools community build): one prompt, three pages inspected, one full-page long screenshot.</sub>
</p>

<!-- mcp-name: io.github.WaterTian/wechat-devtools-mcp -->

**[Quick Start](#quick-start) · [Tools](#tools) · [Environment Variables](#environment-variables) · [Muse / Grok Bot and other personal agents](#muse-grok-bot-and-other-personal-agents) · [Relationship to the Built-in MCP](#relationship-to-the-built-in-mcp) · [FAQ](#faq) · [For AI Agents](#for-ai-agents) · [Changelog](#changelog)**

## What It Does

- **Long-page screenshots**: scrolls and stitches the whole page, detects fixed headers and footers, and reports honestly when the capture is incomplete
- **Multi-device comparison**: switch the simulator device, capture each one, and get a single labelled side-by-side sheet that shows at a glance which screen breaks the layout (switching devices needs DevTools 2.02.2612010 or later)
- **Runtime logs**: console logs and structured CDP logs (replays history from before the capture, grouped by page, noise filtered), so the agent gets errors it can act on
- **Task-level workflows**: the companion Skill ships 10 SOPs (setup, UI debugging, exception triage, full-site inspection, multi-device layout checks, mock-based integration tests and more), so the agent follows a procedure instead of trying atomic tools one by one
- **Automation**: tap, type, read and write page data, call page methods, mock `wx` APIs, run arbitrary JS inside the Mini Program
- **Build and publish**: open a project, compile, generate a preview QR code, upload, build npm

Once installed, just ask in plain language, for example:

- "Take a full-page screenshot of the home page"
- "Go through every page and list the errors and warnings on each"
- "Take a full-page screenshot of the home page on a small phone, a foldable and a tablet, put them side by side in one sheet, and check the layout"
- "Tap the submit button and show me how the page data changes"
- "Mock the location permission as denied and see how the page copes"
- "Compile the project and tell me about any errors"

> [!IMPORTANT]
> "Lean MCP + Rich Skill": the server exposes only 7 aggregated tools; workflows and best practices live in the companion Skill. **Install both**, see [step 4](#4-install-the-skill-required).

## Quick Start

**Prerequisites**

- WeChat DevTools 2.x or 1.06.x
- A project with a **real AppID** you have developer access to. The tourist AppID (`touristappid`) can open and compile, but automation cannot start, so screenshots, logs and navigation are unavailable too. If you have no Mini Program of your own, the AppID of a Mini Program test account works
- Node.js ≥ 18
- [uv](https://docs.astral.sh/uv/): `pip install uv` or `brew install uv` (uv provisions Python ≥ 3.10)

### 1. Install the MCP Server

```bash
uv tool install wechat-devtools-mcp
wechat-devtools-mcp --version
```

### 2. Enable the DevTools Service Port

`DevTools` → `Settings` → `Security` → `Service Port` → `Enable`.

Without it, `open` / `compile` / `preview` and similar calls all fail with `CLI_TIMEOUT`.

### 3. Add the MCP Config

Add the block below to your editor's MCP config file and replace both paths with your own **absolute paths**.

macOS:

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

Windows (escape `\` as `\\` in JSON):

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

- On machines where port 9222 is permanently held by Chrome, add `"WECHAT_CDP_PORT": "9333"` to `env`.
- Name the server `wechat-devtools-mcp`. DevTools 2.x registers its own MCP as `wechat-devtools`, and the two would clash.

<details>
<summary><b>Linux (community AppImage / unpacked tree)</b></summary>

Tencent does not publish DevTools for Linux; what is supported here is the community Electron build, verified on 2.02.2609250 and 2.02.2612010. Personal agents such as **Muse** and **Grok Bot** run on a cloud Linux computer of their own, so DevTools and this project can be installed there by following this section (tested on Muse). The config looks like the macOS one, with these differences:

- **CLI path**: `WECHAT_DEVTOOLS_CLI` may point at the AppImage, at an unpacked tree, or at `bin/wechat-devtools-cli` inside one. When unset, the server looks for `wechat-devtools-cli` on `PATH`, then `/opt/wechat-devtools-appimage/wechat-devtools.AppImage`, `/opt/wechat-devtools/`, `/usr/bin`, `/usr/local/bin`, `~/.local/bin` and `~/Applications`.
- **An AppImage is unpacked first**: the first call extracts it to `~/.cache/wechat-devtools-mcp/appimage/` and is noticeably slower. An upgraded AppImage is extracted again automatically; old trees can be deleted by hand. If you already have an unpacked tree, point `WECHAT_DEVTOOLS_ROOT` at it to skip extraction.
- **Service port**: same as step 2. If you cannot reach the settings UI, set `WECHAT_LINUX_ENABLE_SERVICE_PORT=1` and the server turns it on when it launches the IDE.
- **No CDP**: `open` starts the IDE in full mode through the CLI and ignores `cdp_enabled` (launching directly with a CDP port lands in liteMode, where neither the automator nor screenshots work). `wechat_inspector(action='cdp')` is unavailable, so use `action='console'` for logs; the automator, screenshots and compile are unaffected.
- **Automation needs a real AppID**: see Prerequisites. With the tourist AppID only `open` / `compile` / `status` / `is_login` work.

</details>

<details>
<summary><b>Config file locations and differences per editor</b></summary>

- **Claude Code** (per project): `.mcp.json` in the repo root
- **Claude Desktop**: `claude_desktop_config.json`
- **Antigravity**: `mcp_config.json`
- **Kiro**: `~/.kiro/settings/mcp.json`. Optionally add an auto-approve list to the server entry:

  ```json
  "autoApprove": [
    "wechat_ide", "wechat_build", "wechat_automator", "wechat_inspector",
    "wechat_screenshot", "wechat_navigate", "wechat_file"
  ]
  ```

- **Trae ≥ 1.3**: AI panel → Settings → MCP → Manual, or edit the config file directly. Chat must use the **Builder with MCP** agent.
  - Windows: `%APPDATA%\Trae\User\globalStorage\mcp.json`
  - macOS: `~/Library/Application Support/Trae/User/globalStorage/mcp.json`
- **Cursor / VS Code**: add a server in the MCP panel with Name `wechat-devtools-mcp`, Command `uvx wechat-devtools-mcp`, and the same environment variables.
- **OpenAI Codex**: `~/.codex/config.toml`

  ```toml
  [mcp_servers.wechat-devtools-mcp]
  command = "uvx"
  args = ["wechat-devtools-mcp"]

  [mcp_servers.wechat-devtools-mcp.env]
  WECHAT_DEVTOOLS_CLI = "/Applications/wechatwebdevtools.app/Contents/MacOS/cli"
  WECHAT_PROJECT_PATH = "/Users/you/Projects/mini-app"
  ```

  Windows paths need `\` escaped as `\\` here too.

**A macOS desktop editor cannot find `uvx` / `node`**: editors launched from an icon do not inherit the terminal PATH. Change `command` to the absolute path `/opt/homebrew/bin/uvx` and add to `env`:

```json
"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
"NODE_PATH": "/opt/homebrew/bin/node"
```

</details>

### 4. Install the Skill (Required)

```bash
npx -y skills add WaterTian/wechat-devtools-mcp/.agents/skills/wechat-devtools
```

For clients without `npx skills` (e.g. Trae), copy this repo's `.agents/skills/wechat-devtools/` into your Mini Program project's `.agents/skills/`.

The Skill provides 10 SOPs, a full action reference for all 7 tools, a progressive CDP strategy and a troubleshooting table; see [SKILL.md](./.agents/skills/wechat-devtools/SKILL.md).

### 5. Self-check

Call `wechat_ide(action='status')` once from your editor and make sure these match before starting:

| Field | Expected | Otherwise |
|-------|----------|-----------|
| `cli_exists` | `true` | Check `WECHAT_DEVTOOLS_CLI` |
| `project_exists` | `true` | Check `WECHAT_PROJECT_PATH` |
| `node_available` | `true` | Install Node.js ≥ 18 |
| `service_port_enabled` | `true` | See step 2 |
| `cdp_port_occupant.kind` | `none` or `ide` | `foreign` means another browser holds the port; set `WECHAT_CDP_PORT=9333` |
| `skill_version` | equals `mcp_version` | Re-run step 4 |

Preview, upload and automation also need DevTools to be logged in: call `wechat_ide(action='is_login')` as well, and scan the QR code from `wechat_ide(action='login')` when it returns `logged_in: false`.

### Upgrading

```bash
uv tool install wechat-devtools-mcp --force --refresh
uvx --refresh wechat-devtools-mcp --version
```

- `--refresh` bypasses the index cache; without it an old version may come back. Clients configured with `uvx` reuse the cached environment and **do not upgrade on their own**, hence the second command.
- After upgrading, restart the editor (to stop the old MCP process) and re-run step 4 to update the Skill.
- If an older version was installed with `pip install`, run `pip uninstall wechat-devtools-mcp` first; the pip path shadows uv's.

## Tools

| Tool | Purpose and actions / key params |
|------|----------------------------------|
| `wechat_ide` | IDE lifecycle and diagnostics<br>`open` `login` `is_login` `close` `quit` `status` `devices` `set_device` |
| `wechat_build` | Build and publish<br>`compile` `preview` `upload` `build_npm` `cache_clean` |
| `wechat_automator` | Automation and runtime queries<br>`start` `tap` `input` `element_info` `set_data` `call_method` `call_wx` `mock_wx` `evaluate` `page_stack` `page_data` `system_info` `storage` |
| `wechat_inspector` | Runtime log capture<br>`console` `cdp` |
| `wechat_screenshot` | Stitched long-page screenshots; a labelled side-by-side sheet from several screenshots<br>`full_page` `page_path` `scroll_top` `wait_for_selector` `action='compare'` |
| `wechat_navigate` | Navigate and capture CDP logs<br>`page_path` |
| `wechat_file` | Project file reading<br>`project_info` `list_pages` `read_page` `read_file` |

- Full parameters: [MCP_DOC.md](./MCP_DOC.md).
- When an action hits an automator connection failure it runs `start` once and retries; the result carries `auto_recovered`.
- After a successful `open`, `cdp_port` is reused for the session, so the other tools need not pass it.
- For cloud functions and databases use [CloudBase MCP](https://github.com/TencentCloudBase/CloudBase-AI-ToolKit).

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `WECHAT_DEVTOOLS_CLI` | Absolute path to the DevTools CLI (**required**; optional on Linux when auto-discovery finds it) | — |
| `WECHAT_PROJECT_PATH` | Absolute path to the default project root (**required**) | — |
| `WECHAT_CLI_TIMEOUT` | CLI timeout in seconds | `30` |
| `WECHAT_CDP_PORT` | CDP debugging port. Set to `9333` when 9222 is held by Chrome | `9222` |
| `WECHAT_AUTOMATOR_READY_TIMEOUT` | Seconds `start` waits for the automator's first answer; raise it for large projects on cold start | `45` |
| `NODE_PATH` | Node.js executable | `node` |
| `WECHAT_IDE_CLIENT_NAME` | Client name used when `devices` / `set_device` ask DevTools for authorization; changing it means authorizing once more | `wechat-devtools-mcp` |
| `WECHAT_LABEL_FONT` | Font file for comparison-sheet labels. A system CJK font is found automatically; set this only if none is found | auto |
| `WECHAT_DEVTOOLS_CLI_TOKEN` | The CLI access token from DevTools "Settings → Security", only needed if you configured one; `devices` / `set_device` pass it along | — |
| `WECHAT_DEVTOOLS_ROOT` | Linux only: an already unpacked community install; when set, the AppImage is not extracted | — |
| `WECHAT_LINUX_ENABLE_SERVICE_PORT` | Linux only: set to `1` to have the server turn the service port on when it launches the IDE | off |

## Muse, Grok Bot and other personal agents

Personal agents such as Muse and Grok Bot come with an always-on cloud Linux computer of their own. WeChat DevTools and this project can be installed right on that machine, and from then on one chat message is enough to have the agent compile, take full-page screenshots, read the logs or inspect every page. Tested on Muse. Similar agents such as Grok Bot, Dots and Hermes Agent install the same way; if you run into a problem, please report it in [Issues](https://github.com/WaterTian/wechat-devtools-mcp/issues).

Send this to your agent:

> Read the README at https://github.com/WaterTian/wechat-devtools-mcp. On your own machine, install WeChat DevTools following the "Linux (community build)" notes, then install wechat-devtools-mcp and its companion Skill following the "For AI Agents" section. When done, send me the login QR code to scan, then call `wechat_ide(action='status')` and tell me the self-check result.

- **Platform**: follow the Linux notes in [step 3](#3-add-the-mcp-config). On a machine without a display, start a virtual one first (Xvfb, for example).
- **Login**: `wechat_ide(action='login', qr_format='image')` returns as soon as the QR image is written; the agent sends it in the chat, you scan it with WeChat, and the agent confirms with `is_login`. On a cloud machine the code takes ten-odd seconds to appear and the login another ten to thirty seconds to take effect after the scan; the agent waits through both instead of issuing a new code. It does not issue a code when DevTools is already logged in.
- **AppID**: automation, screenshots and logs need a real AppID with developer permission, see [Prerequisites](#quick-start).
- **Transport**: stdio, started with `uvx wechat-devtools-mcp`.

## Relationship to the Built-in MCP

The WeChat DevTools 2.x IDE ships a built-in MCP server. This project does not depend on it and works by itself; the two can also be connected to the same agent:

- **When both are connected**: opening a project, compiling, previewing, uploading, tapping and typing can be done by either one, so use one side per operation and do not do it twice. Use this project for long-page screenshots, structured CDP logs and the task-level SOPs, and the built-in MCP for cloud development.
- **Existing 1.06.x (NW.js) installs**: still supported here.
- **Is the built-in MCP available?** Check `official_mcp.available` in `wechat_ide(action='status')`. `true` only means the service is running, not that you are authorized.
- **The built-in MCP needs its own token** (since Stable 2.02.2609240): recopy the MCP config from the IDE's Settings → Security into your agent, or every official tool returns 401. This project does not go through that endpoint and is unaffected.
- **Registration name**: the official bridge is called `wechat-devtools`; this project uses `wechat-devtools-mcp` throughout. The distinction only matters when both servers share one agent.

## FAQ

- **Constant `CLI_TIMEOUT`**: the service port is off, see step 2. `service_port_enabled` in `status` tells you.
- **`CLI_TIMEOUT` from one command only**: DevTools itself is stuck at that step; the message says where it stopped and `cli_output_tail` holds the output before the timeout. Retry once, then restart with `open`. On the Linux community build `preview` hangs at the "Preview" step until the timeout when the login is valid; that is an issue in that build's command line, and automation, screenshots and logs are unaffected.
- **CDP capture fails, or only other web pages show up**: `status` reports `cdp_port_occupant.kind: foreign`, meaning another browser holds the port. Use `open(cdp_port=9333)` or set `WECHAT_CDP_PORT`; the other tools then reuse the port without being told.
- **Automator port 9420 unreachable, or `start` returns `verified=false`**: actions run `start` once and retry on their own; `start` waits up to 45 seconds for readiness (`ready_timeout`). If it still fails, check `project_window_open` in `status`: if the window was closed, run `start` again rather than `open`, which restarts the IDE. `null` means it cannot be determined (common on Linux, where there is no CDP); `project_window_open_note` says why.
- **`start` returns `APPID_INVALID`**: DevTools rejected the project's AppID. The tourist AppID and an empty AppID cannot start automation; switch to a real AppID you have developer access to, then `open` and `start` again. Retrying does not help.
- **`start` returns `APPID_CHECK_FAILED`**: DevTools could not finish checking the AppID, usually because its own network request failed (the message carries the underlying error, such as `aborted`). The AppID itself is fine. `start` has already retried; check the machine's network and proxy and the login state, then `start` again.
- **After `start`, the editor and debugger are gone and only a small always-on-top simulator window is left**: since DevTools 2.02.2612010, enabling automation switches the project window to a simulator-only lite window (`project_window_mode` is `lite` in `status`). Automation, logs and screenshots keep working. Click the pin in the window's top-right corner to stop it floating on top; if you need the editor, `close` then `open` again (the next `start` switches back to the lite window).
- **Screenshots are small and fine text is hard to read (`low_resolution: true`)**: the simulator is scaled down inside the DevTools window. Make the project window taller and the simulator grows with it; screenshots taken afterwards are sharper, and the window size is remembered. When nobody can touch the window (an unattended agent, for example), the image still works for checking layout; have the agent verify small text with `element_info`.
- **`start` returns `PROJECT_PATH_MISSING` (project directory does not exist)**: the directory that `WECHAT_PROJECT_PATH` or `project_path` points to is missing; the message names the path and where it came from. Use an absolute path; a relative one is resolved against the directory the server was started in.
- **`compile` / `preview` / `upload` say DevTools needs a login**: the login has expired; scan the QR code from `wechat_ide(action='login')` again and retry (add `force_relogin=true` if it answers that DevTools is already logged in). Possible causes: a new login was started on this machine and never scanned — the old login ends as soon as the code is issued; or the same WeChat account logged in to DevTools on another machine, which signs this one out. If two machines take turns, give each its own account.
- **`devices` / `set_device` return `CLIENT_AUTH_REQUIRED`**: on first use DevTools shows an "MCP client authorization" window. Click Allow once and retry; it does not ask again.
- **The comparison sheet has no device labels**: no usable CJK font was found on this machine (`labels_drawn: false`), so the sheet is produced without labels. Point `WECHAT_LABEL_FONT` at a font file.
- **`AUTOMATOR_NOT_RUNNING`**: the automator port is unreachable; run `wechat_automator(action='start')` first. `cli_output_tail` in the result is the raw CLI output.
- **Garbled Chinese or `UnicodeDecodeError` on Windows**: add `"PYTHONIOENCODING": "utf-8"` to `env`.
- **Old version still runs after installing**: follow [Upgrading](#upgrading); `mcp_version` in `status` is the final word. ≤ 0.9.10 is incompatible with mcp SDK ≥ 2.0 (`ModuleNotFoundError: mcp.server.fastmcp`) and must be upgraded to ≥ 0.9.11.
- **Odd tool behaviour on IDE 2.x**: the registration name clashes with the official `wechat-devtools`; use `wechat-devtools-mcp`.
- **The CDP port is not listening after `open` on Linux**: expected. The community build's full mode cannot run CDP at the same time; see the Linux notes in step 3.

## For AI Agents

When installing or using this project on a user's behalf, work in this order:

1. Install: `uv tool install wechat-devtools-mcp`. Install `uv` first if it is missing, and confirm Node.js ≥ 18.
2. Ask the user for two **absolute paths** (the DevTools CLI and the Mini Program project root). Do not guess.
3. Write the MCP config, see [step 3](#3-add-the-mcp-config). The server name is always `wechat-devtools-mcp`.
4. Install the Skill, see [step 4](#4-install-the-skill-required). **Read [SKILL.md](./.agents/skills/wechat-devtools/SKILL.md) before calling any tool**: how to combine tools and how to recover from failures is all there.
5. Ask the user to enable the service port in DevTools (step 2; only a human can do this).
6. Call `wechat_ide(action='status')` and check every row of the [self-check table](#5-self-check); then call `wechat_ide(action='is_login')` and, if not logged in, generate the QR code and ask the user to scan it.

| Item | Value |
|------|-------|
| PyPI package and executable | `wechat-devtools-mcp` |
| MCP Registry name | `io.github.WaterTian/wechat-devtools-mcp` |
| Launch command and transport | `uvx wechat-devtools-mcp`, stdio |
| Required environment variables | `WECHAT_DEVTOOLS_CLI`, `WECHAT_PROJECT_PATH` |
| Success response | `{"success": true, "data": {...}, "message": "..."}` |
| Failure response | `{"success": false, "error_code": "...", "message": "...", "hint": "..."}` |
| Workflows (SOPs) | [SKILL.md](./.agents/skills/wechat-devtools/SKILL.md) |
| Parameter and error-code reference | [tool_reference.md](./.agents/skills/wechat-devtools/references/tool_reference.md) |
| Full tool documentation | [MCP_DOC.md](./MCP_DOC.md) |

## Changelog

- **0.9.40** (2026-12-16): QR login on a cloud Linux machine — the wait for the QR code is now 60 seconds (it takes 11–26 seconds there), and a QR file that is already written when the wait times out is handed over; right after a code was issued, `is_login` says to wait instead of issuing a new one (the login takes up to half a minute to take effect); the Skill gains SOP A-1 "QR login".
- **0.9.39** (2026-12-16): `login` returns as soon as the QR code is generated instead of waiting for the scan (the caller could not get the code before); it issues no code when DevTools is already logged in, because starting a new login ends the current one (pass `force_relogin=true` to log in again); a relative screenshot `output_path` resolves against the project directory instead of landing in the package directory.
- **0.9.38** (2026-12-16): `compile` no longer reports a failed preview command as "compiled" — when DevTools prints an error or its last step is marked ✖, `compile` / `preview` / `upload` all fail and say which step it stopped at; an expired login is recognised in both its Chinese and English wording, with a note that logging in on another machine with the same WeChat account signs this one out; opaque `[object Object]` errors are no longer relayed verbatim.
- **0.9.37** (2026-12-16): a command-line timeout now returns `CLI_TIMEOUT` (it used to come back as `UNKNOWN_ERROR`), says which step DevTools stopped at and keeps the output printed before the timeout; an `is_login` timeout is no longer reported as "not logged in"; a successful `login` says "logged in".
- **0.9.36** (2026-12-16): `wechat_screenshot(action='compare')` lays several screenshots side by side in one labelled sheet (CJK labels drawn with a system font), and the multi-device SOP ends with it; `is_login` now reads the real login state instead of reporting "logged in" whenever the command ran; project paths are resolved to absolute paths, and `start` retries network failures however DevTools reports them.
- **0.9.35** (2026-12-16): `upload` no longer reports success when DevTools printed an error and uploaded nothing (same check for `preview` / `build_npm` / `cache_clean`); output paths under a symlinked directory such as `/tmp` on macOS now work; screenshots return the page they actually captured and fail if the page changed mid-capture; the low-resolution notice is given in full once per session.

Older versions and full per-version notes: [CHANGELOG_EN.md](./CHANGELOG_EN.md).

## References

- Questions and suggestions: [Issues](https://github.com/WaterTian/wechat-devtools-mcp/issues) · [Discussions](https://github.com/WaterTian/wechat-devtools-mcp/discussions)
- [WeChat DevTools CLI](https://developers.weixin.qq.com/miniprogram/dev/devtools/cli.html)
- [Mini Program Automation SDK](https://developers.weixin.qq.com/miniprogram/dev/devtools/auto/quick-start.html)
- License: MIT
[![io.github.WaterTian/wechat-devtools-mcp — listed on Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-watertian-wechat-devtools-mcp?utm_source=badge)
