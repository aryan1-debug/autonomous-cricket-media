import re
from functools import lru_cache

from cricket_media.research.models import TopicCategory


_ENTITY_ALIASES = {
    "Afghanistan": ("afghanistan", "afghan"),
    "Australia": ("australia", "aussie", "aussies"),
    "Bangladesh": ("bangladesh", "tigers"),
    "England": ("england", "english"),
    "India": ("india", "indian", "bcci", "team india"),
    "Ireland": ("ireland", "irish"),
    "New Zealand": ("new zealand", "black caps", "blackcaps", "kiwi"),
    "Pakistan": ("pakistan", "pakistani"),
    "South Africa": ("south africa", "proteas"),
    "Sri Lanka": ("sri lanka", "lankans"),
    "West Indies": ("west indies", "windies"),
    "Zimbabwe": ("zimbabwe",),
    "IPL": ("ipl", "indian premier league"),
    "T20 World Cup": ("t20 world cup", "men's t20 world cup", "women's t20 world cup"),
    "World Test Championship": ("world test championship", "wtc"),
    "Women's cricket": ("women's cricket", "womens cricket", "women cricket"),
}

_CATEGORY_KEYWORDS = {
    TopicCategory.BUSINESS: (
        "broadcast rights",
        "media rights",
        "sponsor",
        "sponsorship",
        "revenue",
        "valuation",
        "investment",
        "franchise sale",
    ),
    TopicCategory.CONTROVERSIES: (
        "controversy",
        "controversial",
        "allegation",
        "disciplinary",
        "suspended",
        "sanction",
        "dispute",
    ),
    TopicCategory.WOMENS: (
        "women's cricket",
        "womens cricket",
        "women cricket",
        "women",
    ),
    TopicCategory.IPL: ("ipl", "indian premier league"),
    TopicCategory.INTERNATIONAL: (
        "test match",
        "odi",
        "t20i",
        "world cup",
        "international cricket",
    ),
    TopicCategory.RECORDS: (
        "record",
        "records",
        "highest",
        "fastest",
        "most runs",
        "most wickets",
        "first player",
    ),
    TopicCategory.STATISTICS: (
        "statistics",
        "statistic",
        "stats",
        "average",
        "strike rate",
        "economy rate",
        "comparison",
    ),
    TopicCategory.HISTORY: (
        "history",
        "historic",
        "historical",
        "anniversary",
        "years ago",
        "first ever",
    ),
    TopicCategory.NEWS: (
        "announces",
        "appointed",
        "squad",
        "injury",
        "returns",
        "resigns",
        "news",
    ),
}

_CRICKET_TERMS = (
    "cricket",
    "cricketer",
    "wicket",
    "innings",
    "batting",
    "bowling",
    "batter",
    "bowler",
    "bcci",
    "ipl",
    "wpl",
    "t20",
    "odi",
    "ashes",
    "test match",
    "run chase",
    "run rate",
    "world test championship",
)

_COMMON_NON_PLAYER_ENTITIES = {
    "Afghanistan",
    "Australia",
    "Bangladesh",
    "England",
    "India",
    "Ireland",
    "New Zealand",
    "Pakistan",
    "South Africa",
    "Sri Lanka",
    "West Indies",
    "Zimbabwe",
    "IPL",
    "T20 World Cup",
    "World Test Championship",
    "Women's cricket",
}


def extract_entities(text: str, known_entities: tuple[str, ...] = ()) -> tuple[str, ...]:
    candidates: dict[str, set[str]] = {
        entity: set(aliases) for entity, aliases in _ENTITY_ALIASES.items()
    }
    for entity in known_entities:
        if entity.strip():
            candidates.setdefault(entity.strip(), set()).add(entity.strip().casefold())

    normalized_text = f" {_normalize_for_match(text)} "
    found = []
    for entity, aliases in candidates.items():
        if any(
            _normalize_for_match(alias)
            and f" {_normalize_for_match(alias)} " in normalized_text
            for alias in aliases
        ):
            found.append(entity)
    return tuple(sorted(found, key=str.casefold))


def is_cricket_related(text: str, known_entities: tuple[str, ...] = ()) -> bool:
    if any(_contains_phrase(text.casefold(), term) for term in _CRICKET_TERMS):
        return True
    names = extract_entities(text, known_entities)
    return any(name not in _COMMON_NON_PLAYER_ENTITIES for name in names)


def classify_topic(text: str) -> TopicCategory:
    normalized_text = text.casefold()
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if any(_contains_phrase(normalized_text, keyword) for keyword in keywords):
            return category
    return TopicCategory.NEWS


def _contains_phrase(text: str, phrase: str) -> bool:
    escaped = re.escape(phrase.casefold())
    return re.search(rf"(?<!\w){escaped}(?!\w)", text) is not None


@lru_cache(maxsize=4096)
def _normalize_for_match(value: str) -> str:
    return " ".join(re.findall(r"\w+", value.casefold()))
