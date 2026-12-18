"""Offline common-city lookup backed by a bundled Public Domain / CC0 gazetteer."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from importlib.resources import files
from typing import Any

from .models import LocationCandidate

_PUNCT = re.compile(r"[,，·•/|()（）\-]+")


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = _PUNCT.sub(" ", stripped)
    return " ".join(cleaned.strip().split()).casefold()


@lru_cache(maxsize=1)
def _dataset() -> dict[str, Any]:
    raw = (files("time_place_star_map") / "studio" / "cities.json").read_text(
        encoding="utf-8"
    )
    return json.loads(raw)


def dataset_metadata() -> dict[str, str]:
    data = _dataset()
    return {
        "version": str(data.get("version", "")),
        "source": str(data.get("source", "")),
        "attribution": str(data.get("attribution", "")),
        "license": str(data.get("license", "")),
        "count": str(len(data.get("cities", []))),
    }


def _display_name(city: dict[str, Any]) -> str:
    zh_parts = [city["zh"]]
    if city.get("admin_zh") and city["admin_zh"] != city["zh"]:
        zh_parts.append(city["admin_zh"])
    if city.get("country_zh") and city["country_zh"] != city["zh"]:
        zh_parts.append(city["country_zh"])

    en_parts = [city["en"]]
    if city.get("admin_en") and city["admin_en"] != city["en"]:
        en_parts.append(city["admin_en"])
    if city.get("country_en") and city["country_en"] != city["en"]:
        en_parts.append(city["country_en"])

    return f"{', '.join(zh_parts)} ({', '.join(en_parts)})"


def _candidate(city: dict[str, Any]) -> LocationCandidate:
    return LocationCandidate(
        display_name=_display_name(city),
        latitude=float(city["lat"]),
        longitude=float(city["lon"]),
        timezone=str(city["tz"]),
        place_id=f"offline:{city['id']}",
        address={
            "city": city["en"],
            "city_zh": city["zh"],
            "admin": city.get("admin_en", ""),
            "admin_zh": city.get("admin_zh", ""),
            "country": city.get("country_en", ""),
            "country_zh": city.get("country_zh", ""),
        },
        source="OfflineCities",
    )


_ZH_SUFFIX = re.compile(r"(特别行政区|自治区|特别市|市|省|县|府|都)$")


def _strip_zh_suffix(text: str) -> str:
    if len(text) > 2:
        stripped = _ZH_SUFFIX.sub("", text)
        if len(stripped) >= 2:
            return stripped
    return text


def search_offline_cities(query: str, *, limit: int = 5) -> list[LocationCandidate]:
    """Match Chinese/English names, aliases, administrative suffixes, and disambiguated queries."""
    norm_query = _norm(query)
    if not norm_query:
        return []
    stripped_query = _strip_zh_suffix(norm_query)
    tokens = norm_query.split()
    stripped_tokens = [_strip_zh_suffix(tok) for tok in tokens]
    scored: list[tuple[int, int, LocationCandidate]] = []

    for index, city in enumerate(_dataset().get("cities", [])):
        zh = _norm(city["zh"])
        en = _norm(city["en"])
        admin_zh = _norm(city.get("admin_zh", ""))
        country_zh = _norm(city.get("country_zh", ""))
        primary = [zh, en]
        aliases = [_norm(a) for a in city.get("aliases", [])]
        if admin_zh and (admin_zh.startswith(zh) or _strip_zh_suffix(admin_zh) == zh):
            aliases.append(admin_zh)
        names = [n for n in (*primary, *aliases) if n]
        compound_zh = {
            f"{country_zh}{zh}",
            f"{admin_zh}{zh}",
            f"{_strip_zh_suffix(admin_zh)}{zh}",
        }
        context = " ".join(
            _norm(city.get(k, ""))
            for k in ("zh", "en", "admin_zh", "admin_en", "country_zh", "country_en")
        )
        context_all = context + " " + " ".join(aliases)

        rank = None
        if norm_query in primary or stripped_query in primary:
            rank = 0
        elif norm_query in aliases or stripped_query in aliases or norm_query in compound_zh or stripped_query in compound_zh:
            rank = 1
        elif len(tokens) > 1 and all(
            (tok in context_all or stok in context_all)
            for tok, stok in zip(tokens, stripped_tokens)
        ):
            # Require at least one token to match a city name/alias so searching
            # a country alone doesn't hijack specific street addresses.
            if any(
                (tok in name or stok in name)
                for tok, stok in zip(tokens, stripped_tokens)
                for name in names
            ):
                rank = 2
        elif len(stripped_query) >= 2 and any(
            name.startswith(norm_query) or name.startswith(stripped_query)
            for name in names
        ):
            rank = 3
        if rank is not None:
            scored.append((rank, index, _candidate(city)))

    scored.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in scored[:limit]]
