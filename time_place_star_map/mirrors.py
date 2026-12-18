"""Rank fixed astronomy and font mirrors on cache misses, without sending observation data."""

import hashlib
import json
import logging
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, wait
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__

logger = logging.getLogger(__name__)
TTL = 24 * 60 * 60
PROBE_TIMEOUT = 6


def _probe(url: str, size: int, prefix_sha256: str | None) -> float:
    """Estimate transfer time from first byte latency and a bounded prefix."""
    count = min(128 * 1024, size // 2)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"time-place-star-map/{__version__}",
            "Range": f"bytes=0-{count - 1}",
            "Accept-Encoding": "identity",
        },
    )
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=PROBE_TIMEOUT) as response:
        first = response.read(1)
        received = time.monotonic()
        # Some mirrors ignore Range and return 200. Never read the entire body.
        sample = first + response.read(count - 1)
        end = time.monotonic()
    # CTAN may repack the archive. Its extracted fonts have pinned hashes.
    valid = (sample.startswith(b"\xfd7zXZ\x00") if prefix_sha256 is None
             else hashlib.sha256(sample).hexdigest() == prefix_sha256)
    if len(sample) != count or not valid:
        raise ValueError("invalid probe data")
    latency = received - start
    transfer = end - received
    logger.info("Probe %s: first byte %.3fs, %d bytes in %.3fs", url, latency, count, transfer)
    # A buffered prefix can make a slow, high-latency redirect look instant.
    # Include part of connection time in the rate estimate for large files.
    if size >= 1024 * 1024:
        transfer = max(transfer, latency * 0.1)
    return latency + transfer * size / (count - 1)


def _rank(sources: tuple[str, ...], size: int, prefix_sha256: str | None) -> list[str]:
    pool = ThreadPoolExecutor(max_workers=len(sources))
    try:
        probes = {pool.submit(_probe, url, size, prefix_sha256): url for url in sources}
        done, pending = wait(probes, timeout=PROBE_TIMEOUT)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    scores = {}
    for future in pending:
        logger.warning("Probe timed out: %s", probes[future])
    for future in done:
        url = probes[future]
        try:
            scores[url] = future.result()
        except (OSError, HTTPException, ValueError) as exc:
            logger.warning("Probe failed for %s: %s", url, exc)
    # Prefer HTTPS when its estimate is within 10% of the HTTP alternative.
    def score(url: str) -> float:
        return scores.get(url, float("inf")) * (1.1 if url.startswith("http:") else 1)

    # Keep unmeasured sources last: a host might reject Range but allow full GET.
    return sorted(sources, key=score)


def order(
    path: Path, sources: tuple[str, ...], size: int, prefix_sha256: str | None
) -> tuple[list[str], float]:
    record = path.with_name(path.name + ".mirrors.json")
    try:
        saved = json.loads(record.read_text(encoding="utf-8"))
        stamp, urls = saved["time"], saved["order"]
        if (
            isinstance(urls, list)
            and sorted(urls) == sorted(sources)
            and 0 <= time.time() - stamp < TTL
        ):
            logger.info("Using saved mirror order for %s", path.name)
            return urls, stamp
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        pass
    return _rank(sources, size, prefix_sha256), time.time()


def remember(path: Path, urls: list[str], stamp: float, winner: str) -> None:
    """Promote the verified source without extending the original probe lifetime."""
    record = path.with_name(path.name + ".mirrors.json")
    data = {"time": stamp, "order": [winner, *(url for url in urls if url != winner)]}
    try:
        with TemporaryDirectory(dir=path.parent) as tmp:
            candidate = Path(tmp) / record.name
            candidate.write_text(json.dumps(data), encoding="utf-8")
            candidate.replace(record)
    except OSError as exc:
        logger.warning("Could not save mirror order for %s: %s", path.name, exc)
