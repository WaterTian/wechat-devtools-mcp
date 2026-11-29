"""
wechat_ide 工具：IDE 生命周期管理。

合并原 wechat_open、wechat_login、wechat_is_login、
wechat_close_project、wechat_quit_ide、wechat_get_status。
"""
import asyncio
import json
import os
import re
import subprocess
import sys
from typing import TYPE_CHECKING

from ..core import ide_state
from ..core.cli import _run_cli, _build_global_args, _resolve_project_path
from ..core.config import CLI_PATH, DEFAULT_PROJECT_PATH
from ..core.cdp_port import (
    DEFAULT_CDP_PORT, classify_cdp_targets, describe_cdp_targets,
    remember_cdp_port, resolve_cdp_port, session_cdp_port,
)
from .. import __version__
from ..core.errors import ErrorCode
from ..core.node_bridge import _check_node_available, _run_node_script
from ..models.schemas import WechatIdeInput
from ..utils.cdp_helpers import _format_cdp_logs_v2
from ..utils.response import _ok, _fail

if TYPE_CHECKING:
    from .._compat import FastMCP


def register_ide(mcp: "FastMCP") -> None:
    """将 wechat_ide 工具注册到 FastMCP 实例。"""
    mcp.tool(
        name="wechat_ide",
        annotations={
            "title": "IDE 生命周期管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )(wechat_ide)


async def wechat_ide(params: WechatIdeInput) -> str:
    """微信开发者工具 IDE 生命周期管理。
    支持 action: open(打开IDE/项目), login(扫码登录), is_login(检查登录),
    close(关闭项目), quit(退出IDE), status(环境诊断)。
    返回 JSON: {success, data, message, error_code?}。
    """
    try:
        if params.action == "open":
            return await _action_open(params)
        elif params.action == "login":
            return await _action_login(params)
        elif params.action == "is_login":
            return await _action_is_login(params)
        elif params.action == "close":
            return await _action_close(params)
        elif params.action == "quit":
            return await _action_quit(params)
        elif params.action == "status":
            return await _action_status()
        else:
            return _fail(ErrorCode.UNKNOWN_ERROR, f"未知 action: {params.action}")
    except ValueError as e:
        return _fail(ErrorCode.PROJECT_PATH_MISSING, str(e))
    except Exception as e:
        return _fail(ErrorCode.UNKNOWN_ERROR, f"执行失败：{type(e).__name__}: {e}")


def _read_bundle_executable(contents: str) -> str:
    """读取 macOS .app 的 Info.plist 中的 CFBundleExecutable。

    IDE 1.x(NW.js) 是 wechatdevtools，2.x(Electron) 是 Electron，
    读 plist 比硬编码文件名更能跟上官方大版本变动。读取失败返回空串由调用方兜底。
    """
    try:
        import plistlib
        with open(os.path.join(contents, "Info.plist"), "rb") as f:
            return plistlib.load(f).get("CFBundleExecutable") or ""
    except Exception:
        return ""


# Windows 2.x(Electron) 主程序候选文件名。照抄官方 wechatide-skill 的
# skills/installer/scripts/install-root.mjs 里 App Paths 注册表键名顺序
# （IDE 2.02.2607271 与 2.02.2608060 自带的脚本内容一致）。
# 2026-09-04 静态解包 Stable 2.02.2608060 win32 安装包核对：主程序确认为 微信开发者工具.exe
# （根目录唯一 > 50 MB 的 exe，官方 cli.bat 也按此规则找它），保留备选以防改名；
# kill 直接用选中的镜像名。运行时（两步式 open 时序）未真机验证，见 docs/windows-internals.md。
_WIN_ELECTRON_EXE_CANDIDATES: tuple[str, ...] = (
    "微信开发者工具.exe",
    "wechatwebdevtools.exe",
    "wechatdevtools.exe",
)


def _resolve_windows_ide_executable() -> tuple[list[str], str, str]:
    """Windows 侧 1.x(NW.js) / 2.x(Electron) 双轨判定。

    安装根就是 CLI_PATH 所在目录（cli.bat 放在安装根下）。判定点照抄官方
    install-root.mjs（与 macOS 完全同构，只是根目录不同）：

        nw       = <root>\\code\\package.nw\\package.json           → 1.x(NW.js)
        electron = <root>\\resources\\app.asar.unpacked\\package.json → 2.x(Electron)

    为什么必须做：2.x 自 2026-08-18 起是官方 Stable（2.02.2608040），1.06 已下架，
    Windows 用户升级后旧的「cli.bat → 微信开发者工具.exe」推导虽可能仍指向一个存在的
    文件，但 runtime 若不标成 electron，_action_open 会把 --project 塞给不认它的主程序。

    两个探测点都不存在（路径不在本机、或未知布局）→ 保持旧行为，runtime 记 "win32"，
    不抛错，避免误伤仍能工作的老安装。
    """
    root = os.path.dirname(CLI_PATH)
    legacy_exe = CLI_PATH.replace("cli.bat", "微信开发者工具.exe")
    nw_marker = os.path.join(root, "code", "package.nw", "package.json")
    electron_marker = os.path.join(root, "resources", "app.asar.unpacked", "package.json")

    if os.path.isfile(electron_marker):
        for name in _WIN_ELECTRON_EXE_CANDIDATES:
            exe = os.path.join(root, name)
            if os.path.isfile(exe):
                return [exe], name, "electron"
        raise FileNotFoundError(
            f"找不到 Windows IDE 主程序：{root} 已识别为 2.x(Electron) 布局，"
            f"但目录下没有 {' / '.join(_WIN_ELECTRON_EXE_CANDIDATES)}"
        )

    if os.path.isfile(nw_marker):
        return [legacy_exe], "wechatdevtools.exe", "nwjs"

    return [legacy_exe], "wechatdevtools.exe", "win32"


def _resolve_ide_executable_for_cdp() -> tuple[list[str], str, str]:
    """从 CLI_PATH 推导 IDE 主程序启动命令前缀、kill 模式与运行时类型。

    Returns:
        (cmd_prefix, kill_pattern, runtime):
          cmd_prefix  - 启动 IDE 主程序的命令前缀（不含 --remote-debugging-port）
          kill_pattern - taskkill 镜像名（Windows）或 pkill -f 模式（macOS，用 .app 包路径）
          runtime     - "nwjs" / "electron" / "win32"，决定项目如何打开
                        （"win32" 仅在 Windows 两个布局探测点都不存在时出现，表示沿用旧的
                        字符串替换行为，见 _resolve_windows_ide_executable）

    macOS 双轨（2026-08-20 实测 IDE 2.02.2607271）：
      - 1.x 是 NW.js，主程序 wechatdevtools + Resources/package.nw 入口
      - 2.x 是 Electron，入口是 Contents/MacOS/Electron，package.nw 已不存在，
        且不再识别 --project，需由调用方在进程起来后用 CLI 打开项目

    Raises:
        FileNotFoundError: IDE 主程序缺失。
        NotImplementedError: 当前平台不支持 cdp_enabled。
    """
    if sys.platform == "win32":
        return _resolve_windows_ide_executable()

    if sys.platform.startswith("linux"):
        # Community builds (AppImage or unpacked tree): reuse the Electron
        # binary from the same install root the CLI came from. The AppImage is
        # extracted once into the XDG cache.
        from ..core.platform_linux import find_root, ide_kill_pattern, ide_launcher

        root = find_root(CLI_PATH)
        if root is None:
            raise FileNotFoundError(
                f"找不到 Linux 开发者工具安装目录：{CLI_PATH}\n"
                "AppImage 或社区版目录需包含 electron/electron 与 "
                "resources/app.asar.unpacked/js/common/cli/index.js"
            )
        return ide_launcher(root), ide_kill_pattern(root), "electron"

    if sys.platform == "darwin":
        # CLI_PATH 形如 /Applications/wechatwebdevtools.app/Contents/MacOS/cli
        # 显式使用 forward slash，避免 os.path.join 在跨平台调试时引入反斜杠
        cli_dir = CLI_PATH.rsplit("/", 1)[0]
        contents = cli_dir.rsplit("/", 1)[0]
        # kill 模式用 .app 包路径：1.x 的 wechatdevtools 与 2.x 的 Electron
        # 命令行都以它开头，一个模式覆盖两代。
        # （旧模式 "wechatdevtools" 匹配不到 2.x，因为 "wechatwebdevtools" 里没有该子串。）
        kill_pattern = contents.rsplit("/", 1)[0]

        package_nw = f"{contents}/Resources/package.nw"
        if os.path.exists(package_nw):
            ide_exe = f"{cli_dir}/{_read_bundle_executable(contents) or 'wechatdevtools'}"
            if not os.path.exists(ide_exe):
                raise FileNotFoundError(f"找不到 macOS IDE 主程序：{ide_exe}")
            return [ide_exe, package_nw], kill_pattern, "nwjs"

        ide_exe = f"{cli_dir}/{_read_bundle_executable(contents) or 'Electron'}"
        if not os.path.exists(ide_exe):
            raise FileNotFoundError(f"找不到 macOS IDE 主程序：{ide_exe}")
        return [ide_exe], kill_pattern, "electron"

    raise NotImplementedError(f"cdp_enabled 暂不支持平台：{sys.platform}")


def _port_listening(port: int) -> bool:
    """TCP 层探测端口是否已在监听。"""
    import socket
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=0.5)
        s.close()
        return True
    except (ConnectionRefusedError, OSError, TimeoutError):
        return False


def _inspect_cdp_port(port: int) -> dict:
    """看 CDP 端口上现在是谁。

    返回 {listening, kind, browser, sample}，kind ∈ ide / foreign / empty / none。
    `open` 用它拒绝「端口被别的浏览器占着」的启动（此前 Chrome 在听就当 IDE 就绪，
    再把 Chrome 页面报错当小程序启动错误返回）；`status` 用它做诊断。
    """
    if not _port_listening(port):
        return {"listening": False, "kind": "none", "browser": None, "sample": []}
    version = _http_get_json(port, "/json/version", 1.0)
    targets = _http_get_json(port, "/json/list", 1.0)
    miniprogram_targets = 0
    if isinstance(targets, list):
        miniprogram_targets = sum(
            1 for t in targets if isinstance(t, dict)
            and ("/__pageframe__/" in str(t.get("url") or "") or "/appservice/" in str(t.get("url") or ""))
        )
    return {
        "listening": True,
        "kind": classify_cdp_targets(targets),
        "browser": version.get("Browser") if isinstance(version, dict) else None,
        "sample": describe_cdp_targets(targets),
        # 小程序渲染层 / 逻辑层 target 数：0 表示 IDE 在但项目窗口没开（或已被关掉）
        "miniprogram_targets": miniprogram_targets,
    }


def _read_project_skill_version(project_path: str) -> str | None:
    """读项目内 skill 副本（.agents/skills/wechat-devtools/SKILL.md）frontmatter 的 version。

    FanTown 实测副本停在 0.9.16 而 MCP 已是 0.9.18，SOP 口径早已漂移却没人发现；
    status 自动对比，不一致给 hint。读不到返回 None。
    """
    path = os.path.join(project_path, ".agents", "skills", "wechat-devtools", "SKILL.md")
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            head = f.read(600)
    except OSError:
        return None
    m = re.search(r"^version:\s*([0-9][^\s]*)", head, re.M)
    return m.group(1) if m else None


def _cdp_shell_ready(cdp_port: int) -> bool:
    """CDP /json/list 里已出现任何 target（IDE 外壳窗口起来了）。"""
    targets = _http_get_json(cdp_port, "/json/list", 1.0)
    return isinstance(targets, list) and len(targets) > 0


async def _wait_ide_ready(
    cdp_port: int, timeout: int = 60, require_service: bool = True,
) -> tuple[bool, bool]:
    """等待刚启动的 IDE 就绪，返回 (cdp_ready, service_ready)。

    为什么必须等：IDE 有单实例锁。若在自己起的实例尚未就绪时就调 `cli open`，
    CLI 会另起一个**不带 CDP 的**实例，我们那个反被挤掉——现象是项目正常打开
    但 CDP 端口连不上（实测踩过）。

    就绪判据两条：
      1. CDP 端口开始监听 —— 说明 Electron 的 DevTools server 起来了
      2. `.ide` 记录的 IDE 服务端口开始监听 —— 说明 CLI 能连上这个实例

    require_service=False（Windows 2.x）：`.ide` 记录的端口在实例重启后不更新
    （真机 2026-09-04），判据 2 永远不成立、会白等满 timeout。改用「CDP /json/list
    已出现 IDE 外壳 target」作为第二条判据——窗口起来即视为服务就绪，
    真实连通性由随后的 `cli open` 兜底（CLI 自带服务发现）。
    """
    deadline = asyncio.get_running_loop().time() + timeout
    cdp_ready = False
    service_ready = False
    while asyncio.get_running_loop().time() < deadline:
        if not cdp_ready:
            cdp_ready = _port_listening(cdp_port)
        if not service_ready:
            if require_service:
                svc = ide_state.read_ide_port()
                service_ready = bool(svc and _port_listening(svc))
            elif cdp_ready:
                service_ready = await asyncio.to_thread(_cdp_shell_ready, cdp_port)
        if cdp_ready and service_ready:
            return True, True
        await asyncio.sleep(0.5)
    return cdp_ready, service_ready


async def _wait_miniprogram_targets(
    cdp_port: int, timeout: float = 8.0, interval: float = 0.5,
) -> bool:
    """等小程序运行时的 CDP target（__pageframe__ / appservice）出现。

    IDE 进程与服务端口就绪 ≠ 小程序已加载：项目窗口起来后渲染层/逻辑层 target
    还要再等一两秒。此前用固定 sleep(5) 兜底，多数情况下白等；改为轮询
    /json/list，一出现就返回 True，超时返回 False（调用方照旧采集，不视为失败）。
    """
    def _has_targets() -> bool:
        targets = _http_get_json(cdp_port, "/json/list", 1.0)
        for t in targets if isinstance(targets, list) else []:
            u = str(t.get("url") or "")
            if "__pageframe__" in u or "/appservice/" in u:
                return True
        return False

    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        if await asyncio.to_thread(_has_targets):
            return True
        if asyncio.get_running_loop().time() >= deadline:
            return False
        await asyncio.sleep(interval)


def _windows_image_running(image_name: str) -> bool:
    """tasklist 里是否还有该镜像名的进程（Windows）。探测失败按「还在」处理，宁可多等。

    用 /FO CSV：命中行以双引号开头（"微信开发者工具.exe","1234",...），
    「没有运行的任务」提示行不以引号开头。这样不依赖控制台码页
    （中文 Windows 是 GBK，按 UTF-8 解码中文镜像名永远匹配不上，会误判为已退出——
    真机 2026-09-04 quit 353ms 就报 exited 即此问题），也不依赖系统语言。
    """
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {image_name}", "/NH", "/FO", "CSV"],
            capture_output=True, text=True, errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout or ""
    except Exception:
        return True
    return any(line.lstrip().startswith('"') for line in out.splitlines())


async def _kill_existing_ide(kill_pattern: str) -> None:
    """跨平台 kill 已运行的 IDE 主程序，等到进程消失（上限 2s）再返回。

    macOS 用 pgrep 轮询；Windows 用 tasklist 按镜像名轮询（真机 2026-09-04 验证）。
    通常 0.2s 内就干净。
    """
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/IM", kill_pattern],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for _ in range(10):
            if not _windows_image_running(kill_pattern):
                return
            await asyncio.sleep(0.2)
        return

    if sys.platform == "darwin" or sys.platform.startswith("linux"):
        subprocess.run(
            ["pkill", "-9", "-f", kill_pattern],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(10):
            probe = subprocess.run(
                ["pgrep", "-f", kill_pattern],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            # pgrep 非 0 = 没有匹配进程（桩返回 None 时同样视为已消失）
            if getattr(probe, "returncode", 1) != 0:
                return
            await asyncio.sleep(0.2)
        return

    await asyncio.sleep(2)


async def _open_linux(params: WechatIdeInput, project_path: str) -> str:
    """Linux 社区版走 CLI 打开：只有 CLI 启动的实例是 fullMode。

    直接带 ``--remote-debugging-port`` 启动 Electron 会落到 liteMode，项目
    窗口不加载 appservice，automator 与截图全部失效。所以 Linux 上放弃 CDP，
    保留完整模式；``inspector(cdp)`` 不可用，``console`` 仍可采。
    """
    svc_port = ide_state.read_ide_port()
    if svc_port and not _port_listening(svc_port):
        # a killed IDE leaves a stale port; the community CLI then refuses to
        # spawn a new instance instead of recovering on its own
        ide_state.clear_stale_ports()
    args = ["open"]
    args.extend(_build_global_args(
        project_path=project_path,
        appid=params.appid,
        port=params.port,
        lang=params.lang,
    ))
    result = await _run_cli(*args, timeout=90)
    if not result["success"]:
        return _fail(
            ErrorCode.UNKNOWN_ERROR,
            "打开项目失败",
            hint=(result.get("stderr") or result.get("stdout") or "")[:300],
        )
    data = {
        "cdp_enabled": False,
        "project_opened": True,
        "ide_runtime": "linux",
    }
    message = "项目已通过 CLI 打开（Linux 社区版完整模式）。"
    if params.cdp_enabled:
        message += (
            " Linux 社区版不支持在完整模式下同时开启 CDP："
            "wechat_inspector(action='cdp') 不可用，请用 action='console' 或 wechat_navigate。"
        )
    return _ok(data, message=message)


async def _action_open(params: WechatIdeInput) -> str:
    """打开微信开发者工具 IDE 或项目。"""
    # 文档口径一直是「不填则使用 WECHAT_PROJECT_PATH」，此前只看入参：
    # 2.x 两步式的第二步（cli open --project）会被整个跳过，项目全靠 IDE 自己的会话恢复
    # 顺手打开（真机 2026-09-03 发现，返回 project_opened: null）。
    project_path = params.project_path or DEFAULT_PROJECT_PATH
    if not project_path:
        return _fail(ErrorCode.PROJECT_PATH_MISSING, "未提供小程序项目路径，无法打开项目。")
    if sys.platform.startswith("linux"):
        return await _open_linux(params, project_path)
    # 显式 > 本会话 open 过的端口 > WECHAT_CDP_PORT / 9222
    cdp_port = resolve_cdp_port(params)

    runtime = ""
    if params.cdp_enabled:
        try:
            cmd_prefix, kill_pattern, runtime = await asyncio.to_thread(
                _resolve_ide_executable_for_cdp
            )
        except (FileNotFoundError, NotImplementedError) as e:
            return _fail(ErrorCode.CLI_NOT_FOUND, str(e))

        cmd_args = list(cmd_prefix) + [f"--remote-debugging-port={cdp_port}"]
        if sys.platform.startswith("linux"):
            # The Linux CLI cannot turn the service port on after the IDE is
            # already running; the app takes this flag on launch.
            cmd_args.append("--enable-service-port")
        # IDE 2.x(Electron) 不再识别 --project（实测 projectpath 为空），
        # 改为进程带 CDP 起来后再用 CLI open 打开项目，见下方两步式处理。
        if project_path and runtime != "electron":
            if sys.platform == "darwin":
                cmd_args.append(f"--project={project_path}")
            else:
                cmd_args.extend(["--project", project_path])

        # 端口上已经有别的浏览器（典型：常驻 Chrome 的 9222）就直接报错，不杀 IDE。
        # 此前只看 TCP 是否监听，Chrome 在听就当 IDE 就绪，再把 Chrome 页面报错当启动错误返回。
        occupant = await asyncio.to_thread(_inspect_cdp_port, cdp_port)
        if occupant["listening"] and occupant["kind"] == "foreign":
            sample = occupant["sample"][0] if occupant["sample"] else "无 target"
            return _fail(
                ErrorCode.CDP_PORT_OCCUPIED,
                f"CDP 端口 {cdp_port} 已被其它程序占用（{occupant.get('browser') or '未知'}；"
                f"如 {sample}），IDE 无法在该端口开启 CDP。",
                hint=(
                    "换一个 cdp_port（如 9333）重试；之后 inspector / navigate / build 不传 cdp_port "
                    "会自动沿用本次 open 的端口。长期方案：环境变量 WECHAT_CDP_PORT 设默认。"
                ),
                extra={"cdp_port": cdp_port, "cdp_port_occupant": occupant},
            )

        await _kill_existing_ide(kill_pattern)
    else:
        cli_args = ["open"]
        cli_args.extend(_build_global_args(
            project_path=project_path,
            appid=params.appid,
            port=params.port,
            lang=params.lang,
        ))
        if sys.platform == "win32" and CLI_PATH.lower().endswith(".bat"):
            cmd_args = ["cmd", "/c", CLI_PATH] + cli_args
        else:
            cmd_args = [CLI_PATH] + cli_args

    try:
        kwargs: dict = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        proc = subprocess.Popen(
            cmd_args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **kwargs,
        )

        if params.cdp_enabled:
            # 这里起的是 GUI 主程序，正常情况下永不退出，等它没有意义。
            # 且 asyncio.to_thread(proc.wait) 的线程不可取消，超时后会一直挂着，
            # 拖住解释器退出。改为短暂轮询，只用于捕捉「起不来就立刻挂掉」。
            for _ in range(6):
                await asyncio.sleep(0.5)
                if proc.poll() is not None:
                    break
                if _port_listening(cdp_port):
                    break  # CDP 已监听说明进程活着，不必再等
            if proc.returncode not in (None, 0):
                return _fail(
                    ErrorCode.UNKNOWN_ERROR,
                    f"IDE 主程序启动后立即退出（返回码 {proc.returncode}）。",
                    hint="确认 IDE 未被其它实例占用，或 CDP 端口未被占用。",
                    extra={"cdp_port": cdp_port, "runtime": runtime},
                )
        else:
            # CLI 路径的 cli open 会正常退出，等它拿到结果
            try:
                await asyncio.wait_for(asyncio.to_thread(proc.wait), timeout=15)
            except asyncio.TimeoutError:
                pass

        cdp_note = f"CDP 调试端口已开启（{cdp_port}）" if params.cdp_enabled else ""

        # IDE 2.x(Electron) 两步式：进程已带 CDP 起来，再让 CLI 打开项目。
        # 必须等到 CDP 与 IDE 服务都监听后才能调 CLI，否则 CLI 会另起一个
        # 不带 CDP 的实例，我们这个反被单实例锁挤掉。
        project_opened = None
        cdp_ready = None
        if params.cdp_enabled and runtime == "electron":
            # Windows 2.x 的 .ide 端口是 stale 的（0c492ec 真机发现），等它会白等满 60s；
            # 改以 CDP 外壳 target 作第二判据，见 _wait_ide_ready 的 require_service。
            win_electron = sys.platform == "win32" and runtime == "electron"
            cdp_ready, service_ready = await _wait_ide_ready(
                cdp_port, timeout=60, require_service=not win_electron,
            )
            if not cdp_ready:
                return _fail(
                    ErrorCode.UNKNOWN_ERROR,
                    f"IDE 已启动但 CDP 端口 {cdp_port} 未监听。",
                    hint=(
                        f"该端口可能被占用（可用 curl 127.0.0.1:{cdp_port}/json/version "
                        "确认端口上是谁），换一个 cdp_port 重试。"
                    ),
                    extra={"cdp_port": cdp_port, "runtime": runtime},
                )
            if not service_ready and not win_electron:
                return _fail(
                    ErrorCode.UNKNOWN_ERROR,
                    "IDE 服务端口在 60 秒内未就绪，无法继续打开项目。",
                    hint="确认开发者工具的服务端口已开启（设置 → 安全设置 → 服务端口）。",
                    extra={"cdp_port": cdp_port, "runtime": runtime},
                )
            # Windows 2.x：即便外壳 target 在 60s 内也没出现，仍放行——CLI 自带服务发现，
            # 以下方 _run_cli 的实际连通结果为准（0c492ec 的兜底逻辑保留）。

        if params.cdp_enabled and runtime == "electron" and project_path:
            open_result = await _run_cli(
                "open", "--project", project_path, timeout=90,
            )
            project_opened = open_result["success"]
            if not project_opened:
                return _fail(
                    ErrorCode.UNKNOWN_ERROR,
                    "IDE 已带 CDP 启动，但打开项目失败。",
                    hint=(open_result.get("stderr") or "")[:200]
                    or "IDE 可能仍在初始化，稍后重试 wechat_ide(action='open')。",
                    extra={"cdp_port": cdp_port, "runtime": runtime},
                )

        # 走到这里 CDP 已在该端口就绪：记住它，同会话其它工具不传 cdp_port 时沿用
        if params.cdp_enabled:
            remember_cdp_port(cdp_port)

        # CDP 启动健康检查：等小程序 target 出现后采集 3 秒，检测启动阶段致命错误。
        # Console.enable 会回放缓冲区，加载阶段已发生的错误也能拿到，不必长采。
        targets_ready = None
        if params.cdp_enabled:
            # 等不到小程序 target 是「项目没在我们这个带 CDP 的实例里打开」的最强信号
            # （典型是单实例锁竞态：cli open 另起了一个不带 CDP 的实例）。不据此判失败
            # ——慢机器上可能只是没加载完——但要在返回里明示，别让调用方以为一切正常。
            targets_ready = await _wait_miniprogram_targets(cdp_port, timeout=8.0)
            cdp_result = await _run_node_script(
                "cdp_listener.js", "3", str(cdp_port), timeout=20,
            )
            raw_logs = cdp_result.get("data", cdp_result.get("logs", []))
            if not isinstance(raw_logs, list):
                raw_logs = []
            formatted = _format_cdp_logs_v2(raw_logs, "concise", 50, filter_startup_noise=True)
            error_count = formatted["summary"]["errors"]
            if error_count > 0:
                error_logs = [
                    log for log in formatted["logs"] if log["level"] == "error"
                ]
                return _fail(
                    ErrorCode.UNKNOWN_ERROR,
                    f"小程序启动阶段检测到 {error_count} 个错误，页面可能无法正常显示。",
                    hint="请先修复以下启动错误，再继续后续操作。",
                    extra={"startup_errors": error_logs, "cdp_summary": formatted["summary"]},
                )

        data: dict = {
            "cdp_enabled": params.cdp_enabled,
            "cdp_port": cdp_port if params.cdp_enabled else None,
        }
        if runtime:
            data["ide_runtime"] = runtime
        if project_opened is not None:
            data["project_opened"] = project_opened
        if cdp_ready is not None:
            data["cdp_ready"] = cdp_ready
        message = f"IDE 已在后台启动。{cdp_note}"
        if targets_ready is not None:
            data["miniprogram_targets_ready"] = targets_ready
            if not targets_ready:
                message += (
                    "。⚠ 8 秒内未在该 CDP 端口看到小程序 target（__pageframe__ / appservice）："
                    "项目可能没在这个实例里打开（单实例锁竞态）或仍在加载。"
                    "先 wechat_automator(action='start') 试探；不行则重试 wechat_ide(action='open')"
                )
        return _ok(data, message=message)
    except FileNotFoundError:
        return _fail(
            ErrorCode.CLI_NOT_FOUND,
            f"找不到微信开发者工具文件：{cmd_args[0]}",
            hint="请确认微信开发者工具已安装，或通过 WECHAT_DEVTOOLS_CLI 指定路径。",
        )
    except Exception as e:
        return _fail(ErrorCode.UNKNOWN_ERROR, f"启动失败：{type(e).__name__}: {e}")


async def _action_login(params: WechatIdeInput) -> str:
    """登录微信开发者工具，生成二维码供扫码。"""
    args = ["login"]
    if params.qr_format:
        args.extend(["--qr-format", params.qr_format])
    if params.qr_output:
        args.extend(["--qr-output", params.qr_output])
    if params.result_output:
        args.extend(["--result-output", params.result_output])
    if params.port is not None:
        args.extend(["--port", str(params.port)])
    if params.lang:
        args.extend(["--lang", params.lang])

    result = await _run_cli(*args, timeout=120)
    if result["success"]:
        return _ok({"stdout": result["stdout"]}, message="登录二维码已生成。")
    return _fail(ErrorCode.UNKNOWN_ERROR, result.get("stderr") or result.get("stdout") or "登录失败")


async def _action_is_login(params: WechatIdeInput) -> str:
    """检查微信开发者工具当前是否已登录。"""
    args = ["islogin"]
    args.extend(_build_global_args(project_path=params.project_path, appid=params.appid, port=params.port))
    result = await _run_cli(*args)
    logged_in = result["success"]
    return _ok(
        {"logged_in": logged_in, "stdout": result.get("stdout", "")},
        message="已登录" if logged_in else "未登录",
    )


async def _action_close(params: WechatIdeInput) -> str:
    """关闭指定小程序项目窗口。"""
    proj = _resolve_project_path(params.project_path)
    args = ["close", "--project", proj]
    if params.port is not None:
        args.extend(["--port", str(params.port)])
    result = await _run_cli(*args)
    if result["success"]:
        return _ok({}, message="项目窗口已关闭。")
    return _fail(ErrorCode.UNKNOWN_ERROR, result.get("stderr") or "关闭失败")


async def _wait_ide_exit(timeout: float = 10.0) -> bool | None:
    """等 IDE 进程真正退出。macOS 用 pgrep 轮询 .app 路径，Windows 用 tasklist 轮询主程序镜像名；
    判断不了（布局未知等）返回 None。

    真机（2.02.2608060）：`cli quit` 0.3s 就返回，Electron 各子进程要 ~10s 才退干净。
    不等的话紧接着的 open / 手动启动会撞上单实例锁。
    """
    if sys.platform == "win32":
        try:
            _, image_name, _ = _resolve_ide_executable_for_cdp()
        except Exception:
            return None
        is_alive = lambda: _windows_image_running(image_name)  # noqa: E731
    elif sys.platform == "darwin" and "/Contents/" in CLI_PATH:
        app_path = CLI_PATH.split("/Contents/", 1)[0]

        def is_alive() -> bool:
            probe = subprocess.run(
                ["pgrep", "-f", app_path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return getattr(probe, "returncode", 1) == 0
    elif sys.platform.startswith("linux"):
        try:
            _, kill_pattern, _ = _resolve_ide_executable_for_cdp()
        except Exception:
            return None

        def is_alive() -> bool:
            probe = subprocess.run(
                ["pgrep", "-f", kill_pattern],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return getattr(probe, "returncode", 1) == 0
    else:
        return None
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        if not is_alive():
            return True
        if asyncio.get_running_loop().time() >= deadline:
            return False
        await asyncio.sleep(0.5)


async def _action_quit(params: WechatIdeInput) -> str:
    """退出整个微信开发者工具 IDE，并等进程真正消失（macOS，上限 10s）。"""
    args = ["quit"]
    if params.port is not None:
        args.extend(["--port", str(params.port)])
    result = await _run_cli(*args)
    if not result["success"]:
        return _fail(ErrorCode.UNKNOWN_ERROR, result.get("stderr") or "退出失败")
    exited = await _wait_ide_exit()
    if exited is False:
        message = "IDE 已收到退出指令，但 10 秒内进程仍未完全退出。"
    else:
        message = "IDE 已退出。"
    return _ok({"exited": exited}, message=message)


def _http_get_json(port: int, path: str, timeout: float):
    """对本机回环端口发一次 GET，解析 JSON；任何失败返回 None。

    用 http.client 直连而不是 urllib：不经过代理配置，也不碰 ssl 模块
    （urllib 建 opener 会按 sys.platform 初始化证书链，跨平台单测里会炸）。
    """
    import http.client

    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        if resp.status != 200:
            return None
        return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None
    finally:
        try:
            conn.close()
        except Exception:
            pass


async def _probe_official_mcp(port: int, timeout: float = 1.5) -> dict | None:
    """探测开发者工具 2.x 内建 MCP 服务的心跳，返回解析后的 JSON，不通则 None。

    IDE 2.x 在 http://127.0.0.1:<idePort>/mcp 内建 Streamable HTTP MCP Server
    （2026-08-28 实测，2.02.2607271 RC；2.x 自 2026-08-18 起为官方 Stable），
    GET /mcp/heartbeat 返回 {"ok":true,"service":"mcp","running":true,"port":N,"sessions":N}。
    这里只做 GET 心跳，**不发 initialize**——那会在 IDE 侧登记一条已授权客户端记录。
    1.06 无此服务、IDE 未启动、端口漂移都表现为不通，一律返回 None 由调用方降级。
    """
    body = await asyncio.to_thread(_http_get_json, port, "/mcp/heartbeat", timeout)
    return body if isinstance(body, dict) else None


async def _action_status() -> str:
    """返回 MCP 服务运行状态和环境配置信息。"""
    project_path = DEFAULT_PROJECT_PATH or ""
    cli_path = CLI_PATH

    project_exists = os.path.isdir(project_path) if project_path else False
    cli_exists = os.path.exists(cli_path)
    node_ok, node_path = await _check_node_available()

    service_port_on = ide_state.read_service_port_enabled()
    ide_port = ide_state.read_ide_port()

    data: dict = {
        "mcp_version": __version__,
        "cli_path": cli_path,
        "cli_exists": cli_exists,
        "project_path": project_path or "未配置",
        "project_exists": project_exists,
        "node_available": node_ok,
        "node_path": node_path,
        # 由 IDE 自己落盘的运行时状态读出，读不到为 None（表示无法判断）
        "service_port_enabled": service_port_on,
        "ide_port": ide_port,
    }

    # 开发者工具 2.x 内建 MCP 服务探测（只读心跳）。available 为 True 时用户同时拥有
    # 官方 46+ 工具与本项目 7 工具，SKILL 据此把基础操作让给官方、本项目专注差异面。
    official_mcp: dict = {
        "available": False, "port": ide_port, "running": None, "sessions": None,
    }
    if ide_port:
        heartbeat = await _probe_official_mcp(ide_port)
        if heartbeat and heartbeat.get("ok"):
            official_mcp = {
                "available": True,
                "port": ide_port,
                "running": bool(heartbeat.get("running")),
                "sessions": heartbeat.get("sessions"),
            }
    data["official_mcp"] = official_mcp

    # CDP 端口：生效值（本会话 open 过的 > WECHAT_CDP_PORT / 9222）与端口上现在是谁
    effective_cdp_port = session_cdp_port() or DEFAULT_CDP_PORT
    cdp_occupant = await asyncio.to_thread(_inspect_cdp_port, effective_cdp_port)
    data["cdp_port"] = effective_cdp_port
    data["cdp_port_default"] = DEFAULT_CDP_PORT
    data["cdp_port_session"] = session_cdp_port()
    data["cdp_port_occupant"] = cdp_occupant
    # 项目窗口是否活着：端口上是 IDE 时看有没有小程序 target；不是 IDE 就不知道
    data["project_window_open"] = (
        cdp_occupant.get("miniprogram_targets", 0) > 0 if cdp_occupant["kind"] == "ide" else None
    )
    skill_version = _read_project_skill_version(project_path) if project_exists else None
    data["skill_version"] = skill_version

    if project_exists:
        config_path = os.path.join(project_path, "project.config.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                data["project_name"] = config.get("projectname", "未知")
                data["appid"] = config.get("appid", "未知")
                data["lib_version"] = config.get("libVersion", "未知")
            except Exception:
                pass

    hints = []
    if not cli_exists:
        if sys.platform.startswith("linux"):
            hints.append(
                f"CLI 文件不存在：{cli_path or '(未发现)'}，请设置 WECHAT_DEVTOOLS_CLI 指向 "
                "AppImage、解包目录的 bin/wechat-devtools-cli，或社区版安装目录"
            )
        else:
            hints.append(f"CLI 文件不存在：{cli_path}，请设置 WECHAT_DEVTOOLS_CLI 环境变量")
    if not project_exists:
        hints.append("项目路径未配置或不存在，请设置 WECHAT_PROJECT_PATH 环境变量")
    if not node_ok:
        hints.append("Node.js 未检测到，请安装并配置 PATH")
    if service_port_on is False:
        hints.append(
            "开发者工具的服务端口未开启（设置 → 安全设置 → 服务端口），"
            "这是 CLI_TIMEOUT 的头号原因，所有 CLI 操作都会超时"
        )
    if skill_version and skill_version != __version__:
        hints.append(
            f"项目内 skill 副本 {skill_version} 与 MCP {__version__} 不一致，SOP 口径可能已漂移："
            "npx -y skills add WaterTian/wechat-devtools-mcp/.agents/skills/wechat-devtools，"
            "或把仓库的 .agents/skills/wechat-devtools 整个复制过去"
        )
    if cdp_occupant["kind"] == "foreign":
        hints.append(
            f"CDP 端口 {effective_cdp_port} 被其它程序占用（{cdp_occupant.get('browser') or '未知'}），"
            "open 时请传 cdp_port=9333，或设置环境变量 WECHAT_CDP_PORT"
        )

    message = "状态正常" if not hints else "；".join(hints)
    if official_mcp["available"]:
        message += (
            f"。检测到开发者工具内建 MCP 服务（2.x，端口 {ide_port}）："
            "打开项目/编译/预览/上传/点击输入等基础操作可优先使用官方工具，"
            "本 MCP 专注长图截图、CDP 结构化日志与任务级 SOP"
        )
    return _ok(data, message=message)
