"""Linux support for the WeChat DevTools community builds.

The official Linux packages are not published by Tencent; the community
Electron build ships as an AppImage (and occasionally as an unpacked tree).
Two details make the bundled CLI unusable as a plain executable:

* its ``bin/wechat-devtools-cli`` launches ``bin/node``, a shell shim that runs
  Electron as Node with an extra ``--electron`` argument. The CLI's yargs
  parser slices that argument set as if it came from the IDE and drops the
  subcommand, so ``cli auto`` prints help instead of running.
* when launched from an AppImage the wrapper appends ``tail -f /etc/issue``
  after the command, which never returns.

Both disappear when the CLI entry point is executed by the Electron binary
with ``ELECTRON_RUN_AS_NODE=1``, which is what this module builds. An AppImage
is extracted once into the XDG cache so the same Electron binary can later be
used to start the IDE with CDP enabled.
"""

from __future__ import annotations

import fcntl
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

# Directories searched when WECHAT_DEVTOOLS_CLI is not set.
_CLI_CANDIDATES = (
    "/opt/wechat-devtools-appimage/wechat-devtools.AppImage",
    "/opt/wechat-devtools/wechat-devtools.AppImage",
    "/opt/wechat-devtools/bin/wechat-devtools-cli",
    "/usr/bin/wechat-devtools-cli",
    "/usr/local/bin/wechat-devtools-cli",
    "~/.local/bin/wechat-devtools-cli",
    "~/Applications/wechat-devtools.AppImage",
)

_CLI_INDEX = "resources/app.asar.unpacked/js/common/cli/index.js"
_ELECTRON = "electron/electron"


class LinuxDevtoolsError(RuntimeError):
    """A Linux devtools layout could not be resolved."""


def default_cli_path() -> str:
    """Best-effort CLI path for Linux. Returns ``""`` when nothing is found."""
    for name in ("wechat-devtools-cli", "wechat-devtools"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in _CLI_CANDIDATES:
        path = Path(candidate).expanduser()
        if path.exists():
            return str(path)
    return ""


def _root_if_valid(base: Path) -> Path | None:
    if (base / _ELECTRON).is_file() and (base / _CLI_INDEX).is_file():
        return base
    return None


def _cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "wechat-devtools-mcp"


def _appimage_root(appimage: Path) -> Path:
    """Extract an AppImage once and return its unpacked root.

    The cache key includes size and mtime, so upgrading the AppImage produces a
    new tree instead of reusing the old binary.
    """
    override = os.environ.get("WECHAT_DEVTOOLS_ROOT")
    if override:
        root = Path(override).expanduser()
        if _root_if_valid(root):
            return root
        raise LinuxDevtoolsError(f"WECHAT_DEVTOOLS_ROOT 不是有效的开发者工具目录：{root}")

    stat = appimage.stat()
    key = hashlib.sha256(
        f"{appimage.resolve()}:{stat.st_size}:{stat.st_mtime_ns}".encode()
    ).hexdigest()[:16]
    dest = _cache_dir() / "appimage" / key
    root = dest / "squashfs-root"
    if _root_if_valid(root):
        return root

    dest.mkdir(parents=True, exist_ok=True)
    with open(dest / ".lock", "w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if _root_if_valid(root):
            return root

        tmp = dest / f".extract-{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        try:
            result = subprocess.run(
                [str(appimage), "--appimage-extract"],
                cwd=tmp,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=300,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            shutil.rmtree(tmp, ignore_errors=True)
            raise LinuxDevtoolsError(f"解压 AppImage 失败：{exc}") from exc
        extracted = tmp / "squashfs-root"
        if result.returncode != 0 or not _root_if_valid(extracted):
            detail = (result.stderr or b"").decode("utf-8", "replace")[:200]
            shutil.rmtree(tmp, ignore_errors=True)
            raise LinuxDevtoolsError(
                "AppImage 解压后没有找到 electron/ CLI 入口"
                + (f"：{detail}" if detail else "")
            )
        shutil.rmtree(root, ignore_errors=True)
        os.replace(extracted, root)
        shutil.rmtree(tmp, ignore_errors=True)
    return root


def find_root(cli_path: str) -> Path | None:
    """Locate the install root that contains both Electron and the CLI entry."""
    path = Path(cli_path).expanduser()
    if path.suffix == ".AppImage":
        return _appimage_root(path)

    seen: set[Path] = set()
    for candidate in (path, path.resolve()):
        for base in (candidate.parent, candidate.parent.parent):
            if base in seen:
                continue
            seen.add(base)
            root = _root_if_valid(base)
            if root:
                return root
    return None


def launcher_dir(root: Path) -> Path:
    """A cwd with a ``wechat-devtools`` script for ``cli open`` to spawn.

    The CLI starts the IDE with ``./wechat-devtools . --cli ...`` relative to
    its working directory. Community trees only have ``bin/wechat-devtools``,
    so give the CLI a small wrapper that ignores the ``.`` and forwards the
    rest to the Electron binary.
    """
    key = hashlib.sha256(str(root).encode()).hexdigest()[:16]
    dest = _cache_dir() / "launchers" / key
    dest.mkdir(parents=True, exist_ok=True)
    script = (
        "#!/bin/bash\n"
        "unset ELECTRON_RUN_AS_NODE\n"
        f'exec "{root / _ELECTRON}" --no-sandbox "{root / "resources" / "app"}" '
        '"${@:2}" --enable-service-port\n'
    )
    path = dest / "wechat-devtools"
    try:
        current = path.read_text(encoding="utf-8")
    except OSError:
        current = None
    if current != script:
        path.write_text(script, encoding="utf-8")
        path.chmod(0o755)
    return dest


def build_cli_command(
    cli_path: str, args: list[str]
) -> tuple[list[str], dict[str, str], Path | None]:
    """Return command, extra env and cwd for a CLI invocation.

    Falls back to the path as given when the install tree is not recognised,
    which keeps wrappers and custom builds working.
    """
    root = find_root(cli_path)
    if root:
        return (
            [str(root / _ELECTRON), str(root / _CLI_INDEX), *args],
            {"ELECTRON_RUN_AS_NODE": "1"},
            launcher_dir(root),
        )
    return [cli_path, *args], {}, None


def ide_launcher(root: Path) -> list[str]:
    """Electron command prefix for starting the IDE with extra flags."""
    return [str(root / _ELECTRON), "--no-sandbox", str(root / "resources" / "app")]


def ide_kill_pattern(root: Path) -> str:
    return str(root / _ELECTRON)
