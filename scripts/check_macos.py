"""Check the packaged engine, print files and opt-in desktop integration on macOS."""

import base64
import ctypes
import hashlib
import json
import os
import select
import shutil
import socket
import subprocess
import sys
import time
from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import mkdtemp
from xml.etree import ElementTree

import httpx
import psutil
from fix_macos_bundle import ROOT, entries
from PIL import Image
from pypdf import PdfReader

EVENT = dict(
    place="Sydney",
    latitude=-33.86,
    longitude=151.21,
    timezone="Australia/Sydney",
    date="2024-07-18",
    time="21:00",
)
EDITS = dict(title="Southern Sky", custom_message="那一夜 · Just us")
PROJECT = dict(
    format="time-place-star-map",
    schema_version="1.4",
    config=dict(
        event=EVENT,
        display_metadata=EDITS,
        studio=dict(edition="celestial", language="both"),
        print=dict(paper_size="A2", bleed_mm=3, reading_page=True),
    ),
)


def inspect_file(fmt, data):
    if fmt == "svg":
        svg = ElementTree.fromstring(data)
        assert [svg.get(k) for k in ("width", "height", "viewBox")] == [
            "426mm",
            "600mm",
            "0 0 426 600",
        ]
        paths = len(svg.findall(".//{*}path"))
        assert paths and not svg.findall(".//{*}text")
        (image,) = svg.findall(".//{*}image")
        mime, encoded = image.get("href").split(",")
        assert mime == "data:image/jpeg;base64"
        with Image.open(BytesIO(base64.b64decode(encoded, validate=True))) as im:
            im.load()
            assert im.size == (5050, 5050)
            return dict(paths=paths, image=im.size, **svg.attrib)
    if fmt == "png":
        with Image.open(BytesIO(data)) as im:
            im.load()
            assert im.size == (round(4000 * 420 / 594), 4000) and im.format == "PNG"
            return im.size
    doc = PdfReader(BytesIO(data))
    scaling = doc.trailer["/Root"]["/ViewerPreferences"]["/PrintScaling"]
    assert len(doc.pages) == 2 and scaling == "/None"
    boxes = []
    for page in doc.pages:
        coords = {}
        for k in ("MediaBox", "BleedBox", "TrimBox"):
            actual = [float(pt) * 25.4 / 72 for pt in page["/" + k]]
            expected = [3, 3, 423, 597] if k == "TrimBox" else [0, 0, 426, 600]
            assert max(abs(a - b) for a, b in zip(actual, expected, strict=True)) < 0.02
            coords[k] = actual
        boxes.append(coords)
    return dict(scaling=scaling, pages=boxes)


CLOCK = time.perf_counter
BUNDLE = ROOT / "desktop/target/release/bundle"
APP = BUNDLE / "macos/StarMap Studio.app"
SOURCE = ROOT / "dist/StarMap"
RESOURCE = Path("Contents/Resources/StarMap")
RESPONSIBLE = ctypes.CDLL(None).responsibility_get_pid_responsible_for_pid


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def manifest(root):
    return {
        str(p.relative_to(root)): digest(p)
        for p in entries(root)
        if not p.is_symlink() and p.is_file()
    }


def sizes(copy):
    (dmg,) = (BUNDLE / "dmg").glob("*.dmg")
    assert manifest(APP) == manifest(copy)
    original = manifest(SOURCE)
    assert original == manifest(copy / RESOURCE)
    links = [p for p in entries(SOURCE) if p.is_symlink()]
    files = [p for p in entries(APP) if not p.is_symlink() and p.is_file()]
    binaries = {}
    for i in range(0, len(files), 100):
        batch = files[i : i + 100]
        types = subprocess.check_output(
            ["/usr/bin/file", "-b", *batch], text=True, errors="replace"
        ).splitlines()
        for p, kind in zip(batch, types, strict=True):
            if "Mach-O" in kind:
                binaries[str(p.relative_to(APP))] = kind
    assert binaries and len(binaries) == len({digest(APP / k) for k in binaries})
    return dict(
        app=sum(p.stat().st_size for p in files),
        dmg=dmg.stat().st_size,
        dmg_sha256=digest(dmg),
        files=len(files),
        binary_types=Counter(binaries.values()),
        macho=binaries,
        unique_macho=len({digest(APP / k) for k in binaries}),
        resource_files=len(original),
        resource_bytes=sum((SOURCE / k).stat().st_size for k in original),
        aliases=sum(p.stat().st_size for p in links if p.is_file()),
        dir_links=[str(p.relative_to(SOURCE)) for p in links if p.is_dir()],
        shell=(APP / "Contents/MacOS/star-map-desktop").stat().st_size,
    )


