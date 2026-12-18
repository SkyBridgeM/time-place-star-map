from io import BytesIO
from xml.etree import ElementTree

import pytest

from time_place_star_map import astronomy
from time_place_star_map.export import encode, settings


def test_digest_revision(tmp_path, monkeypatch):
    path = tmp_path / "skyfield/hip_main.dat"
    path.parent.mkdir()
    path.write_bytes(b"sky")
    monkeypatch.setattr(astronomy, "HIPPARCOS_SHA256", astronomy.hashlib.sha256(b"sky").hexdigest())
    astronomy._digest.cache_clear()
    for _ in range(3):
        assert astronomy.cache_status(tmp_path)["ready_count"] == 1
    info = astronomy._digest.cache_info()
    assert (info.hits, info.misses) == (2, 1)
    other = tmp_path / "new"
    other.write_bytes(b"bad")
    other.replace(path)
    assert astronomy.cache_status(tmp_path)["corrupted"] == [path.name]
    assert astronomy._digest.cache_info().misses == 2


def test_catalogue_fields():
    raw = b"H|1| | | |2.8| | |45|30| |1|2|-3|\nH|2| | | |3| | | | | | | | |\n"
    assert list(astronomy._parse_stars(BytesIO(raw))) == [(1, 2.8, 45, 30, 1, 2, -3)]


@pytest.mark.parametrize("bleed", [0, 3])
def test_svg_geometry(bleed):
    design = settings({"studio": {"edition": "archive"}, "print": {"bleed_mm": bleed}})
    layers = [["path", "M1 2L3 4Z", ["#ffffff", 1], None, 0]]
    root = ElementTree.fromstring(encode(layers, design, ("svg",))["svg"])
    assert root.get("viewBox") == f"0 0 {420 + 2*bleed} {594 + 2*bleed}"
    assert root.find(".//{*}path").get("d") == layers[0][1]


def test_session():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from time_place_star_map.gui import create_app

    with TestClient(create_app(token="secret"), base_url="http://127.0.0.1:9501") as client:
        assert "secret" not in client.get("/").text
        path = "/studio/api/data-status"
        for url in (path, "/studio/texture/unknown"):
            assert client.get(url).status_code == 401
            assert client.get(url, headers={"Authorization": "Bearer wrong"}).status_code == 401
        client.headers["Authorization"] = "Bearer secret"
        for headers in ({"Host": "untrusted.invalid"}, {"Origin": "null"},
                        {"Origin": "http://127.0.0.1:9502"}, {"Host": "x@localhost"}):
            assert client.get(path, headers=headers).status_code == 403
        assert client.get(path, headers={"Origin": "http://127.0.0.1:9501"}).status_code == 200
        assert client.get("/studio/texture/unknown").status_code == 404
