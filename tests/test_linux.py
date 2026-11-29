"""Linux support keeps the same tool surface; these tests cover the mapping
from a community install to the CLI/IDE commands the rest of the server uses."""

import os
import stat

from wechat_devtools_mcp.core import ide_state, platform_linux


def _install(root):
    (root / "electron").mkdir(parents=True)
    electron = root / "electron" / "electron"
    electron.write_text("#!/bin/sh\n")
    electron.chmod(electron.stat().st_mode | stat.S_IXUSR)
    index = root / "resources" / "app.asar.unpacked" / "js" / "common" / "cli" / "index.js"
    index.parent.mkdir(parents=True)
    index.write_text("// cli\n")
    bin_dir = root / "bin"
    bin_dir.mkdir()
    cli = bin_dir / "wechat-devtools-cli"
    cli.write_text("#!/bin/sh\n")
    cli.chmod(cli.stat().st_mode | stat.S_IXUSR)
    return cli


def test_find_root_from_packaged_tree(tmp_path):
    cli = _install(tmp_path / "devtools")
    assert platform_linux.find_root(str(cli)) == tmp_path / "devtools"


def test_build_cli_command_uses_electron(tmp_path):
    cli = _install(tmp_path / "devtools")
    cmd, env, cwd = platform_linux.build_cli_command(str(cli), ["auto", "--auto-port", "9420"])
    assert cmd[:2] == [
        str(tmp_path / "devtools" / "electron" / "electron"),
        str(
            tmp_path
            / "devtools"
            / "resources"
            / "app.asar.unpacked"
            / "js"
            / "common"
            / "cli"
            / "index.js"
        ),
    ]
    assert cmd[2:] == ["auto", "--auto-port", "9420"]
    assert env == {"ELECTRON_RUN_AS_NODE": "1"}
    assert (cwd / "wechat-devtools").is_file()
    script = (cwd / "wechat-devtools").read_text()
    assert "${@:2}" in script
    assert "--enable-service-port" in script


def test_unknown_layout_falls_back_to_the_given_path(tmp_path):
    cli = tmp_path / "custom-wrapper"
    cli.write_text("#!/bin/sh\n")
    cmd, env, cwd = platform_linux.build_cli_command(str(cli), ["islogin"])
    assert cmd == [str(cli), "islogin"]
    assert env == {}
    assert cwd is None


def test_default_cli_path_prefers_which(monkeypatch, tmp_path):
    cli = tmp_path / "wechat-devtools-cli"
    cli.write_text("")
    monkeypatch.setattr(platform_linux.shutil, "which", lambda name: str(cli) if name == "wechat-devtools-cli" else None)
    assert platform_linux.default_cli_path() == str(cli)


def test_default_cli_path_scans_candidates(monkeypatch, tmp_path):
    cli = tmp_path / "wechat-devtools.AppImage"
    cli.write_text("")
    monkeypatch.setattr(platform_linux.shutil, "which", lambda name: None)
    monkeypatch.setattr(platform_linux, "_CLI_CANDIDATES", (str(cli),))
    assert platform_linux.default_cli_path() == str(cli)


def test_appimage_is_extracted_once(tmp_path, monkeypatch):
    appimage = tmp_path / "wechat-devtools.AppImage"
    appimage.write_text(
        "#!/bin/sh\n"
        "mkdir -p squashfs-root/electron squashfs-root/resources/app.asar.unpacked/js/common/cli\n"
        "printf '#!/bin/sh\\n' > squashfs-root/electron/electron\n"
        "printf '// cli\\n' > squashfs-root/resources/app.asar.unpacked/js/common/cli/index.js\n"
    )
    appimage.chmod(0o755)
    cache = tmp_path / "cache"
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    monkeypatch.delenv("WECHAT_DEVTOOLS_ROOT", raising=False)

    root = platform_linux.find_root(str(appimage))
    assert root is not None
    assert (root / "electron" / "electron").is_file()
    assert root.parent.parent == cache / "wechat-devtools-mcp" / "appimage"
    # a second call reads the cached tree instead of running the AppImage
    appimage.chmod(0o644)
    assert platform_linux.find_root(str(appimage)) == root


def test_devtools_root_override(tmp_path, monkeypatch):
    root = tmp_path / "tree"
    _install(root)
    monkeypatch.setenv("WECHAT_DEVTOOLS_ROOT", str(root))
    assert platform_linux.find_root(str(tmp_path / "missing.AppImage")) == root


def test_ide_launcher_and_kill_pattern(tmp_path):
    root = _install(tmp_path / "devtools").parent.parent
    assert platform_linux.ide_launcher(root) == [
        str(root / "electron" / "electron"),
        "--no-sandbox",
        str(root / "resources" / "app"),
    ]
    assert platform_linux.ide_kill_pattern(root) == str(root / "electron" / "electron")


def test_state_files_cover_both_linux_layouts(tmp_path, monkeypatch):
    home = tmp_path / "home"
    direct = home / ".config" / "wechat-devtools" / "app" / "Default"
    hashed = home / ".config" / "wechat-devtools" / "app" / "abc123" / "Default"
    direct.mkdir(parents=True)
    hashed.mkdir(parents=True)
    (direct / ".ide").write_text("31116")
    (hashed / ".cli").write_text("3799")
    (direct / ".ide-status").write_text("On")

    monkeypatch.setattr(ide_state.os.path, "expanduser", lambda path: str(home) if path == "~" else path)
    assert ide_state.read_ide_port() == 31116
    assert ide_state.read_cli_port() == 3799
    assert ide_state.read_service_port_enabled() is True


def test_clear_stale_ports_keeps_live_ports(tmp_path, monkeypatch):
    home = tmp_path / "home"
    profile = home / ".config" / "wechat-devtools" / "app" / "Default"
    profile.mkdir(parents=True)
    (profile / ".ide").write_text("1")
    (profile / ".cli").write_text("2")
    monkeypatch.setattr(ide_state.os.path, "expanduser", lambda path: str(home) if path == "~" else path)
    monkeypatch.setattr(ide_state, "_port_open", lambda port: port == 2)
    removed = ide_state.clear_stale_ports()
    assert [os.path.basename(p) for p in removed] == [".ide"]
    assert not (profile / ".ide").exists()
    assert (profile / ".cli").exists()


def test_resolve_ide_executable_on_linux(tmp_path, monkeypatch):
    from wechat_devtools_mcp.tools import ide

    root = tmp_path / "devtools"
    cli = _install(root)
    monkeypatch.setattr(ide.sys, "platform", "linux")
    monkeypatch.setattr(ide, "CLI_PATH", str(cli))
    cmd, kill, runtime = ide._resolve_ide_executable_for_cdp()
    assert runtime == "electron"
    assert cmd[:2] == [str(root / "electron" / "electron"), "--no-sandbox"]
    assert kill == str(root / "electron" / "electron")
