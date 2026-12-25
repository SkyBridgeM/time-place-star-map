"""macOS-only external QA harness. The release build does not use Python."""
import ctypes
import hashlib
import json
import os
import plistlib
import select
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import psutil
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rust/qa"))
from regression import inspect_files

BUNDLE = ROOT / "desktop/target/release/bundle"
DMG = BUNDLE / "dmg/StarMap Studio_2.0.0_aarch64.dmg"
APP = BUNDLE / "macos/StarMap Studio.app"
EXE = Path("Contents/MacOS/star-map-desktop")
CACHE = Path("Library/Caches/time-place-star-map")
OWNER = ctypes.CDLL(None).responsibility_get_pid_responsible_for_pid
CLOCK = time.perf_counter
CASES = ("celestial", "celestial-pine", "folio", "oriental", "horizon",
         "meridian", "museum", "editorial", "archive")
FORMATS = ("svg", "png", "pdf")


def run(*cmd, **opts):
    return subprocess.run(cmd, check=True, **opts)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def scan(app):
    paths = [Path(base) / name for base, dirs, files in os.walk(app, followlinks=False)
             for name in dirs + files]
    assert not any(p.is_symlink() or "python" in p.name.lower() or
                   p.suffix in (".py", ".pyc", ".pyo", ".pyz") for p in paths)
    files = sorted(p for p in paths if p.is_file())
    kinds = subprocess.check_output(["/usr/bin/file", "-b", *files], text=True).splitlines()
    macho = [p for p, kind in zip(files, kinds, strict=True) if "Mach-O" in kind]
    assert macho == [app / EXE]
    assert all(p == app / EXE or not os.access(p, os.X_OK) for p in files)
    links = subprocess.check_output(["otool", "-L", app / EXE], text=True).splitlines()[1:]
    assert links and all(x.strip().startswith(("/System/Library/", "/usr/lib/")) for x in links)
    binary = (app / EXE).read_bytes()
    for marker in (b"TPSM_ACCEPTANCE", b"Saved.starmap", b"Studio.tiff",
                   b"TPSM_TOKEN", b"PyInstaller", b"Python.framework", b"originalExported"):
        assert marker not in binary, marker
    assert plistlib.loads((app / "Contents/Info.plist").read_bytes())["CFBundleShortVersionString"] == "2.0.0"
    run("codesign", "--verify", "--strict", app)
    return dict(files={str(p.relative_to(app)): digest(p) for p in files},
                app=sum(p.stat().st_size for p in files), macho=len(macho), links=links)


@contextmanager
def mount(dmg, root):
    mountpoint = root / "mounted"
    mountpoint.mkdir(exist_ok=True)
    run("hdiutil", "verify", dmg)
    run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mountpoint, dmg)
    try:
        yield mountpoint / APP.name
    finally:
        run("hdiutil", "detach", mountpoint)


def private_dmg(root):
    # Keep the public app and DMG byte-identical. Re-sign only our private copy.
    stage = root / "private"
    app = stage / APP.name
    with mount(DMG, root) as mounted:
        shutil.copytree(mounted, app, symlinks=True)
        assert scan(app) == scan(APP)
    cli = ["cargo", "tauri"] if shutil.which("cargo-tauri") else ["npx", "--yes", "@tauri-apps/cli@2.13.1"]
    try:
        run(*cli, "build", "--no-bundle", "--features", "acceptance", "--", "--locked", cwd=ROOT / "desktop")
        shutil.copy2(BUNDLE.parent / EXE.name, app / EXE)
        assert b"TPSM_ACCEPTANCE" in (app / EXE).read_bytes()
    finally:
        run(*cli, "build", "--no-bundle", "--", "--locked", cwd=ROOT / "desktop")
    run("codesign", "--force", "--sign", "-", app)
    dmg = root / "acceptance.dmg"
    run("hdiutil", "create", "-format", "UDZO", "-volname", "Studio QA", "-srcfolder", stage, dmg)
    return dmg


def webkit():
    return {p.pid: p.info["name"] for p in psutil.process_iter(["name"])
            if (p.info["name"] or "").startswith("com.apple.WebKit.")}


