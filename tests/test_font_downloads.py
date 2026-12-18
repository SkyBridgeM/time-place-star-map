"""Exercise real streaming, verification and concurrency with local responses."""

import hashlib
import tarfile
from io import BytesIO
from threading import Barrier, Lock

from time_place_star_map import fonts, mirrors


def test_font_workers_and_mirror_priority(monkeypatch, tmp_path):
    specs = []
    for i in range(6):
        data = str(i).encode()
        specs.append(dict(filename=str(i), label=str(i), id=str(i), size=1,
                          sha256=hashlib.sha256(data).hexdigest(), prefix_sha256="",
                          sources=(f"https://github.com/{i}", f"https://mirror.example/{i}")))
    monkeypatch.setattr(fonts, "CJK_FONT_SPECS", specs)
    monkeypatch.setenv("TPSM_MIRROR", "cn")
    monkeypatch.setattr(mirrors, "_probe", lambda url, *_: 10 if "github" in url else 1)
    barrier = Barrier(3, timeout=5)
    lock = Lock()
    calls = []
    active = 0

    def fetch(request, timeout):
        nonlocal active
        with lock:
            active += 1
            assert active <= 3
            calls.append(request.full_url)
        barrier.wait()
        with lock:
            active -= 1
        return BytesIO(request.full_url[-1].encode())

    monkeypatch.setattr(mirrors.urllib.request, "urlopen", fetch)
    assert fonts.prepare_cjk_fonts(tmp_path)["ready_count"] == 6
    assert fonts.prepare_cjk_fonts(tmp_path)["ready"]
    assert sorted(calls) == [s["sources"][1] for s in specs]


def test_fandol_stream_and_verify_before_install(monkeypatch, tmp_path):
    import os

    data = os.urandom(300000)
    names = ["one.otf", "two.otf"]
    specs = [dict(filename=name, sha256=hashlib.sha256(data).hexdigest(), size=len(data))
             for name in names]
    calls = []
    events = []

    def fetch(request, timeout):
        assert not (tmp_path / names[0]).exists()
        calls.append(request.full_url)
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode="w:xz") as archive:
            for name in names[:len(calls)]:
                info = tarfile.TarInfo("font/" + name)
                info.size = len(data)
                archive.addfile(info, BytesIO(data))
        buf.seek(0)
        buf.headers = {"Content-Length": str(len(buf.getvalue()))}
        return buf

    monkeypatch.setattr(mirrors.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(mirrors, "_probe", lambda url, *_: fonts.FANDOL_ARCHIVE_URLS.index(url))
    fonts._extract_fandol_archive(tmp_path, specs, events.append)
    assert calls == list(fonts.FANDOL_ARCHIVE_URLS)
    assert all((tmp_path / name).read_bytes() == data for name in names)
    assert events[0]["stage"] == "probing" and events[-1]["stage"] == "ready"
    assert any(e["total"] and 0 < e["downloaded"] < e["total"] for e in events)
