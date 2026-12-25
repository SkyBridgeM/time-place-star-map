from __future__ import annotations

import sys
import types
from pathlib import Path


def test_launch_reports_old_python() -> None:
    from launch import python_version_error

    assert python_version_error((3, 11))
    assert python_version_error((3, 12)) is None


def test_launch_dependency_check_is_display_oriented(monkeypatch) -> None:
    import launch

    def fake_find_spec(name: str):
        return None if name == "fastapi" else object()

    monkeypatch.setattr(launch.importlib.util, "find_spec", fake_find_spec)
    assert launch.missing_dependencies() == ["FastAPI"]


def test_platform_launchers_are_relative_and_present() -> None:
    root = Path(__file__).parents[1]
    launchers = (
        "Setup Star Map.bat",
        "Start Star Map.bat",
        "Setup Star Map.command",
        "Start Star Map.command",
        "setup-star-map.sh",
        "start-star-map.sh",
    )
    for name in launchers:
        path = root / name
        assert path.exists()
        text = path.read_text(encoding="utf-8")
        assert "yudi" not in text
        assert "/Users/" not in text
        assert "/home/" not in text
    assert (root / "launch.py").exists()


def test_remote_host_guard_classifies_loopback_only() -> None:
    from app import is_loopback_host

    assert is_loopback_host("127.0.0.1")
    assert is_loopback_host("::1")
    assert is_loopback_host("localhost")
    assert not is_loopback_host("0.0.0.0")
    assert not is_loopback_host("192.168.1.20")


def test_application_version():
    import json
    import tomllib

    from time_place_star_map import __version__

    root = Path(__file__).resolve().parents[1]
    assert (
        tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
        == __version__
    )
    desktop = root / "desktop"
    core = root / "rust/starmap-core/Cargo.toml"
    version = tomllib.loads(core.read_text())["package"]["version"]
    assert tomllib.loads((desktop / "Cargo.toml").read_text())["package"]["version"] == version
    assert json.loads((desktop / "tauri.conf.json").read_text())["version"] == version == "2.0.0"
    studio = root / "time_place_star_map/studio"
    assert f"<small>{__version__}</small>" in (studio / "index.html").read_text(encoding="utf-8")
    script = (studio / "studio.js").read_text(encoding="utf-8")
    assert f'version: desktop ? "{version}" : "{__version__}"' in script
    assert 'schema_version: "1.4"' in script


def test_launcher_handles_ctrl_c_without_traceback(monkeypatch, capsys) -> None:
    import launch

    fake_app = types.ModuleType("app")

    def stop_server(_argv=None):
        raise KeyboardInterrupt

    fake_app.main = stop_server
    monkeypatch.setattr(launch, "check_environment", lambda: [])
    monkeypatch.setitem(sys.modules, "app", fake_app)

    assert launch.main([]) == 0
    assert capsys.readouterr().out == ""
