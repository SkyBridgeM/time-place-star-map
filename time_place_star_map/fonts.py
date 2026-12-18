"""Cross-platform open-source font packs and curated typography presets."""

from __future__ import annotations

import hashlib
import logging
import tarfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from importlib.resources import as_file, files
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from . import astronomy, mirrors

logger = logging.getLogger(__name__)

FONT_STYLES = ("default", "classic_serif", "calligraphy", "modern_sans")

LATIN_BUNDLED = {
    "b": "EBGaramond-Regular.ttf",
    "i": "EBGaramond-Italic.ttf",
    "d": "BodoniModa-Regular.ttf",
    "D": "BodoniModa-Bold.ttf",
    "h": "Inter-Regular.ttf",
    "H": "Inter-Bold.ttf",
    "m": "IBMPlexMono-Regular.ttf",
}

FANDOL_ARCHIVE_URLS = (
    "https://mirrors.ctan.org/systems/texlive/tlnet/archive/fandol.tar.xz",
    "https://mirrors.tuna.tsinghua.edu.cn/CTAN/systems/texlive/tlnet/archive/fandol.tar.xz",
)

CJK_FONT_SPECS: tuple[dict[str, Any], ...] = (
    {
        "id": "fandol_song_bold",
        "label": "Fandol 粗宋",
        "filename": "FandolSong-Bold.otf",
        "size": 5777588,
        "sha256": "ffa76a70e128947a4dd22151d5ee829b23e24ce3cb6fe8ad49891cd1c2d9e9b9",
        "prefix_sha256": "ea2041ed4d10ba0f83427893fabcc725df8eeeea3172d3914c535662e2048d79",
        "archive": "fandol",
    },
    {
        "id": "fandol_kai",
        "label": "Fandol 楷体",
        "filename": "FandolKai-Regular.otf",
        "size": 7790552,
        "sha256": "ea7e7fb4f9b3ac694a68d43946e04d21deed6e8c29a7c2d3081e1a4138f2f827",
        "prefix_sha256": "e25249f69fbb6a4bbcb142e89ca488a6fb02570ee054085239037f398027cb1c",
        "archive": "fandol",
    },
    {
        "id": "lxgw_neo_zhisong",
        "label": "霞鹜新致宋",
        "filename": "LXGWNeoZhiSong.ttf",
        "size": 10483620,
        "sha256": "fd5856f9e43513ab1ed6e50abd057b37b50f15faae1ff292c028049f168cb44f",
        "prefix_sha256": "8c48dc49afc3024c82579db4e82850e6487c8e7e7b694189093b1074b387a5fe",
        "sources": (
            "https://gh-proxy.com/https://github.com/lxgw/LxgwNeoZhiSong/releases/download/v1.071/LXGWNeoZhiSong.ttf",
            "https://github.com/lxgw/LxgwNeoZhiSong/releases/download/v1.071/LXGWNeoZhiSong.ttf",
        ),
    },
    {
        "id": "source_han_serif_heavy",
        "label": "思源宋体 Heavy",
        "filename": "SourceHanSerifSC-Heavy.otf",
        "size": 11862952,
        "sha256": "053e911fdb1a55d4d8512a1f11203f1fb9a7291e34bc260474b8c80358c69fa6",
        "prefix_sha256": "ae3a602f6f6c16064552f2752d365a7f2a78821547349b8a2dbc5fc2ee92773c",
        "sources": (
            "https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/SubsetOTF/CN/SourceHanSerifCN-Heavy.otf",
            "https://cdn.jsdelivr.net/gh/adobe-fonts/source-han-serif@release/SubsetOTF/CN/SourceHanSerifCN-Heavy.otf",
            "https://cdn.jsdmirror.com/gh/adobe-fonts/source-han-serif@release/SubsetOTF/CN/SourceHanSerifCN-Heavy.otf",
        ),
    },
    {
        "id": "source_han_sans_medium",
        "label": "思源黑体 Medium",
        "filename": "SourceHanSansSC-Medium.otf",
        "size": 8406556,
        "sha256": "a94e558a2fe972bee4f46bce0843abff37063fd68c33f1e7d9058f6f09432b01",
        "prefix_sha256": "585061b65abf6fa91b50aaa5c15846b4b5f7a842a4aaa5998316aa65f92dfc18",
        "sources": (
            "https://raw.githubusercontent.com/adobe-fonts/source-han-sans/release/SubsetOTF/CN/SourceHanSansCN-Medium.otf",
            "https://cdn.jsdelivr.net/gh/adobe-fonts/source-han-sans@release/SubsetOTF/CN/SourceHanSansCN-Medium.otf",
            "https://cdn.jsdmirror.com/gh/adobe-fonts/source-han-sans@release/SubsetOTF/CN/SourceHanSansCN-Medium.otf",
        ),
    },
    {
        "id": "source_han_sans_regular",
        "label": "思源黑体 Regular",
        "filename": "SourceHanSansSC-Regular.otf",
        "size": 8429224,
        "sha256": "e2bc8a2e7f37474b774fff8db758681ece40bb6947a90d571bce9dd60671a8e4",
        "prefix_sha256": "dc8ac154fa4bcb65d8d8ab7061af314baed85d1ffae09775df4524422330d097",
        "sources": (
            "https://raw.githubusercontent.com/adobe-fonts/source-han-sans/release/SubsetOTF/CN/SourceHanSansCN-Regular.otf",
            "https://cdn.jsdelivr.net/gh/adobe-fonts/source-han-sans@release/SubsetOTF/CN/SourceHanSansCN-Regular.otf",
            "https://cdn.jsdmirror.com/gh/adobe-fonts/source-han-sans@release/SubsetOTF/CN/SourceHanSansCN-Regular.otf",
        ),
    },
    {
        "id": "lxgw_wenkai_lite",
        "label": "霞鹜文楷 Lite",
        "filename": "LXGWWenKaiLite-Regular.ttf",
        "size": 13949472,
        "sha256": "f799a538a3355877e597a0ae04050e897932c9ae7689eb9227c2953c5dd549ea",
        "prefix_sha256": "67ab11ea60c75e9442abdbe43c0a53e6a1b464d2ca8e84ed3c370731c0af3957",
        "sources": (
            "https://cdn.jsdelivr.net/gh/lxgw/LxgwWenKai-Lite@v1.530/fonts/TTF/LXGWWenKaiLite-Regular.ttf",
            "https://gh-proxy.com/https://github.com/lxgw/LxgwWenKai-Lite/releases/download/v1.530/LXGWWenKaiLite-Regular.ttf",
            "https://github.com/lxgw/LxgwWenKai-Lite/releases/download/v1.530/LXGWWenKaiLite-Regular.ttf",
        ),
    },
)