def measure(exe, out, kill):
    out.mkdir()
    sample = json.loads((ROOT / "rust/qa/sydney.json").read_text())
    config = sample["config"]
    config["display_metadata"].update(title="Southern Sky", custom_message="那一夜 · Just us")
    table = json.loads((ROOT / "rust/starmap-core/data/design.json").read_text())
    config["studio"].update(edition="celestial", language="both", inks=table["originals"][:4])
    project = out / "Sydney.starmap"
    project.write_text(json.dumps(sample, ensure_ascii=False))
    source = digest(project)
    home = out / "home"
    for subdir in ("skyfield", "stellarium", "fonts"):
        shutil.copytree(Path.home() / CACHE / subdir, home / CACHE / subdir)
    env = dict(HOME=str(home), TMPDIR=str(out), PATH="/usr/bin:/bin", LANG="en_US.UTF-8",
               TPSM_CACHE_DIR=str(home / CACHE))
    if not kill:
        env["TPSM_ACCEPTANCE"] = "measure"
    baseline = set(webkit())
    t0 = CLOCK()
    app = subprocess.Popen([exe, project], cwd=out, env=env, stdout=subprocess.PIPE,
                           stderr=(out / "stderr.log").open("w"), bufsize=0)
    proc = psutil.Process(app.pid)
    owner = OWNER(app.pid)
    wk = {}
    row = dict(pid=app.pid, kill=kill, webkit=wk, exports={}, log=[], port_checks=0)

    def inspect():
        wk.update({pid: name for pid, name in webkit().items()
                   if pid not in baseline and OWNER(pid) in (owner, app.pid)})
        assert any("WebContent" in name for name in wk.values()), wk
        assert not proc.children(recursive=True)
        for pid in [proc.pid, *wk]:
            try:
                assert not psutil.Process(pid).net_connections(kind="inet"), pid
                row["port_checks"] += 1
            except psutil.NoSuchProcess:
                continue

    def rss():
        shell = proc.memory_info().rss
        web = 0
        for pid in wk:
            try:
                web += psutil.Process(pid).memory_info().rss
            except psutil.NoSuchProcess:
                continue
        return dict(shell=shell, web=web, total=shell + web)

    def read(expected):
        assert select.select([app.stdout], [], [], 65)[0], expected
        line = app.stdout.readline().decode().strip()
        elapsed = (CLOCK() - t0) * 1000
        print(out.name, line, round(elapsed, 1), flush=True)
        assert line == expected, (line, expected)
        row["log"].append([line, elapsed])
        return elapsed

    try:
        if kill:
            time.sleep(3)
            inspect()
            row["idle"] = rss()
            start = CLOCK()
            app.kill()
        else:
            row["loaded_ms"] = read("LOADED")
            row["preview_ms"] = read("PREVIEW")
            time.sleep(2.7)
            inspect()
            row["idle"] = rss()
            read("END saveAs starmap")
            read("END save starmap")
            for case in CASES:
                inspect()
                for fmt in FORMATS:
                    begin = read("BEGIN " + fmt)
                    peak = rss()
                    count = 1
                    while not select.select([app.stdout], [], [], .005)[0]:
                        sample = rss()
                        count += 1
                        if sample["total"] > peak["total"]:
                            peak = sample
                        assert CLOCK() - t0 - begin / 1000 < 90
                    end = read("END export " + fmt)
                    row["exports"][case + "." + fmt] = dict(ms=end-begin, peak=peak, samples=count)
            for index in range(8):
                read(f"ROW {index}")
            read("MATRIX")
            inspect()
            read("DONE")
            start = CLOCK()
        row["exit"] = app.wait(timeout=10)
        assert row["exit"] == (-9 if kill else 0)
        while any(psutil.pid_exists(pid) for pid in wk) and CLOCK() - start < 10:
            time.sleep(.05)
        row["cleanup_ms"] = (CLOCK() - start) * 1000
        row["remaining"] = [pid for pid in [app.pid, *wk] if psutil.pid_exists(pid)]
        assert not row["remaining"], row["remaining"]
        assert source == digest(project)
        return row
    finally:
        if app.poll() is None:
            app.kill()
            app.wait()


def verify(out, row, quartz):
    (folder,) = out.glob("results-*")
    doc = json.loads((folder / "Saved.starmap").read_text())
    assert doc["schema_version"] == "1.4" and doc["version"] == "2.0.0"
    cfg = doc["config"]
    assert cfg["display_metadata"]["custom_message"] == "愿你每次抬头，都能找到回家的星光。"
    assert cfg["event"]["timezone"] == "Australia/Sydney" and len(cfg["studio"]["inks"]) == 8
    row["checks"] = [inspect_files(folder, name) for name in CASES]
    for name, metrics in row["exports"].items():
        metrics.update(bytes=(folder / name).stat().st_size, sha256=digest(folder / name))
    raster = run(quartz, "--pdf", *(folder / (case + ".pdf") for case in CASES),
                 capture_output=True, text=True)
    (folder / "quartz.log").write_text(raster.stdout + raster.stderr)
    assert not raster.stderr and len(raster.stdout.splitlines()) == 18, raster.stderr
    with Image.open(folder / "Studio.tiff") as shot:
        shot.save(folder / "Studio.png")
    row["folder"] = str(folder.relative_to(ROOT))


def main():
    root = Path(tempfile.mkdtemp(prefix="m2-", dir=ROOT / "build"))
    print(root, flush=True)
    quartz = root / "quartz"
    run("swiftc", ROOT / "rust/qa/quartz.swift", "-o", quartz)
    data = dict(package=scan(APP), dmg=DMG.stat().st_size, sha256=digest(DMG), runs=[])
    qa = private_dmg(root)
    data["private_sha256"] = digest(qa)
    for i in range(1, 4):
        for kill, image in [(False, qa), (True, DMG)]:
            out = root / (("release" if kill else "round") + str(i))
            app = root / (out.name + "-copy") / APP.name
            with mount(image, root) as mounted:
                shutil.copytree(mounted, app, symlinks=True)
                assert digest(mounted / EXE) == digest(app / EXE)
            if kill:
                assert scan(app) == data["package"]
            row = measure(app / EXE, out, kill)
            if not kill:
                verify(out, row, quartz)
            data["runs"].append(row)
            (root / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    # Compare desktop output (3 mm bleed selected) with a fresh zero-bleed
    # export from the linked core through its public CLI.
    run("cargo", "build", "--release", "--locked", cwd=ROOT / "rust")
    first = data["runs"][0]
    for case in CASES[:2]:
        zero = root / (case + "-no-bleed.png")
        run(ROOT / "rust/target/release/starmap-cli", "export",
            ROOT / first["folder"] / "Saved.starmap", "--format", "png", "--bleed", "0",
            "--palette", "pine" if case.endswith("-pine") else "original", "--out", zero)
        assert digest(zero) == first["exports"][case + ".png"]["sha256"]
    for name in data["runs"][0]["exports"]:
        assert len({r["exports"][name]["sha256"] for r in data["runs"] if not r["kill"]}) == 1, name
    assert digest(DMG) == data["sha256"] and scan(APP) == data["package"]
    print("PASS", root)


if __name__ == "__main__":
    main()