def webkit():
    return {
        p.pid: p.info["name"]
        for p in psutil.process_iter(["name"])
        if (p.info["name"] or "").startswith("com.apple.WebKit.")
    }


def check_port(port):
    with socket.socket() as sock:
        sock.settimeout(0.1)
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            return False
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
        return True


def verify(out):
    (saved,) = out.glob("results-*/Saved.starmap")
    doc = json.loads(saved.read_text())
    assert doc["schema_version"] == "1.4"
    for key, fields in PROJECT["config"].items():
        assert fields.items() <= doc["config"][key].items()
    result = dict(saved=doc)
    for fmt in ("svg", "png", "pdf"):
        path = saved.with_suffix("." + fmt)
        result[fmt] = dict(
            bytes=path.stat().st_size,
            sha256=digest(path),
            checks=inspect_file(fmt, path.read_bytes()),
        )
    assert result["png"]["sha256"] == digest(out.parent / "zero.png")
    return result


def measure(exe, out, kill):
    out.mkdir()
    project = out / "Sydney.starmap"
    project.write_text(json.dumps(PROJECT, ensure_ascii=False))
    env = dict(
        HOME=str(out.parent / "home"),
        TMPDIR=str(out),
        PATH="/usr/bin:/bin",
        LANG="en_US.UTF-8",
        TPSM_ACCEPTANCE="kill" if kill else "measure",
    )
    baseline = webkit()
    start = CLOCK()
    app = subprocess.Popen(
        [exe, project],
        cwd=out,
        env=env,
        stdout=subprocess.PIPE,
        stderr=(out / "stderr.log").open("w"),
        bufsize=0,
    )
    r = dict(pid=app.pid, mode=env["TPSM_ACCEPTANCE"], log=[])
    main = psutil.Process(app.pid)
    owner = RESPONSIBLE(app.pid)

    def group():
        return {
            pid: name
            for pid, name in webkit().items()
            if pid not in baseline and RESPONSIBLE(pid) in (owner, app.pid)
        }

    def rss():
        by_pid = {
            pid: psutil.Process(pid).memory_info().rss
            for pid in wk
            if psutil.pid_exists(pid)
        }
        shell, engine = main.memory_info().rss, child.memory_info().rss
        web = sum(by_pid.values())
        return dict(
            shell=shell,
            web=web,
            engine=engine,
            total=shell + web + engine,
            web_pids=by_pid,
        )

    def read():
        assert select.select([app.stdout], [], [], 90)[0], "timeout"
        line = app.stdout.readline().decode().strip()
        t = CLOCK()
        print(out.name, line, round(t - start, 4), flush=True)
        assert line and line != "FAILED", r
        r["log"].append([line, t - start])
        return line, t

    try:
        line, t = read()
        label, engine, port, offline = line.split()
        assert (label, offline) == ("READY", "true")
        child = psutil.Process(int(engine))
        port = int(port)
        r.update(engine=child.pid, port=port, ready_ms=1000 * (t - start))
        assert child.ppid() == app.pid and Path(child.exe()).is_relative_to(
            exe.parents[1]
        )
        line, t = read()
        assert line == "LOADED"
        r.update(loaded_ms=1000 * (t - start))
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False
        ) as client:
            r["auth"] = [
                client.get("/studio/api/data-status", headers=h).status_code
                for h in (
                    {},
                    {"Authorization": "Bearer invalid"},
                    {"Host": "outside.invalid"},
                    {"Origin": "http://127.0.0.1:1"},
                )
            ]
            assert r["auth"] == [401, 401, 403, 403]
        if kill:
            time.sleep(0.5)
            closing = CLOCK()
            app.kill()
        else:
            line, t = read()
            assert line == "PREVIEW"
            r["preview_ms"] = 1000 * (t - start)
            time.sleep(4.5)
            wk = group()
            assert any("WebContent" in name for name in wk.values())
            r.update(webkit=wk, idle=rss())
            for expected in (
                "END saveAs starmap",
                "END save starmap",
                "BEGIN svg",
                "END export svg",
                "BEGIN png",
                "END export png",
                "BEGIN pdf",
            ):
                line, t = read()
                assert line == expected
            wk = group()
            samples = []
            while True:
                samples.append(rss())
                if select.select([app.stdout], [], [], 0.005)[0]:
                    break
                assert CLOCK() - t < 100
            line, end = read()
            assert line == "END export pdf"
            r.update(
                pdf_webkit=wk,
                peak=max(samples, key=lambda x: x["total"]),
                samples=len(samples),
                pdf_s=end - t,
            )
            line, closing = read()
            assert line == "DONE"
        r["exit"] = app.wait(timeout=8)
        assert r["exit"] == (-9 if kill else 0)
        while child.is_running() or not check_port(port):
            assert CLOCK() - closing < 5
            time.sleep(0.01)
        r.update(clean_ms=1000 * (CLOCK() - closing), port_rebound=True)
        time.sleep(0.5)
        r["remaining"] = [
            p.pid for p in psutil.process_iter(["name"]) if p.info["name"] == "StarMap"
        ]
        assert not r["remaining"] and not child.is_running() and check_port(port)
        if not kill:
            r["webkit_remaining"] = sorted(set(group()) & set(wk))
            r.update(verify(out))
        return r
    finally:
        if app.poll() is None:
            app.kill()
            app.wait()


