"""Fetch commercially usable cricket photos from Wikimedia Commons.

Only CC0, public-domain and attribution-friendly CC BY/CC BY-SA files are accepted.
Non-commercial and no-derivatives assets are excluded.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageFile


API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "AutonomousCricketMedia/0.1 (educational video project; contact via GitHub)"
MAX_IMAGE_BYTES = 12 * 1024 * 1024

# Curated Commons files are a resilient fallback when the search API is temporarily sparse.
# Each entry was checked on its Commons description page for the stated reuse license.
CURATED_CRICKET_FILES = (
    ("LucknowCricketStadium.jpg", "Tushar Singh Patel", "CC BY-SA 4.0"),
    ("Cricket ground (1).jpg", "PaddyBriggs", "Public domain"),
    ("Indoor cricket.jpg", "Cricnets", "CC0 1.0"),
    ("Rajiv Gandhi International Cricket Stadium.jpg", "Naren.Ayinala", "CC BY 4.0"),
    ("Cricket at Ukkum stadium, Vizag Steel Plant.jpg", "Justin Carnielli", "CC BY-SA 4.0"),
    ("Barsapara Cricket Stadium match under floodlights.jpg", "Javs1233", "CC BY-SA 4.0"),
)


@dataclass(frozen=True)
class VisualAsset:
    query: str
    path: Path
    title: str
    source_url: str
    license_name: str
    artist: str
    credit: str


def fetch_cricket_visuals(output_dir: str | Path, *, topic: str = "India cricket") -> list[VisualAsset]:
    """Fetch a topic-specific set of distinct, reusable Indian-cricket photos."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    clean_topic = " ".join(str(topic).split())[:100]
    searches = (
        ("topic match moment", f"{clean_topic} India cricket match"),
        ("Indian cricket players", f"{clean_topic} Indian cricket player"),
        ("India team action", "India national cricket team batting bowling fielding"),
        ("Indian cricket stadium", "India cricket stadium crowd match"),
        ("Indian Premier League", f"{clean_topic} IPL cricket"),
        ("India cricket celebration", "India cricket team celebration wicket celebration"),
    )
    assets: list[VisualAsset] = []
    excluded_titles: set[str] = set()
    for index, (label, query) in enumerate(searches):
        if index:
            # Commons applies per-client request limits; space image fetches to avoid HTTP 429.
            time.sleep(1.5)
        try:
            asset = _fetch_one(label, query, destination / f"commons-{index}.jpg", excluded_titles)
        except Exception as exc:
            print(f"[visuals] Wikimedia search failed for {label}: {type(exc).__name__}: {exc}")
            asset = None
        if asset is not None:
            print(f"[visuals] Added {asset.title} ({asset.license_name})")
            assets.append(asset)
            excluded_titles.add(asset.title)
        else:
            print(f"[visuals] No reusable Wikimedia image found for {label}; using original graphic fallback.")
    return assets