CJK_ROLE_FILES = {
    "book": ("FandolSong-Bold.otf", "LXGWNeoZhiSong.ttf"),
    "song": ("LXGWNeoZhiSong.ttf", "FandolSong-Bold.otf"),
    "light": ("LXGWNeoZhiSong.ttf", "SourceHanSansSC-Regular.otf"),
    "poster": ("SourceHanSerifSC-Heavy.otf", "FandolSong-Bold.otf", "LXGWNeoZhiSong.ttf"),
    "kai": ("FandolKai-Regular.otf", "LXGWWenKaiLite-Regular.ttf", "LXGWNeoZhiSong.ttf"),
    "wenkai": ("LXGWWenKaiLite-Regular.ttf", "LXGWNeoZhiSong.ttf"),
    "medium": ("SourceHanSansSC-Medium.otf", "SourceHanSansSC-Regular.otf"),
    "sans": ("SourceHanSansSC-Regular.otf", "SourceHanSansSC-Medium.otf"),
    "thin": ("SourceHanSansSC-Regular.otf",),
}


def bundled_latin_path(key: str) -> Path | None:
    filename = LATIN_BUNDLED.get(key)
    if not filename:
        return None
    resource = files("time_place_star_map") / "studio" / "fonts" / filename
    with as_file(resource) as path:
        return path if path.is_file() else None


def font_cache_dir(cache_dir: Path | None = None) -> Path:
    base = cache_dir if cache_dir is not None else astronomy.cache_dir_from_config({})
    return base / "fonts"


@lru_cache(maxsize=64)
def _digest(path: Path, revision: tuple[int, ...]) -> str:
    # Atomic replacement and in-place corruption both invalidate this entry.
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _valid_font(path: Path, spec: dict[str, Any]) -> bool:
    try:
        st = path.stat()
        revision = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        return st.st_size == spec["size"] and _digest(path, revision) == spec["sha256"]
    except OSError:
        return False


def font_revision() -> tuple[Path, ...]:
    root = font_cache_dir()
    return tuple(
        root / spec["filename"] for spec in CJK_FONT_SPECS
        if _valid_font(root / spec["filename"], spec)
    )


def cached_cjk_paths(style: str, cache_dir: Path | None = None) -> tuple[Path, ...]:
    root = font_cache_dir(cache_dir)
    found = []
    for filename in CJK_ROLE_FILES.get(style, ()):
        candidate = root / filename
        spec = next(s for s in CJK_FONT_SPECS if s["filename"] == filename)
        if _valid_font(candidate, spec):
            found.append(candidate)
    return tuple(found)