if __name__ == "__main__":
    root = Path(mkdtemp(prefix="desktop-", dir=ROOT / "build"))
    print(root, flush=True)
    cache = Path("Library/Caches/time-place-star-map")
    for subdir in ("skyfield", "stellarium"):
        shutil.copytree(Path.home() / cache / subdir, root / "home" / cache / subdir)
    cli = (
        ["cargo", "tauri"]
        if shutil.which("cargo-tauri")
        else ["npx", "--yes", "@tauri-apps/cli@2.13.1"]
    )
    copy = root / APP.name
    shutil.copytree(APP, copy, symlinks=True)
    exe = copy / "Contents/MacOS/star-map-desktop"
    data = dict(directory=str(root.relative_to(ROOT)), package=sizes(copy), runs=[])
    # Only the private copy gets the instrumented executable.
    subprocess.run(
        [
            *cli,
            "build",
            "--no-bundle",
            "--features",
            "acceptance",
            "--",
            "--locked",
        ],
        cwd=ROOT / "desktop",
        check=True,
    )
    shutil.copy2(BUNDLE.parent / "star-map-desktop", exe)
    subprocess.run(
        [*cli, "build", "--no-bundle", "--", "--locked"],
        cwd=ROOT / "desktop",
        check=True,
    )
    zero = json.loads(json.dumps(PROJECT))
    zero["config"]["print"]["bleed_mm"] = 0
    config = root / "zero.starmap"
    config.write_text(json.dumps(zero))
    subprocess.run(
        [
            sys.executable,
            "scripts/generate.py",
            "--config",
            config,
            "--format",
            "png",
            "--output",
            root / "zero",
        ],
        env={**os.environ, "HOME": str(root / "home")},
        check=True,
    )
    for i in range(6):
        data["runs"].append(measure(exe, root / f"round{i + 1}", i >= 3))
        (root / "results.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2)
        )
    for fmt in ("svg", "png", "pdf"):
        assert len({row[fmt]["sha256"] for row in data["runs"][:3]}) == 1