def _fetch_one(label: str, query: str, output_path: Path, excluded_titles: set[str] | None = None) -> VisualAsset | None:
    params = {
        "action": "query",
        "list": "search",
        "srsearch": f"filetype:bitmap {query}",
        "srnamespace": "6",
        "srlimit": "30",
        "format": "json",
        "formatversion": "2",
    }
    request = urllib.request.Request(
        API + "?" + urllib.parse.urlencode(params),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = json.loads(response.read(2_000_000).decode("utf-8"))
    search_results = payload.get("query", {}).get("search", [])
    if not search_results:
        # Some Commons search backends do not support filetype:bitmap; retry plain terms.
        params["srsearch"] = query
        request = urllib.request.Request(
            API + "?" + urllib.parse.urlencode(params),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
        search_results = payload.get("query", {}).get("search", [])
    page_ids = [str(item["pageid"]) for item in search_results if item.get("pageid")]
    if not page_ids:
        pages = []
    else:
        info_params = {
            "action": "query",
            "pageids": "|".join(page_ids),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": "1600",
            "iiextmetadatalanguage": "en",
            "format": "json",
            "formatversion": "2",
        }
        info_request = urllib.request.Request(
            API + "?" + urllib.parse.urlencode(info_params),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        with urllib.request.urlopen(info_request, timeout=15) as response:
            info_payload = json.loads(response.read(3_000_000).decode("utf-8"))
        pages = info_payload.get("query", {}).get("pages", [])
    print(f"[visuals] Commons returned {len(pages)} image candidates for {label}.")
    excluded_titles = excluded_titles or set()
    for page in sorted(pages, key=lambda item: item.get("index", 999)):
        if page.get("title") in excluded_titles:
            continue
        info = (page.get("imageinfo") or [{}])[0]
        metadata = info.get("extmetadata") or {}
        license_name = _clean(metadata.get("LicenseShortName", {}).get("value", ""))
        license_url = _clean(metadata.get("LicenseUrl", {}).get("value", "")).lower()
        if not _is_reusable_license(license_name, license_url):
            print(f"[visuals] Skipping {page.get('title', 'unknown')}: license={license_name!r}")
            continue
        url = info.get("thumburl") or info.get("url")
        if not url or not url.startswith("https://upload.wikimedia.org/"):
            continue
        image_request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(image_request, timeout=15) as response:
            if not (response.headers.get("Content-Type") or "").startswith("image/"):
                continue
            data = response.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES or len(data) < 4096:
            continue
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)
        try:
            ImageFile.LOAD_TRUNCATED_IMAGES = False
            with Image.open(output_path) as image:
                image.verify()
            with Image.open(output_path) as image:
                if image.width < 480 or image.height < 270:
                    output_path.unlink(missing_ok=True)
                    continue
                normalized_image = image.convert("RGB")
            # Close the source before replacing it so this also works on Windows.
            normalized_image.save(output_path, format="JPEG", quality=91, optimize=True)
        except Exception:
            output_path.unlink(missing_ok=True)
            continue
        artist = _clean(metadata.get("Artist", {}).get("value", "")) or "Creator not listed"
        credit = _clean(metadata.get("Credit", {}).get("value", "")) or artist
        source = info.get("descriptionurl") or page.get("canonicalurl") or ""
        if not source.startswith("https://commons.wikimedia.org/"):
            source = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page.get("title", ""))
        return VisualAsset(label, output_path, page.get("title", ""), source, license_name, artist, credit)
    # Search results occasionally omit image metadata or return no licensed items.
    # Use a small, verified Commons fallback catalogue instead of failing the whole video.
    fallback_index = len(excluded_titles) % len(CURATED_CRICKET_FILES)
    ordered = CURATED_CRICKET_FILES[fallback_index:] + CURATED_CRICKET_FILES[:fallback_index]
    for filename, artist, license_name in ordered:
        try:
            asset = _download_curated_file(label, filename, artist, license_name, output_path)
        except Exception as exc:
            print(f"[visuals] Curated Commons fallback failed for {filename}: {type(exc).__name__}: {exc}")
            continue
        if asset is not None and asset.title not in excluded_titles:
            print(f"[visuals] Added curated Commons image {asset.title} ({asset.license_name})")
            return asset
    return None


def _download_curated_file(
    label: str,
    filename: str,
    artist: str,
    license_name: str,
    output_path: Path,
) -> VisualAsset | None:
    encoded = urllib.parse.quote(filename.replace(" ", "_"), safe="")
    file_url = f"https://commons.wikimedia.org/wiki/Special:FilePath/{encoded}?width=1600"
    request = urllib.request.Request(file_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        content_type = (response.headers.get("Content-Type") or "").lower()
        data = response.read(MAX_IMAGE_BYTES + 1)
        final_url = response.geturl()
    if not content_type.startswith("image/") or len(data) > MAX_IMAGE_BYTES or len(data) < 4096:
        return None
    if not final_url.startswith("https://upload.wikimedia.org/"):
        return None
    output_path.write_bytes(data)
    try:
        with Image.open(output_path) as image:
            image.verify()
        with Image.open(output_path) as image:
            if image.width < 480 or image.height < 270:
                output_path.unlink(missing_ok=True)
                return None
            normalized = image.convert("RGB")
        normalized.save(output_path, format="JPEG", quality=91, optimize=True)
    except Exception:
        output_path.unlink(missing_ok=True)
        return None
    source_url = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(filename.replace(" ", "_"), safe="()_,.-")
    return VisualAsset(label, output_path, "File:" + filename, source_url, license_name, artist, artist)


def _clean(value: str) -> str:
    import re
    from html import unescape
    return re.sub(r"<[^>]+>", " ", unescape(str(value))).replace("\n", " ").strip()



def _is_reusable_license(license_name: str, license_url: str = "") -> bool:
    normalized = license_name.upper().replace("-", " ").strip()
    url = license_url.lower()
    blocked_name = (
        "NONCOMMERCIAL" in normalized
        or "NO DERIVATIVES" in normalized
        or " NC " in f" {normalized} "
        or " ND " in f" {normalized} "
    )
    blocked_url = any(token in url for token in ("/by-nc", "/by-nd", "/nc-", "/nd-"))
    if blocked_name or blocked_url:
        return False
    reusable_url = any(token in url for token in (
        "creativecommons.org/licenses/by/",
        "creativecommons.org/licenses/by-sa/",
        "creativecommons.org/publicdomain/zero/",
        "creativecommons.org/publicdomain/mark/",
    ))
    reusable_name = (
        normalized == "CC0"
        or normalized.startswith("CC0 ")
        or normalized.startswith("CC BY ")
        or normalized.startswith("CC BY SA ")
        or normalized.startswith("PUBLIC DOMAIN")
        or normalized == "PD"
    )
    return reusable_name or reusable_url
