import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


_TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
}
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "for",
    "in",
    "of",
    "on",
    "the",
    "to",
    "vs",
    "with",
}


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != "https" or not parts.hostname:
        raise ValueError("Source URLs must use HTTPS and include a hostname.")

    host = parts.hostname.lower()
    if parts.port and parts.port != 443:
        host = f"{host}:{parts.port}"
    path = re.sub(r"/{2,}", "/", parts.path or "/").rstrip("/") or "/"
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.casefold() not in _TRACKING_PARAMETERS
        and not key.casefold().startswith("utm_")
    ]
    return urlunsplit(("https", host, path, urlencode(sorted(query)), ""))


def normalize_title(title: str) -> str:
    normalized = unicodedata.normalize("NFKC", title).casefold()
    normalized = re.sub(r"['’]s\b", "", normalized)
    normalized = "".join(
        character if character.isalnum() else " " for character in normalized
    )
    tokens = [token for token in normalized.split() if token not in _STOP_WORDS]
    return " ".join(tokens)


def title_similarity(left: str, right: str) -> float:
    left_tokens = set(normalize_title(left).split())
    right_tokens = set(normalize_title(right).split())
    if not left_tokens or not right_tokens:
        return 0.0
    if left_tokens == right_tokens:
        return 1.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def dedupe_key(title: str) -> str:
    normalized = normalize_title(title)
    if not normalized:
        raise ValueError("A title must contain at least one letter or number.")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def find_duplicate(
    title: str,
    previous_titles: tuple[tuple[int, str], ...],
    threshold: float = 0.85,
) -> int | None:
    normalized = normalize_title(title)
    if len(normalized.split()) < 3:
        return None
    for existing_id, existing_title in previous_titles:
        if title_similarity(normalized, existing_title) >= threshold:
            return existing_id
    return None
