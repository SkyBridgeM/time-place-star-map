"""Mirror selection with deterministic network and clock fixtures."""

import hashlib
import json
from io import BytesIO
from threading import Barrier, Event
from types import SimpleNamespace

import pytest

from time_place_star_map import astronomy, mirrors

SOURCES = ("https://a.example/", "http://b.example/", "https://c.example/")
DATA = b"0123456789" * 100
SHA = hashlib.sha256(DATA).hexdigest()
PREFIX = hashlib.sha256(DATA[:500]).hexdigest()


@pytest.fixture(autouse=True)
def auto(monkeypatch):
    monkeypatch.delenv("TPSM_MIRROR", raising=False)


def test_parallel_probes_and_https_tie_break(monkeypatch):
    barrier = Barrier(3, timeout=3)
    scores = dict(zip(SOURCES, [2.0, 1.0, 1.08]))

    def probe(url, *args):
        barrier.wait()
        return scores[url]

    monkeypatch.setattr(mirrors, "_probe", probe)
    assert mirrors._rank(SOURCES, 1000, PREFIX) == [SOURCES[2], SOURCES[1], SOURCES[0]]
    scores[SOURCES[2]] = 1.2
    assert mirrors._rank(SOURCES, 1000, PREFIX)[0] == SOURCES[1]


def test_probe_measures_latency_and_transfer_and_bounds_reads(monkeypatch):
    class Stream(BytesIO):
        def close(self):
            assert self.tell() == 500
            super().close()

    def fetch(request, timeout):
        assert request.get_header("Range") == "bytes=0-499"
        assert timeout == mirrors.PROBE_TIMEOUT
        return Stream(DATA)  # Host ignores Range.

    ticks = iter([10, 10.4, 10.6])
    monkeypatch.setattr(mirrors, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    monkeypatch.setattr(mirrors.urllib.request, "urlopen", fetch)
    assert mirrors._probe(SOURCES[0], 1000, PREFIX) == pytest.approx(0.4 + 0.2 * 1000 / 499)


def test_invalid_samples_last_and_range_rejection_still_allows_get(monkeypatch, tmp_path):
    calls = []

    def fetch(request, timeout):
        url = request.full_url
        if request.has_header("Range"):
            if url == SOURCES[0]:
                raise OSError("Range disabled")
            return BytesIO(b"x" * 500 if url == SOURCES[1] else DATA[:500])
        calls.append(url)
        return BytesIO(DATA if url == SOURCES[0] else b"wrong")

    monkeypatch.setattr(mirrors.urllib.request, "urlopen", fetch)
    path = tmp_path / "catalogue"
    assert astronomy._verified_file(path, SOURCES, SHA, 1000, PREFIX).read_bytes() == DATA
    assert calls == [SOURCES[2], SOURCES[0]]


def test_rank_cache_expiry_recovery_and_offline_hit(monkeypatch, tmp_path):
    clock = [1000]
    probes, transfers = [], []
    path = tmp_path / "data"

    def rank(*args):
        probes.append(clock[0])
        return list(SOURCES)

    def fetch(request, timeout):
        transfers.append(request.full_url)
        if request.full_url == SOURCES[0]:
            raise TimeoutError()
        return BytesIO(DATA)

    monkeypatch.setattr(mirrors.time, "time", lambda: clock[0])
    monkeypatch.setattr(mirrors, "_rank", rank)
    monkeypatch.setattr(mirrors.urllib.request, "urlopen", fetch)

    def get():
        assert astronomy._verified_file(path, SOURCES, SHA, 1000, PREFIX).read_bytes() == DATA

    get()
    clock[0] += 86399
    path.write_bytes(b"bad cache")
    get()
    assert probes == [1000]
    assert transfers == [SOURCES[0], SOURCES[1], SOURCES[1]]
    clock[0] += 1
    get()  # Even with expired rankings, verified data needs no network.
    assert len(transfers) == 3 and len(probes) == 1
    path.unlink()
    get()
    assert probes == [1000, 87400]
    assert transfers[-2:] == list(SOURCES[:2])


@pytest.mark.parametrize("saved", ["bad-json", "null", '{"order":[null,0],"time":1}',
    json.dumps({"time": 1, "order": ["https://other.example/"]})])
def test_untrusted_order_is_ignored(tmp_path, monkeypatch, saved):
    (tmp_path / "data.mirrors.json").write_text(saved)
    monkeypatch.setattr(mirrors.time, "time", lambda: 2)
    monkeypatch.setattr(mirrors, "_probe", lambda *args: 1)
    assert mirrors.order(tmp_path / "data", SOURCES, 1000, PREFIX)[0] == [
        SOURCES[0], SOURCES[2], SOURCES[1]
    ]


def test_manual_override_does_not_probe_or_save(monkeypatch, tmp_path):
    monkeypatch.setenv("TPSM_MIRROR", "cn")
    monkeypatch.setattr(mirrors, "order", lambda *args: pytest.fail("unexpected probe"))
    monkeypatch.setattr(mirrors.urllib.request, "urlopen", lambda *a, **kw: BytesIO(DATA))
    path = tmp_path / "data"
    assert astronomy._verified_file(path, SOURCES, SHA, 1000, PREFIX) == path
    assert list(tmp_path.iterdir()) == [path]


def test_slow_probe_does_not_block_winner(monkeypatch):
    release = Event()

    def probe(url, *args):
        if url == SOURCES[0]:
            release.wait(2)
            return 0.01
        return 1

    monkeypatch.setattr(mirrors, "_probe", probe)
    monkeypatch.setattr(mirrors, "PROBE_TIMEOUT", 0.3)
    try:
        assert mirrors._rank(SOURCES, 1000, PREFIX) == [SOURCES[2], SOURCES[1], SOURCES[0]]
    finally:
        release.set()


def test_slow_stream_falls_back(monkeypatch, tmp_path):
    calls = []
    ticks = iter([0, 7, 8])
    monkeypatch.setattr(astronomy, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    monkeypatch.setattr(mirrors, "_probe", lambda *args: 1)

    def fetch(request, timeout):
        calls.append((request.full_url, timeout))
        return BytesIO(DATA)

    monkeypatch.setattr(astronomy.urllib.request, "urlopen", fetch)
    path = astronomy._verified_file(tmp_path / "file", SOURCES[:2], SHA, 1000, PREFIX)
    assert path.read_bytes() == DATA
    assert calls == [(SOURCES[0], 8), (SOURCES[1], 30)]
