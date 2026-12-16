# wechat-devtools-mcp 工具参数完整参考 (v0.9.40)

> `SKILL.md` 的扩展参考：7 个聚合工具的全部参数、action 与返回字段，均对照源码核对。SOP 流程见 `SKILL.md`。

统一返回信封：

```json
{"success": true,  "data": {...}, "message": "操作描述"}
{"success": false, "error_code": "PARAM_MISSING", "message": "...", "hint": "修复建议"}
```

失败时可能追加顶层字段（如 `open` 的 `startup_errors`、`compile` 的 `fatal_errors`）。`error_code` 见 [第 8 节](#8-错误码速查表)。

> 必须开启开发者工具服务端口：`设置 → 安全设置 → 服务端口`。未开启则所有 CLI 操作报 `CLI_TIMEOUT`。

## 目录

1. [wechat_ide](#1-wechat_ide)
2. [wechat_build](#2-wechat_build)
3. [wechat_automator](#3-wechat_automator)
4. [wechat_inspector](#4-wechat_inspector)
5. [wechat_screenshot](#5-wechat_screenshot)
6. [wechat_navigate](#6-wechat_navigate)
7. [wechat_file](#7-wechat_file)
8. [错误码速查表](#8-错误码速查表)

云函数 / 云数据库请用 [CloudBase MCP](https://github.com/TencentCloudBase/CloudBase-AI-ToolKit)，本 MCP 不提供云开发工具。

---

## 1. wechat_ide

IDE 生命周期管理。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `action` | string | 必填 | `open` / `login` / `is_login` / `close` / `quit` / `status` / `devices` / `set_device` |
| `device` | string | null | `set_device` 必填：模拟器机型名称，须与 `devices` 返回的 `name` 完全一致（如 `iPhone 17`、`iPhone Duo 外`） |
| `project_path` | string | `WECHAT_PROJECT_PATH` | 项目根目录绝对路径，`open` / `close` 使用 |
| `appid` | string | null | 覆盖 project.config.json 的 AppID，`open`（`cdp_enabled=false`）时透传 CLI |
| `port` | int | null | IDE HTTP 服务端口，多实例时使用 |
| `lang` | string | null | 界面语言 `en` / `zh` |
| `cdp_enabled` | bool | `true` | `open` 时是否带 CDP 调试端口启动 |
| `cdp_port` | int | `WECHAT_CDP_PORT` 或 `9222` | CDP 端口。`open` 前会检查端口上是谁：被别的浏览器占着直接报错（`cdp_port_occupant`），不杀 IDE。`open` 成功后记住该端口，同会话 `wechat_inspector` / `wechat_navigate` / `wechat_build(compile)` 不传即沿用 |
| `qr_format` | string | `terminal` | `login` 二维码格式：`terminal` / `image` / `base64` |
| `qr_output` | string | null | `login` 二维码输出文件，相对路径按项目目录解析；`qr_format='image'` 时留空存到 `<project_path>/screenshots/login_qr_<时间戳>.png` |
| `force_relogin` | bool | false | `login` 时已登录也重新出码（会让现有登录立刻失效）。只在 `is_login` 显示已登录、但 `preview` / `upload` / `start` 仍报需要登录时用 |
| `wait_for_scan` | bool | false | `login` 等到扫码确认才返回（最长 120 秒）。默认二维码一生成就返回 |
| `result_output` | string | null | `login` 结果输出文件（透传 CLI `--result-output`） |

### action 说明

| action | 行为 | 返回 `data` |
|--------|------|-------------|
| `open` | `cdp_enabled=true`：kill 已运行的 IDE，带 `--remote-debugging-port` 重启。IDE 2.x 为两步式：等 CDP 端口与 IDE 服务端口都监听后再由 CLI 打开项目（1.x 直接透传 `--project`）。随后等小程序 target 出现，采集 3 秒 CDP 日志做启动健康检查，有 error 即返回 `success:false` + `startup_errors` + `cdp_summary`。`cdp_enabled=false`：只执行 `cli open`，不重启 IDE。Linux 社区版始终只执行 `cli open`（完整模式），忽略 `cdp_enabled` | `cdp_enabled`、`cdp_port`、`ide_runtime`（`nwjs` / `electron` / `win32` / `linux`，`win32` 表示 Windows 两个布局探测点都不存在、沿用旧推导；`linux` 时 `cdp_enabled` 恒为 `false`）、`cdp_ready`、`project_opened`（后两者仅 2.x）、`miniprogram_targets_ready`（`false` 时 message 带 ⚠：项目可能没在带 CDP 的实例里打开，先 `start` 试探、不行重试 `open`） |
| `login` | 生成登录二维码，**二维码一出来就返回，不等扫码**：`waiting_for_scan: true`，图片路径在 `qr_output`（`qr_format='image'`），字符画在 `stdout`（`terminal`）。出码本机约 1 秒，云端 Linux（社区版）实测 11 ~ 26 秒，最多等 60 秒；超时返回 `CLI_TIMEOUT`，但此时二维码文件已经写出的话仍返回成功并带 `qr_unconfirmed: true` 与 `qr_file_age_s`（照常交给用户扫，扫不了再重新出码）。把二维码交给用户扫，确认后用 `is_login` 看结果——扫码到生效要十几秒到半分钟，这期间不要再调 `login`。**已登录时不出码**，返回 `already_logged_in: true`：开发者工具一开始新的登录，现有登录立刻失效，不管有没有人扫；确实要重登传 `force_relogin=true`。`wait_for_scan=true` 改回等到扫码确认才返回（最长 120 秒，超时 `CLI_TIMEOUT`） | `waiting_for_scan` / `qr_output` / `stdout` / `already_logged_in` / `qr_unconfirmed` |
| `is_login` | 查登录态。读的是开发者工具返回的 `{"login": true/false}`（没登录时这条命令同样正常结束，不能按是否成功判断） | `logged_in`、`stdout`；输出里读不到状态时按命令是否成功推断，并带 `login_state_unverified: true`；3 分钟内出过登录二维码而查到未登录时带 `login_qr_issued_s_ago`，`message` 提醒先等 10 ~ 20 秒再查、别马上重新 `login` |
| `close` | 关闭项目窗口，不退出 IDE | `{}` |
| `quit` | 退出 IDE 进程，并等进程真正消失（macOS pgrep / Windows tasklist 轮询，上限 10s） | `exited: true/false`（判断不了时为 `null`） |
| `devices` | 查询模拟器机型列表与当前机型。走开发者工具自带的 `wechatide` 命令，需 2.02.2612010+；IDE 没在运行时会被拉起并打开项目窗口（约 5s）。客户端名（默认 `wechat-devtools-mcp`，可用环境变量 `WECHAT_IDE_CLIENT_NAME` 改）首次使用要用户在开发者工具里点一次「允许」，未授权时返回 `CLIENT_AUTH_REQUIRED`。在开发者工具「设置 → 安全」里配了 CLI 访问令牌的，把它设到环境变量 `WECHAT_DEVTOOLS_CLI_TOKEN` | `current`（当前机型名）、`total`、`devices[{name, os, desc}]`、`presets[{name, kind, available}]`（多机型巡检的 8 个代表机型，`available` 表示这版 IDE 的机型列表里有没有） |
| `set_device` | 切换模拟器机型（约 3s）。**切换后小程序重启回启动页，之前的页面栈没有了**；机型选择会被 IDE 记住，用完要切回。automator 在跑时会等到模拟器上报新机型（上限 10s，实测约 2s） | `device`、`changed`（已是该机型时为 `false`，不重启）、`restarted`、`ready`（`true` 已就绪 / `false` 超时未上报 / `null` automator 没在运行无法判断）、`ready_after_ms`（等到就绪用了多久，机型之间有快慢属正常，不代表问题）。机型名不存在返回 `DEVICE_NOT_FOUND` 并附 `available_devices` |
| `status` | 环境诊断，只读。另探测当前生效 CDP 端口上是谁、项目窗口是否活着、项目内 skill 副本版本 | 见下例；另有 `cdp_port`（生效值）、`cdp_port_default`、`cdp_port_session`、`cdp_port_occupant{listening, kind: ide/foreign/empty/none, browser, sample, miniprogram_targets}`、`project_window_open`（CDP 端口上是 IDE 时按小程序 target 数判断，否则看 automator 端口是否在监听；都判断不了为 `null`，原因在 `project_window_open_note`）、`project_window_open_via`（`cdp` / `automator_port`）、`project_window_mode`（`lite` 精简窗口，只有模拟器 / `full` 完整窗口；CDP 端口上不是开发者工具时为 `null`，项目窗口开着时另附 `project_window_mode_note` 说明原因。开发者工具 2.02.2612010 起开启自动化后都是 `lite`，此时 message 会说明）、`skill_version`（读不到为 `null`；与 `mcp_version` 不一致时 message 带提示） |

### `status` 返回示例

```json
{
  "success": true,
  "data": {
    "mcp_version": "0.9.40",
    "cli_path": "/Applications/wechatwebdevtools.app/Contents/MacOS/cli",
    "cli_exists": true,
    "project_path": "/Users/me/Projects/mini-app",
    "project_exists": true,
    "node_available": true,
    "node_path": "/opt/homebrew/bin/node",
    "service_port_enabled": true,
    "ide_port": 11071,
    "official_mcp": {"available": true, "port": 11071, "running": true, "sessions": 0},
    "cdp_port": 9333,
    "cdp_port_default": 9222,
    "cdp_port_session": 9333,
    "cdp_port_occupant": {"listening": true, "kind": "ide", "browser": "Chrome/136.0.7103.177", "sample": ["webview http://127.0.0.1:16587/__pageframe__/pages/home/index"], "miniprogram_targets": 2},
    "project_window_open": true,
    "project_window_open_via": "cdp",
    "project_window_mode": "lite",
    "skill_version": "0.9.40",
    "project_name": "mini-app",
    "appid": "wx1234567890",
    "lib_version": "3.8.0"
  },
  "message": "状态正常。检测到开发者工具内建 MCP 服务（2.x，端口 11071）：……"
}
```

- `service_port_enabled`：读 IDE 落盘的状态文件，`null` 表示读不到，不等于关闭。
- `official_mcp`：对 `http://127.0.0.1:<ide_port>/mcp/heartbeat` 做一次只读探测，不发 `initialize`。1.06、IDE 未启动或端口漂移时 `available: false`。
- `project_name` / `appid` / `lib_version` 仅在项目目录存在且有 project.config.json 时出现。

---

## 2. wechat_build

构建与发布。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `action` | string | 必填 | `compile` / `preview` / `upload` / `build_npm` / `cache_clean` |
| `project_path` | string | `WECHAT_PROJECT_PATH` | 项目根目录 |
| `version` | string | null | `upload` 必填，如 `1.0.0` |
| `desc` | string | null | `upload` 版本描述 |
| `qr_format` | string | `base64` | `preview` 二维码格式：`terminal` / `base64` |
| `qr_output` | string | null | `preview` 二维码文件。相对路径相对 `project_path` 解析，父目录自动创建；路径里的符号链接会先解析成真实路径（开发者工具不接受父目录是符号链接的输出路径，如 macOS 的 `/tmp`） |
| `info_output` | string | null | `preview` / `upload` / `compile` 的信息 JSON 文件，解析规则同上 |
| `compile_condition` | string | null | `preview` 自定义编译条件，JSON 字符串，键为 `pathName`（页面路径，分包页可用）与 `query`，如 `{"pathName":"packageX/detail/index","query":"id=123"}`。对 tabBar 页可能被路由守卫覆盖 |
| `compile_type` | string | null | `miniprogram` / `plugin` |
| `clean_type` | string | `compile` | `cache_clean` 类型：`storage` / `file` / `compile` / `auth` / `network` / `session` / `all` |
| `cdp_port` | int | 沿用 `open` 的端口 | `compile` 采集 WXML 运行时错误用。不传则沿用本会话 `open` 的端口（再退到 `WECHAT_CDP_PORT` / 9222） |
| `port` | int | null | IDE HTTP 服务端口 |
| `lang` | string | null | 界面语言 |

### action 说明

| action | 行为 | 返回 `data` |
|--------|------|-------------|
| `compile` | 触发编译，按行分类 stderr 为 errors / warnings / status（进度指示与 Node 弃用提示已跳过）；再采集 3 秒 CDP 提取 `wxml_errors`；成功后若默认端口 9420 在监听，则清掉 daemon 旧连接并做 WS 级健康检查。CLI 返回 0 但 stderr 命中端口占用等致命模式时降级为失败并返回 `fatal_errors` | `compiled`、`errors`、`warnings`、`status`、`compile_info`、`project`、`wxml_errors`、`npm_warning`（miniprogram_npm 缺失或早于 node_modules）、`cdp_skipped`（CDP 端口被别的浏览器占着时跳过采集）、`automator_reconnected`、`automator_verified`、`reconnect_attempts`、`reconnect_error`、`port_changed`、`old_port`、`new_port` |
| `preview` | 生成预览二维码，需已登录 | `stdout`、`qr_output`、`qr_output_mtime`、`qr_stale_warning`（二维码文件 mtime 未变，bundle 可能没刷新）、`info_output` |
| `upload` | 上传到微信后台，生产操作 | `version`、`stdout`、`info_output`（传了才有，已解析的绝对路径） |
| `build_npm` | 构建 npm 依赖。新增或更新依赖后必须执行 | `{}` |
| `cache_clean` | 清缓存，`all` 慎用 | `clean_type` |

### `compile` 返回示例

```json
{
  "success": true,
  "data": {
    "compiled": true,
    "errors": [],
    "warnings": ["pages/index/index.wxml: 属性 wx:key 应使用唯一标识符"],
    "status": ["✓ compile success"],
    "compile_info": {},
    "project": "/Users/me/Projects/mini-app",
    "wxml_errors": [],
    "automator_reconnected": true,
    "automator_verified": true,
    "reconnect_attempts": 1,
    "port_changed": false
  },
  "message": "编译成功。 automator 已自动重连并验证就绪。"
}
```

自动重连只针对默认 9420。用了非默认 `auto_port` 的话 compile 后自行调一次 `start`。

CDP 端口上若是别的浏览器（典型：常驻 Chrome 占着 9222），`compile` 跳过 WXML 运行时错误采集并返回 `cdp_skipped`（message 带 ⚠）；`wechat_navigate` 照常跳转但不采日志并返回 `cdp_warning`；`wechat_inspector(cdp)` 直接报错。三者都提示用 `open(cdp_port=9333)` 重开。

---

## 3. wechat_automator

自动化交互与运行时查询，13 个 action。先调 `start` 开启自动化端口，整个会话一次。

**失联自动恢复**：除 `start` 外的动作遇到连接类失败（`Failed connecting to ws://`、健康检查耗尽、`连接失败`）会自动跑一次 `start`（`cli auto` 会把被关掉的项目窗口重新打开），verified 后重试一次，成功时 `data.auto_recovered = {ready_after_ms, cli_attempts}`、message 前缀「automator 已自动恢复」。动作执行中断线（`Connection closed`）或 daemon 超时只对只读动作（`page_data` / `page_stack` / `element_info` / `system_info` / `storage`）重试，`tap` / `input` / `call_method` 等不重试以免重复触发。`wechat_navigate` / `wechat_screenshot` 同样自动恢复。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `action` | string | 必填 | 见下表 |
| `auto_port` | int | `9420` | 自动化端口 |
| `project_path` | string | `WECHAT_PROJECT_PATH` | `start` 使用 |
| `auto_account` | string | null | `start` 指定测试账号 openid |
| `ready_timeout` | int | `45` | `start` 等待 automator 首次应答的总秒数（环境变量 `WECHAT_AUTOMATOR_READY_TIMEOUT` 可改默认），范围 5~180；大项目冷启动可加大 |
| `selector` | string | null | CSS 选择器，`tap` / `input` / `element_info` 必填 |
| `value` | string | null | `input` 必填 |
| `style_prop` | string | null | `element_info` 可选，取指定 CSS 属性 |
| `data_json` | string | null | `set_data` 必填，JSON 对象字符串 |
| `method` | string | null | `call_method` / `call_wx` / `mock_wx` 必填 |
| `args_json` | string | null | JSON 数组：`call_method` / `call_wx` 的参数，或 `evaluate(fn_source)` 的入参 |
| `result_json` | string | null | `mock_wx` 必填，Mock 返回值 JSON |
| `fn_source` | string | null | `evaluate` 推荐入口：完整函数源码 |
| `expression` | string | null | `evaluate` 兼容入口：单个表达式。与 `fn_source` 二选一，同时给以 `fn_source` 为准 |
| `key` | string | null | `storage` 指定 key，不传列出全部 |
| `expected_path` | string | null | `page_data` 期望页面路径，传入后最多轮询 10 次（300ms 间隔）等页面匹配 |

### action 说明

| action | 行为 | 返回 `data` |
|--------|------|-------------|
| `start` | 端口上已有应答中的 automator 时直接复用、不重跑 `cli auto`（返回 `reused: true`、`cli_attempts: 0`；`project_verified` 表示已按 AppID 核对是同一项目，读不到为 `false`；传了 `auto_account` 不复用）。否则执行 `cli auto`，再做 TCP 与 WS 两级验证。端口不监听时重跑 `cli auto`（最多 3 轮，间隔 3s；纯 CLI open 后窗口未加载完会假成功）；WS 级按截止时间轮询（默认 45s，每次失败清掉缓存连接后 1s 再探；静默超过 15s 自动再跑一次 `cli auto`，真机上第二次 `cli auto` 7s 即活）——`cli auto` 后 WS 2.4s 即可连，但小程序要约 7~11s 才首次应答 | 就绪：`port`、`verified: true`、`tcp_ready`、`ws_ready`、`verify_attempts`、`ready_after_ms`、`cli_attempts`，能从 CDP 端口判断时另有 `project_window_mode`（`lite` / `full`；刚跑过 `cli auto` 且为 `lite` 时 message 会说明项目窗口已换成精简窗口）。未就绪：`verified: false`、`waited_ms`、`ready_timeout_s`、`retry_after_ms: 3000`、`hint`（先重试 `start`，`open` 是最后手段）。3 轮后端口仍不监听则失败并附恢复 hint |
| `tap` | 点击元素 | `selector` |
| `input` | 输入文本 | `selector`、`value` |
| `element_info` | 元素信息 | `element{tagName, text, wxml, size, offset, style?}` |
| `set_data` | 热更新当前页 data，无需重编译 | `path`、`updated_keys` |
| `call_method` | 调用当前页方法 | `method`、`return_value`、`path`。失败时 message 附当前页面路径 |
| `call_wx` | 调用 `wx.<method>`。同步返回的 API（`*Sync`、`create*`、`*Manager`，以及 `getSystemSetting` / `getAppBaseInfo` / `getWindowInfo` / `getDeviceInfo` / `getAppAuthorizeSetting` / `getMenuButtonBoundingClientRect` / `canIUse` 等）自动改经 evaluate 直调并返回 `sync: true`；否则 automator 的 `callWxMethod` 会等一个永远不来的回调、固定 10s 超时。白名单外的同步 API 超时时 hint 指向 `evaluate` 直调 | `method`、`return_value`、`sync?` |
| `mock_wx` | Mock `wx.<method>` 返回值，当前会话有效 | `method` |
| `evaluate` | 逻辑层执行 JS | `result`、`mode`、`hint?` |
| `page_stack` | 页面栈 | `depth`、`pages` |
| `page_data` | 当前页 data | `path`、`data`；不匹配 `expected_path` 时加 `path_mismatch: true`、`warning` |
| `system_info` | `wx.getSystemInfo` 等价 | `system_info` |
| `storage` | 本地缓存 | 传 `key`：`key`、`value`；不传：`keys`、`current_size`、`limit_size` |

### `evaluate` 说明

推荐 `fn_source`，与官方 `automation_evaluate(fnSource, args)` 同构。函数在小程序 AppService 内以 `page.evaluate(fn, ...args)` 执行，函数体写几条语句、要不要 `return` 都由调用方决定：

```json
{"action": "evaluate",
 "fn_source": "function(url){ const p = getCurrentPages(); wx.reLaunch({url}); return p.length }",
 "args_json": "[\"/pages/index/index\"]"}
```

`expression` 只传单个表达式，如 `getApp().globalData.userInfo`。多语句会退回语句模式（全部执行），没有 `return` 时 `result` 为 `null` 并附 `hint`；字符串字面量里的分号不受影响。

`mode` 取值：`function`（fn_source）/ `expression`（单表达式）/ `statement`（退回语句模式）。

### `mock_wx` 常用模板

| 场景 | method | result_json |
|------|--------|-------------|
| 支付成功 | `requestPayment` | `{"errMsg":"requestPayment:ok"}` |
| 弹窗确认 | `showModal` | `{"confirm":true,"cancel":false,"errMsg":"showModal:ok"}` |
| 定位 | `getLocation` | `{"latitude":23.1,"longitude":113.3,"errMsg":"getLocation:ok"}` |
| 用户信息 | `getUserProfile` | `{"userInfo":{"nickName":"测试用户"},"errMsg":"getUserProfile:ok"}` |
| 网络超时 | `request` | `{"errMsg":"request:fail timeout"}` |

---

## 4. wechat_inspector

运行时日志采集。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `action` | string | 必填 | `cdp` / `console` |
| `duration` | int | `10` | 采集秒数，1~120 |
| `cdp_port` | int | 沿用 `open` 的端口 | `cdp` 用；不传则沿用本会话 `open` 的端口 |
| `detail_level` | string | `concise` | `cdp` 用：`concise` 只回 errors + warnings，`full` 全量 |
| `max_logs` | int | `50` | `cdp` 用，1~500，超出 `summary.truncated: true` |
| `auto_port` | int | `9420` | `console` 用 |
| `log_type` | string | `all` | `console` 用：`all` / `console` / `exception` |
| `tap_selector` | string | null | `console` 采集期间自动点击的元素 |
| `tap_delay` | int | `500` | 点击延迟毫秒 |

### action 说明

| action | 来源 | 特点 | 返回 `data` |
|--------|------|------|-------------|
| `cdp` | CDP 端口，连接 pageframe（渲染层）与 appservice（逻辑层）target | `Console.enable` 会回放缓冲区，采集开始前的消息也能拿到。已过滤 `[system]`、`WAService.js`、`WAWebview.js` 与 IDE 外壳页；同级别同文本去重 | `summary{total, errors, warnings, info, truncated}`、`logs[{level, message, source, timestamp, hint?}]` |
| `console` | automator 端口事件监听 | 只收连接建立后的事件。`duration < 6` 且 `log_type` 含异常时返回 `duration_warning` | `summary{total, errors, warnings, exceptions}`、`console_logs`、`exceptions`、`port`、`duration` |

### `cdp` 返回示例

```json
{
  "success": true,
  "data": {
    "summary": {"total": 15, "errors": 2, "warnings": 5, "info": 8, "truncated": false},
    "logs": [
      {"level": "error", "message": "Component is not found in path \"components/foo/foo\"", "source": "pages/index/index", "timestamp": "2026-09-03T10:00:01.234Z"},
      {"level": "warning", "message": "无效的 app.json [\"sharePolicy\"]", "source": "ide:///extensions/inject/documentstart/index.js", "timestamp": "2026-09-03T10:00:01.567Z"}
    ]
  },
  "message": "采集 10 秒，发现 2 个错误、5 个警告。"
}
```

`source`：渲染层为页面路径，逻辑层统一为 `appservice`，其余为原始 URL。`message` 含 `[object Object]` 时附 `hint` 建议改用 `evaluate` 取完整返回值。

---

## 5. wechat_screenshot

模拟器截图，默认滚动拼接长图，保存为 PNG。前提：已 `start`。`action='compare'` 时不截图，而是把几张已有的截图拼成对比图（见本节末尾），不需要 `start`。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `action` | string | `capture` | `capture` 截图 / `compare` 拼对比图 |
| `output_path` | string | null | 留空存到 `<project_path>/screenshots/screenshot_<时间戳>.png`（`compare` 为 `compare_<时间戳>.png`）；相对路径按项目目录解析；父目录自动创建 |
| `auto_port` | int | `9420` | 自动化端口 |
| `overlap` | int | `50` | 分段重叠像素 |
| `full_page` | bool | `true` | `false` 只截当前视口 |
| `scroll_top` | int | null | 截图前滚动到的逻辑像素位置，配合 `full_page=false` |
| `page_path` | string | null | 当前页不匹配时先跳转 |
| `wait_for_selector` | string | null | 截图前先等该选择器的元素出现；超时仍照常截图 |
| `wait_timeout_ms` | int | `5000` | `wait_for_selector` 的最长等待（毫秒），100 ~ 30000 |
| `images` | string[] | null | `compare` 必填：2 ~ 12 张截图的路径，按顺序从左到右、从上到下排；相对路径按项目目录解析 |
| `labels` | string[] | null | `compare`：每张图上方的标注，数量须与 `images` 一致，可以写中文；不给就用文件名 |
| `column_width` | int | `360` | `compare`：每张图缩放到的宽度（像素），120 ~ 1080 |
| `max_height` | int | `2000` | `compare`：每张图最多保留的高度（缩放后的像素），超出的裁掉并在底部渐隐；`0` 不裁 |
| `columns` | int | null | `compare`：每行几张（1 ~ 8）。默认最多 4 张并让各行尽量一样多（8 张排 4 + 4，5 张排 3 + 2） |
| `title` | string | null | `compare`：顶部一行标题（最多 80 字），建议写页面名或路径 |

### 返回示例

```json
{
  "success": true,
  "data": {
    "path": "/Users/me/Projects/mini-app/screenshots/screenshot_20260903_230000.png",
    "page": "pages/home/index",
    "width": 724,
    "height": 3004,
    "scale": 1.84,
    "segments": 3,
    "file_size": 1271144,
    "fixed_header": 12,
    "fixed_footer": 155
  },
  "message": "截图成功，共 3 段，已保存至 …。"
}
```

`page` 是实际截到的页面路径。没带 `page_path` 时截的是当前页，而当前页可能已被重启、失联恢复或别的会话换掉，用图前核对这个字段。开拍时与拍完时页面不一致（别的会话在操作同一个开发者工具，或页面自己跳走了）会返回失败并丢弃这张图，不会把混了两个页面的图交回来。

`scale` 是图宽 ÷ 页面逻辑宽（每个逻辑像素对应多少图像像素），读得到就返回。低于 1.5 时另有 `low_resolution: true` 且 `message` 带 ⚠：模拟器在开发者工具窗口里被缩小了（2.02.2612010 的精简窗口默认约 1.24，大屏机型更低），小字和细线可能看不清；有人在电脑前就把项目窗口拉高后重截（模拟器跟着放大，窗口尺寸会被记住），没人能动窗口时照常用图看布局、小字用 `element_info` / `page_data` 核对。完整说明每个服务进程只给一次，之后 `message` 只提示数值，`low_resolution` 字段每次都有。

拼接质量诊断字段只在异常时出现，且 `message` 会带 ⚠：`is_scroll_view_page: true`（只截到视口）、`viewport_covered: true`（视口被弹窗/蒙层等固定浮层占满，只截了当前视口，关掉浮层再截）、`truncated: true`（底部没拍到）、`content_gaps: N`（N 处内容丢失，增大 `overlap`）、`detection_confident: false`（固定头尾识别不可靠）、`height_verified: false`（页面高度只量出一屏、又读不到滚动位置去复核，图可能只是首屏，用 `full_page=false` + `scroll_top` 分段核对）。页面高度量小了、靠滚动探测才拍全时附 `height_source: "scroll_probe"`；开拍前量到只有一屏、拍完第一屏内容才加载出来（小程序刚重启时常见）会重拍并附 `height_source: "remeasured"`。两者都不算警告。`fixed_header` / `fixed_footer` 为识别到的固定区高度（物理像素）。`frame_corner_radius` 出现时表示截到的是带圆角的模拟器机框，成图四角的圆角外已统一涂黑、四边最外 1px 的混色线已去除，值为识别到的圆角半径（物理像素）。

传了 `wait_for_selector` 时返回 `selector_found` 与 `selector_waited_ms`。`selector_found: false` 表示超时未等到：图照常给，但可能是加载中或空状态，`message` 带 ⚠，应核对选择器或用 `page_data` 确认数据。

### `action='compare'`：对比图

把几张截图并排拼成一张：各图等比缩放到同一列宽、顶部对齐，黑色底（与截图四角涂黑的圆角外侧同色），每张图上方一行标注，可加一行总标题。纯图像处理，不连模拟器，8 张长图约 1 秒。

```json
{
  "success": true,
  "data": {
    "path": "/Users/me/Projects/mini-app/screenshots/compare_20261216_120000.png",
    "width": 1520, "height": 2736, "file_size": 2495499,
    "per_row": 4, "rows": 2,
    "labels_drawn": true, "label_font": "PingFang.ttc",
    "images": [
      {"index": 1, "label": "小屏 iPhone 12/13 mini", "source": "…/home-1.png", "shown_height": 1880, "full_height": 1880},
      {"index": 2, "label": "主流 iPhone 17", "source": "…/home-2.png", "shown_height": 2000, "full_height": 2213, "cropped": true}
    ],
    "cropped": 1
  },
  "message": "对比图已生成：8 张图，每行 4 张、共 2 行，已保存至 …。"
}
```

- **标注**用系统自带的中文字体画（macOS 苹方 / 冬青黑 / 华文黑体，Windows 微软雅黑 / 等线 / 黑体，Linux 先问 `fc-match`，再找 Noto CJK / 文泉驿），`label_font` 是用到的字体文件名。标注太长先缩小字号，再截断加「…」。
- **找不到字体**时图照拼、标注不画（不会画成方块），返回 `labels_drawn: false`，`message` 带 ⚠ 并按顺序列出各列是什么；用环境变量 `WECHAT_LABEL_FONT` 指定一个字体文件（`.ttf` / `.otf` / `.ttc`）即可。字体里缺某些字时返回 `missing_glyphs`。
- **裁剪**：缩放后超过 `max_height` 的图只保留上半截，底部渐隐并写明「下方还有 N% 未显示」，该项带 `cropped: true`，顶层 `cropped` 是被裁的张数；要完整长图传 `max_height=0`。
- **格式**：`output_path` 以 `.jpg` / `.jpeg` 结尾存 JPEG（质量 85，约为 PNG 的三分之一大小），否则 PNG。
- 失败：`images` 不足 2 张或 `labels` 数量不对返回 `PARAM_MISSING`；文件不存在或读不了返回 `UNKNOWN_ERROR`，`message` 指出是哪一张。

跳转失败等 JS 侧错误会带 `hint`（如「末尾可能需要 /index」）。fixed / absolute 弹窗蒙层可能拍不到。automator 失联自动恢复后附 `auto_recovered`。

---

## 6. wechat_navigate

跳转到指定页面并同步采集 CDP 日志，适合查 `onLoad` / `onShow` 阶段错误。前提：已 `start`，且项目以 `cdp_enabled=true` 打开。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `page_path` | string | 必填 | 如 `pages/index/index?id=1`，前导 `/` 可省 |
| `wait_ms` | int | `2000` | 跳转后等待毫秒，100~30000 |
| `timeout` | int | `30` | 总超时秒，10~120。实际取 `max(timeout, wait_ms/1000 + 10)` |
| `auto_port` | int | `9420` | 自动化端口 |
| `cdp_port` | int | 沿用 `open` 的端口 | 不传则沿用本会话 `open` 的端口 |
| `detail_level` | string | `concise` | `concise` / `full` |
| `max_logs` | int | `50` | 最大日志条数 |
| `clear_logs` | bool | `true` | 按时间戳过滤跳转前的历史日志 |
| `check_data` | bool | `true` | 带 query 时检查 page_data，超过 70% 字段为空则给 `warning` |
| `project_path` | string | `WECHAT_PROJECT_PATH` | 用于读 app.json 判断 tabBar 页 |

等待时间建议：静态页 1000~2000，含网络请求 3000~5000，含动画或懒加载 5000+。

### 返回示例

```json
{
  "success": true,
  "data": {
    "page": "/pages/detail/detail?id=1",
    "wait_ms": 3000,
    "navigation_method": "reLaunch",
    "cdp_available": true,
    "current_page": {"path": "pages/detail/detail", "query": {"id": "1"}},
    "cdp_logs": {"summary": {"total": 3, "errors": 0, "warnings": 2, "info": 1, "truncated": false}, "logs": []},
    "logs_since": "2026-09-03T10:30:00.000Z",
    "filtered_before_navigation": 232
  },
  "message": "已跳转至 /pages/detail/detail?id=1，发现 0 个错误、2 个警告。（已过滤 232 条历史日志）"
}
```

- `navigation_method`：tabBar 页为 `switchTab`，其余 `reLaunch`。reLaunch 进入的页面云函数调用可能丢上下文，非 tabBar 页优先 `evaluate` + `wx.navigateTo`。
- 跳转后路径不匹配时加 `navigation_mismatch: true`，`message` 给出手动跳转建议。
- 疑似 query 参数名错误时加 `warning`。
- 没有 CDP（Linux 社区版，或开发者工具不是用 `open` 带调试端口启动的）时 `logs_checked: false`，`message` 写明未采集日志、不报错误数；跳转本身不受影响，要看报错用 `inspector(action='console')`，不需要就不用处理。
- CDP 端口被别的浏览器占着时照常跳转，`cdp_available: false` 并加 `cdp_warning`；automator 失联自动恢复后附 `auto_recovered`。

---

## 7. wechat_file

项目文件读取。路径口径统一：先按 `project.config.json` 的 `miniprogramRoot` 解析，再回退项目根。

### 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `action` | string | 必填 | `project_info` / `list_pages` / `read_page` / `read_file` |
| `project_path` | string | `WECHAT_PROJECT_PATH` | 项目根目录 |
| `page_path` | string | null | `read_page` 必填，如 `pages/index/index` |
| `file_path` | string | null | `read_file` 必填，相对路径，如 `app.json` |

### action 说明

| action | 行为 | 返回 `data` |
|--------|------|-------------|
| `project_info` | 读 project.config.json、app.json、app.wxss（前 100 行）、app.js（前 50 行）与项目根一层目录 | `project_path`、`project_config`、`app_config`、`app.wxss`、`app.js`、`directory[{name, type, size 或 children}]`；解析失败给 `project_config_error` / `app_config_error` |
| `list_pages` | app.json 全部页面并检查四件套是否齐全 | `pages[{path, complete, files[{ext, size}], missing}]`、`total` |
| `read_page` | 读页面 wxml / wxss / js / json | `page_path`、`files{文件名: 内容}`、`resolved_base`（云开发项目为 `<proj>/miniprogram`） |
| `read_file` | 读任意文件，最多 800 行 | `file_path`、`resolved_path`、`total_lines`、`content`、`truncated`、`also_found_at`（同名文件在多个根下都有时列出未采用的） |

`project.config.json` / `project.private.config.json` 固定优先取项目根那份。`list_pages` 返回的 `path` 可直接喂给 `read_page`。

---

## 8. 错误码速查表

`error_code` 只有以下 7 种。连接失败、跳转失败、CLI 非零退出等一律 `UNKNOWN_ERROR`，具体原因看 `message` 与 `hint`。

| error_code | 含义 | 处理 |
|------------|------|------|
| `PARAM_MISSING` | 必填参数缺失（如 `selector`、`version`、`evaluate` 缺 `fn_source` / `expression`） | 按 `hint` 补参数 |
| `CLI_NOT_FOUND` | 找不到开发者工具 CLI 或 IDE 主程序 | 检查 `WECHAT_DEVTOOLS_CLI` |
| `PROJECT_PATH_MISSING` | 项目路径未配置；或 `start` 时解析出来的项目目录不存在（`message` 写明路径与来源） | 配置 `WECHAT_PROJECT_PATH` 或传 `project_path`，写绝对路径。相对路径按 MCP 服务的启动目录解析，`~` 与 `$VAR` 会展开 |
| `NODE_NOT_FOUND` | Node.js 不可用 | 安装 Node.js 并加入 PATH |
| `CLI_TIMEOUT` | 开发者工具的命令行在限时内没有返回（一般命令 30 秒，`WECHAT_CLI_TIMEOUT` 可调；编译、预览、上传 120 秒；打开项目 90 秒；`login` 等二维码 60 秒）。`message` 写明停在哪一步，另带 `timeout_s` 与 `cli_output_tail`（超时前的原始输出） | 先看 `status` 的 `service_port_enabled`：服务端口没开时所有命令都会超时。端口开着而只有这一条超时，是开发者工具卡在了那一步：重试一次，仍超时 `wechat_ide(action='open')` 重启 |
| `CDP_PORT_OCCUPIED` | `open` / `inspector cdp` 的 CDP 端口上是别的浏览器（常见：常驻 Chrome 的 9222） | 换 `cdp_port`（如 9333）重试，或设 `WECHAT_CDP_PORT`；`compile` / `navigate` 遇到同样情况不报错、只跳过 CDP 采集并在 `message` 打 ⚠ |
| `APPID_INVALID` | 开发者工具拒绝了项目的 AppID（游客号 `touristappid`、空 AppID、不存在的 AppID）。`start` 以及因它而失败的截图 / navigate / automator 动作都会返回 | 换成有开发者权限的真实 AppID，重新 `open` 再 `start`；重试没用。返回带 `cli_error_code`、`appid` |
| `APPID_CHECK_FAILED` | 开发者工具没能完成 AppID 校验：它联网取 AppID 信息或下载基础库失败（`message` 带底层错误，如 `aborted`），不代表 AppID 无效。`start` 自动重试 3 次后仍失败才返回 | 检查机器的网络与代理、登录态，稍后再 `start`。返回带 `cli_error_code`、`appid`、`cli_attempts`、`cli_output_tail` |
| `AUTOMATOR_NOT_RUNNING` | automator 端口连不上：没 `start`、项目窗口已关，或 `start` 后端口始终没监听 | `wechat_automator(action='start')`；`start` 自身返回此码时看 `cli_output_tail`（CLI 原始输出末尾） |
| `CLIENT_AUTH_REQUIRED` | `devices` / `set_device`：开发者工具在等用户授权这个客户端（返回里的 `client_name`），每个客户端名只需一次 | 请用户在开发者工具弹出的「MCP 客户端授权」窗口点「允许」，然后重试；不要连续重试 |
| `IDE_VERSION_UNSUPPORTED` | 这版开发者工具没有所需能力：查询 / 切换机型要 2.02.2612010+，且需要自带的 `wechatide` 命令（Linux 社区版没有） | 升级开发者工具；或请用户在模拟器工具栏手动切机型 |
| `DEVICE_NOT_FOUND` | `set_device` 的机型名不在 IDE 的机型列表里 | 用返回的 `available_devices` 里的准确名称 |
| `UNKNOWN_ERROR` | 其余全部 | 看 `message` / `hint`，参考 `SKILL.md` 故障速查 |

*返回 [SKILL.md](../SKILL.md)*
