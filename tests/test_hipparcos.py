"""Exercise the real downloader without relying on live catalogue servers."""

import hashlib
from http.client import IncompleteRead
from io import BytesIO
from urllib.error import HTTPError

import pytest
from skyfield.api import Loader

from time_place_star_map import astronomy

CATALOGUE = b"verified I/239 fixture"


@pytest.fixture
def downloads(monkeypatch, tmp_path):
    monkeypatch.delenv("TPSM_MIRROR", raising=False)
    # Keep transfer fault injection deterministic. Probe behavior is tested separately.
    monkeypatch.setattr(astronomy.mirrors, "_probe", lambda *args: 1.0)
    calls = []
    responses = []

    def fetch(request, timeout):
        calls.append(request.full_url)
        response = responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return BytesIO(response)

    monkeypatch.setattr(astronomy.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(astronomy, "HIPPARCOS_SHA256", hashlib.sha256(CATALOGUE).hexdigest())
    return Loader(str(tmp_path)), responses, calls


def test_primary_then_offline_reuse(downloads, tmp_path):
    loader, responses, calls = downloads
    responses.append(CATALOGUE)
    path = astronomy.ensure_hipparcos(loader)
    assert path == tmp_path / "hip_main.dat"
    assert astronomy.ensure_hipparcos(loader).read_bytes() == CATALOGUE
    assert calls == [astronomy.hipparcos.URL]


@pytest.mark.parametrize(
    "failure",
    [
        HTTPError(astronomy.hipparcos.URL, 404, "Not Found", {}, None),
        TimeoutError(),
        IncompleteRead(b"partial"),
        b"<html>200 OK</html>",
        b"",
    ],
)
def test_mirror_after_primary_failure(downloads, tmp_path, failure):
    loader, responses, calls = downloads
    responses.extend([failure, CATALOGUE])
    path = astronomy.ensure_hipparcos(loader)
    assert path.read_bytes() == CATALOGUE
    assert calls == [
        astronomy.hipparcos.URL,
        "https://vizier.cfa.harvard.edu/ftp/cats/I/239/hip_main.dat",
    ]
    assert set(tmp_path.iterdir()) == {path, tmp_path / "hip_main.dat.mirrors.json"}


@pytest.mark.parametrize("existing", [None, b"damaged"])
def test_failed_recovery_never_parses_or_installs_bad_data(
    downloads, tmp_path, existing, monkeypatch
):
    loader, responses, calls = downloads
    path = tmp_path / "hip_main.dat"
    if existing is not None:
        path.write_bytes(existing)
    monkeypatch.setattr(
        astronomy.hipparcos, "load_dataframe", lambda f: pytest.fail("Unverified data")
    )
    responses.extend([OSError("offline"), b"wrong hash", b"bad third source"])
    with pytest.raises(RuntimeError, match="SHA-256 mismatch"):
        astronomy.safe_star_dataframe(loader)
    assert calls == [*astronomy.HIPPARCOS_SOURCES, astronomy.HIPPARCOS_CN]
    assert list(tmp_path.iterdir()) == ([] if existing is None else [path])
    if existing is not None:
        assert path.read_bytes() == existing
    responses.append(CATALOGUE)
    assert astronomy.ensure_hipparcos(loader).read_bytes() == CATALOGUE


def test_cn_catalogue_rejects_bad_bytes_and_falls_back(downloads, monkeypatch):
    loader, responses, calls = downloads
    monkeypatch.setenv("TPSM_MIRROR", "cn")
    responses.extend([b"corrupt HTTP body", TimeoutError(), CATALOGUE])
    assert astronomy.ensure_hipparcos(loader).read_bytes() == CATALOGUE
    assert calls == [astronomy.HIPPARCOS_CN, *astronomy.HIPPARCOS_SOURCES]


@pytest.mark.parametrize("cn", [False, True])
def test_ephemeris_mirrors(downloads, monkeypatch, cn):
    loader, responses, calls = downloads
    monkeypatch.setenv("TPSM_MIRROR", "CN" if cn else "default")
    data = b"fixture ephemeris"
    monkeypatch.setattr(astronomy, "DE440S_SHA256", hashlib.sha256(data).hexdigest())
    responses.extend([b"wrong ephemeris", data])
    path = astronomy.ensure_de440s(loader)
    assert path.read_bytes() == data
    assert astronomy.ensure_de440s(loader) == path
    sources = [loader.build_url("de440s.bsp"), astronomy.DE440S_NAIF]
    assert calls == (sources[::-1] if cn else sources)


@pytest.mark.parametrize("cn", [False, True])
def test_constellation_mirrors(downloads, tmp_path, monkeypatch, cn):
    _, responses, calls = downloads
    monkeypatch.setenv("TPSM_MIRROR", "cn" if cn else "")
    data = b'{"constellations": []}'
    monkeypatch.setattr(astronomy, "STELLARIUM_SHA256", hashlib.sha256(data).hexdigest())
    sources = [astronomy.STELLARIUM_CONSTELLATIONS_URL, astronomy.STELLARIUM_CDN]
    if cn:
        sources = [astronomy.STELLARIUM_CN, *reversed(sources)]
    else:
        sources.append(astronomy.STELLARIUM_CN)
    responses.append(TimeoutError())
    responses.extend([b'{"wrong": true}', data])
    result, path = astronomy.load_constellation_data(tmp_path)
    assert result == {"constellations": []}
    assert path.read_bytes() == data
    assert calls == sources
    assert all(astronomy.STELLARIUM_COMMIT in url for url in calls)


def test_oversize_download_leaves_no_cache(downloads, tmp_path):
    _, responses, _ = downloads
    responses.append(b"too many bytes")
    with pytest.raises(RuntimeError, match="Unexpected file size"):
        astronomy._verified_file(tmp_path / "sample", ("https://example.org/",), "x", 3, "x")
    assert not list(tmp_path.iterdir())
