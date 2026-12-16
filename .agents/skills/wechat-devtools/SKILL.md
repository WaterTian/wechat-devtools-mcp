---
name: wechat-devtools
version: 0.9.40
description: 微信开发者工具 MCP —— 小程序编译、预览、长图截图、日志排查、自动化测试与多机型适配巡检
---

# Wechat DevTools MCP Skill (v0.9.40)

## 前置条件

### Step 0：安装与配置

```bash
pip install uv
uv tool install wechat-devtools-mcp            # 升级：uv tool install wechat-devtools-mcp --force --refresh
```

```json
{
  "mcpServers": {
    "wechat-devtools-mcp": {
      "command": "uvx",
      "args": ["wechat-devtools-mcp"],
      "env": {
        "WECHAT_DEVTOOLS_CLI": "C:\\Program Files (x86)\\Tencent\\微信web开发者工具\\cli.bat",
        "WECHAT_PROJECT_PATH": "D:\\Your\\Project\\Path"
      }
    }
  }
}
```

- 注册名用 `wechat-devtools-mcp`（开发者工具 2.x 把自家 MCP bridge 注册成 `wechat-devtools`，同名会被覆盖）。macOS CLI 路径 `/Applications/wechatwebdevtools.app/Contents/MacOS/cli`。Linux 用社区版 AppImage 或解包目录（不设 `WECHAT_DEVTOOLS_CLI` 时自动发现），**没有 CDP**：`open` 忽略 `cdp_enabled`，日志用 `inspector(action='console')`。各编辑器配置见 [README](https://github.com/WaterTian/wechat-devtools-mcp/blob/main/README_CN.md#3-写入-mcp-配置)。
- **必须开启服务端口**：`设置 → 安全设置 → 服务端口`。未开启则所有 CLI 操作报 `CLI_TIMEOUT`。
- 9222 常被 Chrome 占用的机器在 `env` 加 `"WECHAT_CDP_PORT": "9333"`；Node.js 须 ≥ 18。

### Step 1：运行时环境检查

先调 `wechat_ide(action='status')` 一次确认全部前置条件：

| 检查项 | 字段 | 失败时 |
|--------|------|--------|
| CLI 已安装 | `cli_exists: true` | 配置 `WECHAT_DEVTOOLS_CLI` |
| 服务端口已开启 | `service_port_enabled: true` | `false` 必然 `CLI_TIMEOUT`，去设置里打开；`null` 是读不到，不等于关闭 |
| 项目路径有效 | `project_exists: true` | 配置 `WECHAT_PROJECT_PATH`，须指向含 `project.config.json` 的根目录 |
| Node.js 可用 | `node_available: true` | 安装 Node.js ≥ 18 |
| CDP 端口没被别人占 | `cdp_port_occupant.kind` 为 `none` / `ide` | `foreign`（常见是 Chrome）→ `open(cdp_port=9333)` 或设 `WECHAT_CDP_PORT` |
| 项目窗口活着 | `project_window_open: true`（依据见 `project_window_open_via`；`null` 是无法判断，原因在 `project_window_open_note`，Linux 上常见） | `false` → `start` 会顺手重开窗口；`null` → 以 `start` 的 `verified` 为准 |
| 版本一致 | `skill_version` == `mcp_version`（status 自动读项目内 skill 副本，不一致 message 会提示） | `uv tool install wechat-devtools-mcp --force --refresh` 后重启编辑器，或同步 skill 副本 |
| 已登录 | `is_login` → `logged_in: true` | 按 SOP A-1 扫码登录。**已登录时别调 `login`**——开始新的登录会让现有登录立刻失效（工具会拦住，返回 `already_logged_in`） |
| 官方内建 MCP | `official_mcp.available` | 见下方分流规则 |

### 环境分流规则（IDE 2.x 内建 MCP）

开发者工具 2.x 在 `http://127.0.0.1:<ide_port>/mcp` 内建 MCP Server。`official_mcp.available: true` 且官方 MCP 已接入当前 agent 时：

| 操作 | 交给谁 |
|------|--------|
| 开关项目、登录、编译、预览、上传、build npm、点击/输入/滚动、云开发 | 官方工具优先，同一操作不要两边各做一遍 |
| 长图拼接截图 | 本 skill。官方 `simulator_screenshot` 只截视口且压到长边 1280 JPEG |
| CDP 结构化日志（`inspector cdp` / `navigate`） | 本 skill。能回放采集前的历史消息并过滤噪音 |
| SOP C / D / I / J / K 任务级流程 | 本 skill 编排，基础步骤可调官方工具 |

`available: false`（1.06、IDE 未启动、端口漂移）或官方 MCP 未接入时，本 skill 承接全部能力，不要让用户为基础操作去装官方 MCP。

官方 MCP 自 Stable 2.02.2609240 起**强制独立 Token**：`available: true` 只说明服务在跑。官方工具返回 401 / `mcp_token_required` 时，让用户到 IDE「设置 → 安全」重新复制 MCP 配置，不要在本机翻找 token 文件。本 skill 的工具不走该接口，不受影响。

### 效率原则

- IDE 只在会话开始 `open` 一次；改了代码只需 `compile` → `page_data`（自动重连 automator），不要重新 open。
- 没改代码换页面用 `evaluate(fn_source="function(){ wx.reLaunch({url:'/pages/x/index'}); return 'ok' }")` → `page_data`。
- 连接断开时 automator 动作 / `navigate` / `screenshot` 会自动 `start` 一次并重试（返回 `auto_recovered`；有副作用的 `tap` / `input` / `call_method` 只在连接阶段失败时重试）。仍失败再手动 `start` → `page_data`，不要直接走完整恢复。

## API 速查表

完整参数与返回字段见 [tool_reference.md](references/tool_reference.md)。

### `wechat_ide`

| action | 功能 | 关键参数 / 返回 |
|--------|------|----------------|
| `open` | 启动 IDE 并打开项目。`cdp_enabled=true`（默认）先检查 `cdp_port` 上是谁：被别的浏览器占着直接报 `CDP_PORT_OCCUPIED` 不杀 IDE；否则 kill 已运行的 IDE、带 CDP 端口重启，等小程序 target 就绪后做启动健康检查 | `cdp_port`（默认 `WECHAT_CDP_PORT` 或 9222；成功后同会话 inspector/navigate/compile 不传即沿用）；返回 `ide_runtime`、`cdp_ready`、`project_opened`；有 error 时 `success:false` + `startup_errors` |
| `login` / `is_login` | 出登录二维码（一生成就返回，不等扫码）/ 查登录态，流程见 SOP A-1 | `qr_format`（要转交给人扫用 `image`）、`qr_output`、`force_relogin`、`wait_for_scan`；`login` 返回 `waiting_for_scan` / `qr_output` / `already_logged_in` / `qr_unconfirmed`；`is_login` 返回 `logged_in`（带 `login_state_unverified: true` 时只是推断，以预览 / 上传的结果为准）、`login_qr_issued_s_ago`（刚出过码，先等别重登） |
| `close` / `quit` | 关项目窗口 / 退出 IDE（等进程真正消失，上限 10s） | `quit` 返回 `exited` |
| `status` | 环境诊断 | `service_port_enabled`、`ide_port`、`official_mcp`、`mcp_version`、`skill_version`（项目内副本，不一致给 hint）、`cdp_port` / `cdp_port_occupant`（端口上是 IDE 还是别的浏览器）、`project_window_open`、`project_window_mode`（`lite` 精简窗口 / `full` 完整窗口；没有调试端口时为 `null`，原因见 `project_window_mode_note`，一般不用为它重启） |
| `devices` | 模拟器机型列表（需开发者工具 2.02.2612010+；IDE 没开时会被拉起） | 返回 `current`（当前机型名）、`devices[{name, os, desc}]`、`presets`（8 个代表机型，`available` 标明这版 IDE 有没有） |
| `set_device` | 切换模拟器机型。**小程序会重启回启动页**，机型会被 IDE 记住 | `device`（须与 `devices` 的 `name` 完全一致）；返回 `changed`、`restarted`、`ready`（automator 在跑时等到模拟器上报新机型；没跑为 `null`） |

### `wechat_build`

| action | 功能 | 关键参数 / 返回 |
|--------|------|----------------|
| `compile` | 编译并捕获 Error/Warning（底层跑的是预览命令：它报错时返回失败并带原话，不会说编译成功），成功后自动重连 automator（仅默认 9420） | `cdp_port`；返回 `errors`、`warnings`、`wxml_errors`、`npm_warning`、`automator_verified`、`fatal_errors`、`cdp_skipped`（CDP 端口被别的浏览器占着，未采 WXML 运行时错误） |
| `preview` | 生成预览二维码 | `qr_format`、`qr_output` / `info_output`（相对路径按项目根解析）、`compile_condition`（指定打开哪一页，见下）；返回 `qr_stale_warning` 表示 bundle 可能没刷新 |
| `upload` | 上传到微信后台，生产操作 | `version` 必填，`desc`、`info_output`（同上）。`success: false` 就是没传上去，按 `message` 处理后再传，不要当作已上传 |
| `build_npm` | 构建 npm。新增/更新依赖后必做，否则运行时报 `module ... is not defined` | 无 |
| `cache_clean` | 清缓存 | `clean_type`（默认 `compile`；`all` 慎用） |

`compile_condition` 是 JSON 字符串，键为 `pathName`（页面路径，分包页可用）和 `query`，如 `'{"pathName":"packageX/detail/index","query":"id=123"}'`；对 tabBar 页可能被 app 路由守卫覆盖，跳转用 evaluate 更可靠。

### `wechat_automator`

先调 `start` 开启自动化端口，整个会话一次。

| action | 功能 | 必填 / 返回 |
|--------|------|-------------|
| `start` | 开自动化端口，CLI + TCP + WS 三重验证；窗口未加载完时自动重跑 `cli auto`（最多 3 轮）；WS 级最多等 45s（`ready_timeout` 可调）。端口上已有应答中的 automator 时直接复用（`reused: true`） | 返回 `verified`、`ready_after_ms`、`project_window_mode`（能判断时）；`verified: false` 时先再 `start` 一次，不要先 `open` |
| `tap` / `input` | 点击 / 输入 | `selector`（`input` 另需 `value`） |
| `element_info` | 元素 `tagName/text/wxml/size/offset`，`style_prop` 时带 `style` | `selector` |
| `set_data` | 热更新页面 data，无需重编译 | `data_json`；返回 `updated_keys` |
| `call_method` | 调页面方法 | `method`、`args_json?`；返回 `return_value`、`path` |
| `call_wx` / `mock_wx` | 调 wx API / Mock 返回值（当前会话有效）。同步返回的 API（`*Sync`、`getWindowInfo` 等）自动经 evaluate 直调，返回 `sync: true` | `method`（mock 另需 `result_json`） |
| `evaluate` | 逻辑层执行 JS | `fn_source`（推荐）或 `expression`；返回 `result`、`mode` |
| `page_stack` | 页面栈 | 返回 `depth`、`pages` |
| `page_data` | 当前页 data | `expected_path?` 会轮询等页面匹配；返回 `path`、`data`、`path_mismatch` |
| `system_info` / `storage` | 系统信息 / 本地缓存 | `storage` 传 `key` 取值，不传列 `keys` |

evaluate 用法：
- `fn_source` 传完整函数源码（`function(){...}` 或箭头函数），入参放 `args_json`（JSON 数组）。多语句、声明、`return` 都由函数体决定，`mode: "function"`。
- `expression` 只传单个表达式。多语句会退回语句模式（全部执行，`mode: "statement"`），没有 `return` 时结果为 `null` 并附 `hint`。
- 例：`fn_source="function(){ const p=getCurrentPages(); return p[p.length-1].route }"`。

### `wechat_inspector`

| action | 功能 | 关键参数 |
|--------|------|---------|
| `cdp` | CDP 采集 WXML 警告、渲染层报错、Runtime 错误。**能回放采集前的历史消息** | `duration=10`、`detail_level`、`max_logs`、`cdp_port` |
| `console` | automator 事件采集 console 与 JS 异常。只收连接后的事件 | `duration`（排查异常 ≥8s）、`log_type`、`tap_selector` |

排查「刚才报的错」用 `cdp`；要与交互严格对齐时间线才用 `console`。

### `wechat_screenshot`

- `full_page`（默认 true）长图拼接，`false` 只截视口，可配 `scroll_top`；`output_path` 留空存到项目 `screenshots/`。
- **截图一律带 `page_path`**（不匹配时自动跳转）。不带就是截「当前页」，而当前页可能已被重启、失联恢复或别的会话换掉。返回的 `page` 是实际截到的页面，用图前对一下。拍到一半页面变了会直接报失败（多半是别的会话在操作同一个开发者工具）。
- 数据异步加载的页面传 `wait_for_selector`（如列表项 `.goods-card`，`wait_timeout_ms` 默认 5000），等元素出现再截，避免拍到骨架屏。
- 只在用户要求或需要视觉确认时截图；fixed/absolute 弹窗蒙层可能拍不到，以 `page_data` 为准。
- **拼对比图**：`action='compare'` 把已有的几张截图并排拼成一张带标注的图，不连模拟器。`images`（2 ~ 12 张的路径，用截图返回的 `path`）、`labels`（每张图上方的标注，可以写中文，数量与 `images` 一致）；`title`（顶部一行标题，写页面名或路径）；`column_width` 默认 360，`max_height` 默认 2000（超出的裁掉，图上注明还有多少没显示，`0` 不裁），每行最多 4 张且各行尽量一样多、`columns` 可改；`output_path` 以 `.jpg` 结尾存 JPEG，体积小，适合发群。返回 `labels_drawn: false` 表示本机没找到中文字体、标注没画上去，发图时把 `message` 里给的各列顺序一并写上。

先看 `message` 有无 ⚠。以下情况图看着连续但不完整：

| 返回字段 | 含义 | 应对 |
|---------|------|------|
| `is_scroll_view_page: true` | 页面靠 scroll-view 滚动，只截到视口 | 用 `evaluate` 读数据代替视觉确认 |
| `viewport_covered: true` | 视口被弹窗/蒙层/半屏面板占满，只截了当前视口 | 要长图先关掉浮层再截 |
| `truncated: true` | 超分段上限，底部没拍到 | `full_page=false` + `scroll_top` 分段截 |
| `height_verified: false` | 页面高度只量出一屏，又读不到滚动位置去复核，图可能只是首屏 | `full_page=false` + `scroll_top` 分段截核对 |
| `content_gaps: N` | 固定头尾吃光重叠，N 处内容丢失 | 调大 `overlap`（如 150）重试 |
| `detection_confident: false` | 固定头尾识别不可靠 | 结果仅供参考 |
| `selector_found: false` | `wait_for_selector` 超时未等到，图里可能是加载中或空状态 | 核对选择器；用 `page_data` 确认数据是否已加载 |
| `low_resolution: true` | 模拟器在开发者工具窗口里被缩小了，`scale` 低于 1.5，小字和细线可能看不清 | 有人在电脑前：请用户把项目窗口拉高后重截（模拟器跟着放大，窗口尺寸会被记住）。无人值守：照常用这张图看布局，小字用 `element_info` / `page_data` 核对，不要凭模糊的图下结论。完整说明每个会话只出现一次，之后 `message` 只提示数值 |

`scale` 是图宽 ÷ 截图对应的逻辑宽（每个逻辑像素对应多少图像像素），读得到就返回；低于 1.5 时带 `low_resolution`（见上表）。

`segments`、`fixed_header`、`fixed_footer`、`frame_corner_radius`、`height_source` 是拼接过程的记录，正常不用看，只有长图出现重复或缺内容时用来排查。`height_source` 说明页面高度是怎么确定的（如 `remeasured`：首屏拍完发现内容才加载出来，已重新量过），不是告警。

`fixed_header` / `fixed_footer` 是识别到的固定区高度（物理像素）。`frame_corner_radius` 出现时表示截到的是带圆角的模拟器机框，成图四角的圆角外已统一涂黑、四边最外 1px 的混色线已去除（值为圆角半径，物理像素），属正常处理、不是告警。

### `wechat_navigate`

- `page_path` 必填，可带 query；tabBar 页自动走 `switchTab`，其余 `reLaunch`（返回 `navigation_method`）。
- `wait_ms` 默认 2000，含网络请求的页面建议 3000。`clear_logs=true` 过滤跳转前的历史 CDP 日志。
- 返回 `current_page`、`cdp_logs`、`navigation_mismatch`；带 query 且 `check_data=true` 时数据大面积为空会给 `warning`（疑似参数名错）；CDP 端口被别的浏览器占着时照常跳转但 `cdp_available: false` 并附 `cdp_warning`；失联自动恢复后附 `auto_recovered`。
- `cdp_available: false` / `logs_checked: false` 表示这次没采日志：开发者工具不是带调试端口启动的（没用 `open` 启动），或端口被别的浏览器占着。跳转不受影响；要看报错用 `inspector(action='console')`，不需要就不用处理。
- 前提：`start` 已调用；要随跳转采日志，项目还得以 `cdp_enabled=true` 打开。reLaunch 进入的页面云函数调用可能丢上下文，非 tabBar 页优先 evaluate + `wx.navigateTo`。

### `wechat_file`

| action | 功能 | 必填 / 返回 |
|--------|------|-------------|
| `project_info` | `project_config`、`app_config`、`directory`、`app.js`/`app.wxss` 节选 | 无 |
| `list_pages` | app.json 全部页面，含文件完整性 | 返回 `pages[{path, complete, missing}]`、`total` |
| `read_page` | 页面四件套源码 | `page_path`；返回 `files{文件名: 内容}`、`resolved_base` |
| `read_file` | 任意单文件，最多 800 行 | `file_path`；返回 `content`、`resolved_path`、`truncated` |

路径口径统一：先按 `miniprogramRoot` 解析再回退项目根，`list_pages` 的输出可直接喂给 `read_page`。

云函数与云数据库请用 [CloudBase MCP](https://github.com/TencentCloudBase/CloudBase-AI-ToolKit)。

## SOP 标准操作流程

### SOP A：初始化

```
wechat_ide(action='status')                    # 环境诊断
wechat_ide(action='is_login')                  # 未登录 → 走 SOP A-1 扫码登录
wechat_ide(action='open', cdp_enabled=True)    # 端口被别的浏览器占着会直接报错，换 cdp_port=9333（之后其它工具自动沿用）
  ↳ success=false + startup_errors → 先修复再继续
wechat_automator(action='start')               # 自带最多 45s 就绪等待；verified=false → 再 start 一次，不要先 open
                                               # 开发者工具 2.02.2612010+：此后项目窗口是只有模拟器的精简窗口，属正常
wechat_build(action='compile')                 # 建立干净基线，自动重连 automator
wechat_automator(action='page_data')           # 验证连接；AppID undefined → project_path 指到子目录了
```

project_path 必须是含 `project.config.json` 的根目录，云开发项目的 `miniprogram/` 是子目录。

### SOP A-1：扫码登录

二维码要交到用户手上。Agent 跑在云端或服务器上、没人坐在机器前时，把图片发到聊天里让用户扫。

```
wechat_ide(action='is_login')                    # 已登录就结束，不要调 login
wechat_ide(action='login', qr_format='image')    # 二维码一生成就返回，图片路径在 data.qr_output
  ↳ 把这张图发给用户，请对方用微信扫码并在手机上确认
wechat_ide(action='is_login')                    # 用户说扫完了再查
  ↳ 仍是未登录 → 等 10 ~ 20 秒再查，最多等 1 分钟；这期间不要再调 login
```

- **出码要多久**：本机约 1 秒；云端 Linux（社区版）实测 11 ~ 26 秒，偶尔更久，上限 60 秒。
- **扫码到生效**：十几秒到半分钟。刚扫完查到未登录是正常的，`is_login` 会带 `login_qr_issued_s_ago` 提醒先等。
- **`login` 会让现有登录立刻失效**，不管有没有人扫。所以已登录时工具不出码（`already_logged_in: true`）；扫码后等生效期间再调一次，刚扫的那次就作废。只有 `is_login` 显示已登录、但 `preview` / `upload` / `start` 仍报需要登录时，才传 `force_relogin=true`。
- **`login` 报 `CLI_TIMEOUT`**：60 秒内没等到二维码。开发者工具可能稍后才把图写出来，过十几秒看 `hint` 里的文件路径，出现了就发给用户扫；没有再重新 `login`。返回 `qr_unconfirmed: true` 是命令行没确认、但文件在：照常发给用户，扫不了再重新出码。
- **二维码几分钟后失效**：用户说过期了或扫不了，重新 `login`。

### SOP A-2：改代码后

```
wechat_build(action='compile') → wechat_automator(action='page_data')
```

不需要重新 open，也不需要 cache_clean。

### 页面跳转

| 场景 | 方式 |
|------|------|
| 普通页 | `evaluate(fn_source="function(){ wx.navigateTo({url:'/pages/x/x?id=1'}); return 'ok' }")` |
| tabBar 页 | `wechat_navigate(page_path='pages/x/index')` |
| 强制重置 | 同上用 `wx.reLaunch` |
| 跳转后 | `page_data(expected_path='pages/x/x')`，校验 `path` |

### SOP B：UI 调试

```
wechat_file(action='list_pages')                            # 拿有效路径
wechat_navigate(page_path='pages/x/index', wait_ms=3000)    # 跳转 + CDP 日志
wechat_automator(action='page_data')                        # path 必须等于目标页
  ↳ 数据异常 → set_data 热更新验证；元素问题 → element_info；需要看图才 screenshot
```

### SOP C：异常排查（报错 / 白屏 / JS 异常）

```
wechat_automator(action='page_data')                        # ① 关键字段 null → 数据没加载
wechat_automator(action='evaluate', fn_source='function(){ return wx.cloud.callFunction({name:"x",data:{}}) }')
                                                            # ② 直接调 API 拿完整返回，[object Object] 时必用
wechat_inspector(action='cdp', duration=5)                  # ③ 能回放刚才的错误
wechat_build(action='compile')                              # ④ 看 errors / wxml_errors
```

### SOP D：全页面巡检

```
wechat_build(action='compile')
wechat_file(action='list_pages')
# 逐页顺序执行（禁止并行）：
wechat_navigate(page_path=page, wait_ms=3000)
wechat_automator(action='page_data', expected_path=page)    # path 不匹配 → 标记重定向；字段空 → evaluate 诊断
# 汇总：按 page_data 结果输出报告；只在异常页补截图
```

### SOP E：Mock 集成测试（支付 / 权限 / 网络 / 适配）

```
mock_wx(method='requestPayment', result_json='{"errMsg":"requestPayment:ok"}')
mock_wx(method='getLocation',    result_json='{"latitude":23.1,"longitude":113.3}')
mock_wx(method='request',        result_json='{"errMsg":"request:fail timeout"}')   # 模拟超时
mock_wx(method='getSystemInfo',  result_json='{"theme":"dark","windowWidth":1024}') # 暗色 / 宽屏适配
tap(selector='.pay-btn') → page_data                                                 # 触发并验证
```

Mock 仅当前会话有效。拦截请求可用 `fn_source="function(){ var o=wx.request; wx.request=function(p){ console.log(p.url); return o.apply(wx,arguments) }; return 'ok' }"`。

### SOP G：带 query 参数的子页面

```
wechat_file(action='read_page', page_path='pages/x/x')      # 看 onLoad(options) 的参数名
wechat_navigate(page_path='pages/x/x?id=123', wait_ms=3000)
wechat_automator(action='page_data')                        # 大部分为 null → 参数名错，回到第一步
```

### SOP I：跨页面数据一致性

```
wechat_file(action='list_pages')
# 逐页：navigate → page_data(expected_path=page)，提取公共字段（如 points / level）记入比对表
# 比对同名字段：不一致 → evaluate 直接调 API 对比，检查子页面是否走了独立数据链路
```

### SOP J：小程序 + 管理后台并行比对

管理后台走 Playwright MCP，小程序走本 MCP，两者端口不同可并行提取，比对在主进程串行做。automator 9420 独占，同一时刻只能有一个 agent 操作本 MCP。

### SOP K：多机型适配巡检

需开发者工具 2.02.2612010+。同一页面在不同屏幕上各截一张长图，看布局有没有问题。

```
wechat_ide(action='devices')                         # ① 记下 current（原机型）；取 presets 里 available 的机型
# 逐个机型顺序执行（禁止并行）：
wechat_ide(action='set_device', device=name)         # ② ready=true 再继续；小程序已重启回启动页
wechat_screenshot(page_path=page,                    # ③ 必须带 page_path；数据异步加载的页面带 wait_for_selector
                  wait_for_selector='<页面关键元素>')
# 全部跑完或中途失败，都要：
wechat_ide(action='set_device', device=原机型)       # ④ 切回去，机型会被 IDE 记住
wechat_screenshot(action='compare',                  # ⑤ 拼成一张对比图再看、再发；images 用各次截图返回的 path
                  images=[...], labels=['小屏 iPhone 12/13 mini', ...],
                  title='商城页 pages/mall/index')
```

- **代表机型**（`presets`）：小屏 iPhone 12/13 mini、主流 iPhone 17、大屏 iPhone 14/15 Pro Max、安卓 Pixel 9、鸿蒙 HUAWEI Mate 80、折叠屏 iPhone Duo 外 / 内、平板 iPad mini 6/7。用户没指定就跑这 8 个，每个约 15 秒；只想快速看一眼时跑小屏、主流、折叠屏外屏 3 个。
- **看什么**：文字被截断或挤成多行、固定底栏遮住内容、内容横向溢出、大屏上留白过多或图片被拉伸。逐张对照同一页面的各机型长图判断，再用 `element_info` / `page_data` 核对可疑处。
- **折叠屏的状态栏不在顶部**（模拟器的画法，结论以真机为准）：外屏的状态栏竖排在右侧（`windowWidth` 比 `screenWidth` 窄一条，`statusBarHeight` 20）；内屏没有顶部状态栏（`statusBarHeight` 为 0），时间和信号画在右上角、胶囊按钮的右边，胶囊不贴屏幕右边。这两块是系统区域，不是页面问题；但页面顶栏如果按 `statusBarHeight` 留白、或假定胶囊贴着右边，在这里会和胶囊挤在一起，这属于页面要适配的（按 `wx.getMenuButtonBoundingClientRect()` 布局）。拿不准时用 `system_info` 读 `statusBarHeight`、`screenWidth` / `windowWidth`，用 `evaluate` 读胶囊位置。
- **首次使用** `devices` / `set_device` 返回 `CLIENT_AUTH_REQUIRED`：请用户在开发者工具弹出的「MCP 客户端授权」窗口点「允许」，然后重试一次。不要连续重试。
- 大屏机型截图常带 `low_resolution: true`（模拟器被缩得更小）：看布局够用，小字用 `element_info` 核对；有人在电脑前可请他把项目窗口拉高。
- `set_device` 的 `ready_after_ms` 只是等小程序重启就绪用的时间，机型之间有快慢属正常。
- **对比图**：不要自己写脚本拼（字体不对时中文标注会变成方块），用 `wechat_screenshot(action='compare')`。标注写「类别 + 机型名」，如「折叠屏外屏 iPhone Duo 外」。8 个机型默认排成 2 行 × 4 列；默认每张只保留上面 2000 像素，问题多在首屏和顶栏，要整页对比传 `max_height=0`。
- 巡检期间不要有别的会话操作同一个开发者工具：别的会话一跳转，截图就会报「跳转失败」。

## CDP 日志策略

| 场景 | 参数 |
|------|------|
| 快速诊断 | `duration=5, detail_level='concise', max_logs=20` |
| 深度排查 | `duration=10, detail_level='full', max_logs=100` |
| 页面巡检 | `duration=3, detail_level='concise', max_logs=30` |

- `concise` 只回 errors + warnings；`summary.errors > 0` 再用 `full` 拿 `source` 定位，配合 `read_file`。
- `cdp` 会回放采集前的缓冲区（12 秒前的错误也能拿到），`console` 只收连接后的事件。
- 已自动过滤：`[system]`、`WAService.js`、`WAWebview.js`、IDE 外壳页；`open` 的启动检查还过滤 `devtools://` 与 `ide:///extensions/`。
- 需要自己排除：`devtools://` 来源的 `console.assert`、`SharedArrayBufferIssue`、`wx.saveFile 即将废弃` 类框架预警。
- `ide:///extensions/inject/…` 来源的 warning **不是噪音**，是框架报的真实问题（无效 app.json 字段、API 废弃、WXSS 选择器不合法）。
- 计数可能被噪音抬高，最终以 `page_data` 为准。

page_data 必须校验 `data.path` 等于导航目标；不一致的常见原因：未登录被拦到登录页、云函数失败 fallback 首页、page_path 拼错、onLoad 条件跳转。传 `expected_path` 可轮询等待匹配，`path_mismatch: true` 时用 `page_stack` 看完整栈。

## 返回值与恢复

成功 `{"success": true, "data": {...}, "message": "..."}`，失败 `{"success": false, "error_code": "...", "message": "...", "hint": "..."}`。
`error_code` 只有 13 种：`PARAM_MISSING`、`CLI_NOT_FOUND`、`PROJECT_PATH_MISSING`、`NODE_NOT_FOUND`、`CLI_TIMEOUT`、`CDP_PORT_OCCUPIED`（`open` / `inspector cdp` 的 CDP 端口上是别的浏览器，换端口或设 `WECHAT_CDP_PORT`）、`APPID_INVALID`（开发者工具拒绝了项目的 AppID，典型是游客号；换真实 AppID，重试没用）、`APPID_CHECK_FAILED`（开发者工具联网校验 AppID 失败，不是 AppID 无效；已自动重试，查网络后再 `start`）、`AUTOMATOR_NOT_RUNNING`（automator 端口连不上，先 `start`）、`CLIENT_AUTH_REQUIRED`（`devices` / `set_device` 在等用户到开发者工具里点「允许」）、`IDE_VERSION_UNSUPPORTED`（开发者工具版本不支持该能力，如切机型要 2.02.2612010+）、`DEVICE_NOT_FOUND`（机型名不对，看 `available_devices`）、`UNKNOWN_ERROR`。跳转失败等其余情况归 `UNKNOWN_ERROR`，看 `message` 与 `hint`。

连接断开恢复分三级：
0. 自动：动作本身会 `start` 一次再重试，成功时 `data.auto_recovered` 带 `ready_after_ms`。
1. 快速：`start` → `page_data`。
2. 完整：`open(cdp_enabled=True)` → `start` → `compile` → `page_data`。

## 故障速查

### 启动与连接

| 症状 | 原因 | 解决 |
|------|------|------|
| `CLI_TIMEOUT` | 服务端口未开 / IDE 未运行；或开发者工具自己卡在某一步（`message` 写明停在哪，`cli_output_tail` 是超时前的输出） | `status` 看 `service_port_enabled`；开端口；`open`。端口开着而只有某一条命令超时：重试一次，仍超时 `open` 重启。Linux 社区版的 `preview` 在登录有效时会卡在「Preview」直到超时（120 秒），与参数无关；`upload` 和 `compile` 底层是同一条命令，超时同样处理：超时一次就别再重试，跳过这一步，自动化、截图、日志不受影响 |
| `login` 报 `CLI_TIMEOUT` / 扫码后 `is_login` 仍是未登录 | 云端 Linux 出码慢（11 ~ 26 秒，偶尔超过上限）；扫码到生效要十几秒到半分钟 | 见 SOP A-1：超时后过十几秒看 `hint` 里的二维码文件；扫完先等 10 ~ 20 秒再查，**不要马上重新 `login`** |
| `open` 返回 `startup_errors` | 小程序启动阶段有致命错误 | 先修代码再 `open` |
| `start` 返回 `verified=false`（端口在听、小程序未应答） | IDE 仍在编译/加载项目；或项目窗口刚被其它会话的 `cli close` 关掉又重开（SessionEnd 钩子、常驻 bot 等） | 直接再 `start`（可加大 `ready_timeout`）；连续 3 次失败才 `open(cdp_enabled=True)`。`open` 会杀 IDE、冷启动更慢，别把它当第一反应 |
| `CLI auto 连续 3 次返回成功但端口未监听`（`AUTOMATOR_NOT_RUNNING`） | 项目窗口没加载完或已关闭（`cli auto` 会假成功；纯 CLI open 后约需 15s） | 先看返回里的 `cli_output_tail` 有没有报错；没有就稍等再 `start`；仍失败 `open(cdp_enabled=True)` 重启后再 `start` |
| 动作返回 `AUTOMATOR_NOT_RUNNING`（`Failed connecting to ws://localhost:9420`）或 `Connection closed` | 项目窗口被关（其它会话 `cli close`、手动关窗）或 automator 闲置后不应答；动作已自动 `start` 一次仍没救回 | 看 `status` 的 `project_window_open`；手动 `start`（`cli auto` 会重开窗口）→ `page_data`；再失败才 `open(cdp_enabled=True)` |
| `start` 之后编辑器和调试器不见了，只剩一个置顶的模拟器小窗 | 开发者工具 2.02.2612010 起，开启自动化会把项目窗口换成精简窗口（`status` / `start` 的 `project_window_mode` 为 `lite`） | 正常现象，自动化、日志、截图照常，不要为此重启 IDE。挡视线：点窗口右上角的图钉取消置顶。截图偏小：把窗口拉高。要用编辑器：`close` 后 `open` 得到完整窗口，但下次 `start` 仍会换回精简窗口 |
| `start` 报 `APPID_INVALID` | 项目是游客号（`touristappid`）或空 AppID，开发者工具不给开自动化；截图、console、navigate 也因此不可用，`open` / `compile` 不受影响 | 让用户把 `project.config.json` 的 `appid` 换成有开发者权限的真实 AppID，重新 `open` 再 `start`。**不要重试，也不要重启 IDE** |
| `start` 报 `APPID_CHECK_FAILED` | 开发者工具联网取 AppID 信息或下载基础库失败（`message` 里是 `aborted`、`ECONNRESET` 之类，不论它以哪种错误码或退出码报出来），不是 AppID 无效 | `start` 已自动重试 3 次；检查机器的网络与代理、`is_login`，稍后再 `start`。**不要让用户换 AppID** |
| `Using AppID: undefined` / `appid missing` | project_path 指向子目录 / 未登录 | 改为含 `project.config.json` 的根目录；`is_login` |
| `start` 报 `PROJECT_PATH_MISSING`「项目目录不存在」 | `WECHAT_PROJECT_PATH` 或 `project_path` 解析出来的目录不存在（`message` 写明是哪个路径、来自哪里） | 改成绝对路径；相对路径按 MCP 服务的启动目录解析、`~` 按当前用户主目录解析 |
| `compile` / `preview` / `upload` 报「开发者工具说需要登录」 | 登录凭证失效。可能的原因：这台机器上开始过一次新的登录但没扫完（一出码旧登录就失效）；或同一个微信号又在另一台机器的开发者工具上登录，这台被挤下线。此时 `is_login` 可能还显示已登录 | `login(qr_format='image')` 重新扫码后重试，以这条报错为准；`login` 说已经登录、不出码时传 `force_relogin=true`。两台机器轮流用同一个微信号会互相挤，最好各用一个。重新扫码后要等登录生效（见 SOP A-1）再重试 |
| 工具行为异常 / 参数对不上（IDE 2.x） | 注册名撞车：官方 bridge 也叫 `wechat-devtools` | 注册名改 `wechat-devtools-mcp`；`status` 的 `mcp_version` 可确认调到谁 |

### 跳转、日志与元素

| 症状 | 原因 | 解决 |
|------|------|------|
| navigate 后 `page_data.path` 与目标不一致 | page_path 拼错、被重定向（未登录 / 参数错 / 云函数失败）、switchTab 未完成 | `list_pages` 核对；查登录态与 onLoad 逻辑；增大 `wait_ms` |
| `navigate` 返回 `logs_checked: false` | 没有 CDP（Linux 社区版，或 CDP 未开），跳转成功但没采到日志 | 不能当成「没有报错」；要看报错跑 `inspector(action='console')` |
| CDP 采集失败 / 采到的全是别的东西 | 未以 `cdp_enabled` 打开，或 9222 被 Chrome 占用（`status` 的 `cdp_port_occupant.kind` 为 `foreign` 即是） | `open(cdp_port=9333)`，之后 inspector / navigate / compile 不传 `cdp_port` 自动沿用；长期设 `WECHAT_CDP_PORT` |
| `ide:///extensions/inject/…` 的 warning | 框架报的真实应用问题 | 当真实告警处理，不要过滤 |
| evaluate 返回 `null` 且 `mode: "statement"` | `expression` 走了语句模式没 `return` | 改用 `fn_source` 并显式 `return` |
| 元素未找到 / `Element is obfuscated` | 不在当前页、selector 错、被遮挡 | `page_stack` 确认页面；`element_info` 验证；换父节点 |

### 截图

| 症状 | 原因 | 解决 |
|------|------|------|
| 截图偏小、小字看不清（`low_resolution: true`） | 模拟器在开发者工具窗口里被缩小了（2.02.2612010 的精简窗口按窗口高度缩放，默认窗口偏矮） | 请用户把项目窗口拉高后重截（模拟器跟着放大，窗口尺寸会被记住）；可疑内容用 `element_info` / `page_data` 核对 |
| scroll-view 页长图只有一屏 | automator 无法捕获 scroll-view 内部滚动 | 返回 `is_scroll_view_page: true`，改用 evaluate 读数据 |
| 长图看着连续但少一截 | 固定头尾吃光重叠 | 看 `content_gaps`，增大 `overlap` |
| 截图看不到弹窗 / 拍到错误页面 | overlay 不在同一渲染层 / 截图前页面被重置 | 以 `page_data` 为准；传 `page_path`，并核对返回的 `page` |

### 机型

| 症状 | 原因 | 解决 |
|------|------|------|
| `devices` / `set_device` 报 `CLIENT_AUTH_REQUIRED` | 开发者工具在等用户授权这个客户端（每个客户端名一次） | 请用户在开发者工具的「MCP 客户端授权」窗口点「允许」，再重试一次；**不要连续重试** |
| `devices` / `set_device` 报 `IDE_VERSION_UNSUPPORTED` | 开发者工具低于 2.02.2612010，或是没有 `wechatide` 的版本（如 Linux 社区版） | 升级开发者工具；升不了就请用户在模拟器工具栏手动切机型 |
| `set_device` 报 `DEVICE_NOT_FOUND` | 机型名与 IDE 的机型菜单不完全一致 | 从返回的 `available_devices` 里取准确名称（注意空格和「内 / 外」） |
| 切机型后页面回到了首页 | 切机型会重启小程序 | 正常现象；后续 `screenshot` / `navigate` 带 `page_path` |

### 构建

| 症状 | 原因 | 解决 |
|------|------|------|
| compile 成功但 IDE 显示红色 WXML 错误 | WXML 错误走 IDE 内部通道 | 看 `wxml_errors`；检查中文引号、未闭合标签 |
| 运行时报 `@babel/runtime/helpers/xxx is not defined` | npm 依赖更新后未 build_npm | `build_npm` → `compile`，`console(duration≥8, log_type='exception')` 验证 |

### Windows 与 Linux

| 症状 | 原因 | 解决 |
|------|------|------|
| Windows 上 `open` 后项目没打开 / CDP 连不上（IDE 2.x） | 旧版 Windows 分支没有 1.x/2.x 判定 | 升级到最新版；仍失败附 `ide_runtime` 反馈 |
| Linux 上 `open` 后 CDP 端口不监听（`ide_runtime: linux`） | 社区版完整模式不能同时开 CDP | 正常现象，日志用 `inspector(action='console')`，不要反复重试 `open` |
| Linux 上 `open` 失败或 `CLI_TIMEOUT` | 服务端口没开 | 请用户在 IDE 设置里打开；进不了界面时在 `env` 加 `WECHAT_LINUX_ENABLE_SERVICE_PORT=1` |

## 绝对红线

- ❌ `open` 返回 `startup_errors` 后继续测试
- ❌ 未确认 `logged_in: true` 就 `preview` / `upload`
- ❌ 已登录时调 `login` 试试看；扫码后查到未登录就立刻再 `login`（新出的码会让刚扫的那次作废，先等 10 ~ 20 秒再查）
- ❌ 对生产项目 `cache_clean(clean_type='all')`
- ❌ 脑补运行状态；同一失败操作重试超过 3 次（应转为诊断根因）
- ❌ 硬 sleep 等待，用 `wait_ms` 或 `page_data(expected_path)` 轮询
- ❌ `start` 返回 `verified=false` 就立刻 `open` 重启 IDE（先重试 `start`）
- ❌ SOP 里主动截图，只在用户要求或需要视觉确认时截
- ❌ 没改代码就 compile
- ❌ navigate 后不校验 `page_data.path`
- ❌ 多个 agent 并行使用 `wechat_automator`（9420 独占）
- ❌ 切了机型不切回去（`set_device` 会被 IDE 记住，下次打开还是那个机型）
- ❌ 用 `miniprogram/` 子目录作 project_path；WXML 属性值里用中文引号（工具无法检测）
- ✅ 自动化 / 截图前先 `start`；`tap` / `input` 前先 `element_info` 确认元素
- ✅ `upload` 前确认版本号递增、`build_npm` 已执行
- ✅ compile 后用 `page_data` 确认 automator 连接