def cjk_font_status(
    cache_dir: Path | None = None, *, verify_hash: bool = True
) -> dict[str, Any]:
    root = font_cache_dir(cache_dir)
    items = []
    missing = []
    corrupted = []
    for spec in CJK_FONT_SPECS:
        path = root / spec["filename"]
        if not path.is_file():
            state = "missing"
            missing.append(spec["filename"])
        else:
            try:
                ok = _valid_font(path, spec) if verify_hash else path.stat().st_size == spec["size"]
                state = "ready" if ok else "corrupted"
            except OSError:
                state = "corrupted"
            if state == "corrupted":
                corrupted.append(spec["filename"])
        items.append(
            {
                "id": spec["id"],
                "label": spec["label"],
                "filename": spec["filename"],
                "expected_bytes": spec["size"],
                "state": state,
            }
        )
    ready_count = sum(1 for item in items if item["state"] == "ready")
    return {
        "ready": ready_count == len(items),
        "ready_count": ready_count,
        "total_count": len(items),
        "missing": missing,
        "corrupted": corrupted,
        "fonts": items,
        "cache_dir": str(root),
    }


def _extract_fandol_archive(
    root: Path, specs: list[dict[str, Any]], progress: astronomy.ProgressCallback | None
) -> None:
    needed = {s["filename"]: s for s in specs}
    name, label = "fandol.tar.xz", "Fandol 宋体与楷体包"
    astronomy._emit(progress, "probing", name, label, f"正在为 {label} 测速选源")
    urls = mirrors._rank(FANDOL_ARCHIVE_URLS[::-1], 21574196, None)
    failures = []
    for url in urls:
        try:
            with TemporaryDirectory(dir=root) as tmp:
                archive = Path(tmp) / name
                astronomy._emit(progress, "downloading", name, label, f"正在下载 {label}", downloaded=0)
                astronomy._download(
                    url, archive, 32 * 1024 * 1024, progress=progress,
                    filename=name, label=label, variable_size=True, has_fallback=url != urls[-1],
                )
                astronomy._emit(progress, "verifying", name, label, "正在校验 Fandol 字体 (SHA-256)")
                with tarfile.open(archive, mode="r:xz") as tf:
                    for member in tf:
                        base = Path(member.name).name
                        if base in needed and member.isfile() and member.size == needed[base]["size"]:
                            with tf.extractfile(member) as stream:
                                (archive.parent / base).write_bytes(stream.read())
                for fname, spec in needed.items():
                    if not _valid_font(archive.parent / fname, spec):
                        raise ValueError(f"SHA-256 mismatch for {fname}")
                for fname in needed:
                    (archive.parent / fname).replace(root / fname)
            astronomy._emit(progress, "ready", name, label, "Fandol 字体校验通过")
            return
        except Exception as exc:
            logger.warning("Fandol archive failed from %s: %s", url, exc)
            failures.append(f"{url} ({exc})")
    astronomy._emit(progress, "error", name, label, "Fandol 字体包下载失败")
    raise RuntimeError(
        "无法下载通过 SHA-256 校验的 Fandol 字体包，请检查网络后重试。"
        + " / ".join(failures)
    )


def prepare_cjk_fonts(
    cache_dir: Path | None = None, *, progress: astronomy.ProgressCallback | None = None
) -> dict[str, Any]:
    """Download and SHA-256 verify the optional open Chinese font pack."""
    root = font_cache_dir(cache_dir)
    root.mkdir(parents=True, exist_ok=True)
    missing = [s for s in CJK_FONT_SPECS if not _valid_font(root / s["filename"], s)]
    fandol = [s for s in missing if s.get("archive") == "fandol"]

    def download(spec):
        # Break ties and rejected Range probes in favour of mirrors.
        sources = sorted(spec["sources"], key=lambda url: url.startswith(
            ("https://github.com/", "https://raw.githubusercontent.com/")
        ))
        astronomy._verified_file(
            root / spec["filename"], tuple(sources), spec["sha256"], spec["size"],
            spec["prefix_sha256"], label=spec["label"], progress=progress, fresh_probe=True,
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = []
        if fandol:
            jobs.append(pool.submit(_extract_fandol_archive, root, fandol, progress))
        jobs.extend(pool.submit(download, spec) for spec in missing if "archive" not in spec)
        for job in jobs:
            job.result()
    return cjk_font_status(cache_dir, verify_hash=True)


def role_override(font_style: str, edition: str, role: str, default_latin: str, default_cjk: str) -> tuple[str, str]:
    """Resolve (latin_key, cjk_style) for a curated font_style preset."""
    if font_style == "default":
        return default_latin, default_cjk
    if font_style == "classic_serif":
        if role == "title":
            return "D" if edition == "editorial" else "d", "book"
        return "b", "song"
    if font_style == "calligraphy":
        if role == "title":
            return "i", "kai"
        if role == "message":
            return "b", "wenkai"
        return "b", "song"
    if font_style == "modern_sans":
        if role == "title":
            return "H", "medium"
        return "h", "sans"
    raise ValueError(f"未知字体气质：{font_style}")
