from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlparse


class AssetRights(StrEnum):
    GENERATED = "generated"
    LICENSED = "licensed"
    OWNED = "owned"


@dataclass(frozen=True)
class Claim:
    text: str
    source_urls: tuple[str, ...]


@dataclass(frozen=True)
class QualityChecks:
    render_valid: bool
    audio_valid: bool
    subtitles_valid: bool
    thumbnail_valid: bool
    rights_confirmed: bool


@dataclass(frozen=True)
class ContentPackage:
    claims: tuple[Claim, ...]
    asset_rights: tuple[AssetRights, ...]
    checks: QualityChecks


@dataclass(frozen=True)
class GateResult:
    passed: bool
    reasons: tuple[str, ...]


def _is_https_source(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and bool(parsed.netloc)


def validate_for_publication(
    package: ContentPackage,
    *,
    first_video_approved: bool,
) -> GateResult:
    reasons: list[str] = []

    if not first_video_approved:
        reasons.append("The first video requires explicit channel-owner approval.")
    if not package.claims:
        reasons.append("The content package has no cited factual claims.")
    for index, claim in enumerate(package.claims, start=1):
        if not claim.text.strip() or not claim.source_urls:
            reasons.append(f"Claim {index} is missing text or source evidence.")
        elif not all(_is_https_source(url) for url in claim.source_urls):
            reasons.append(f"Claim {index} has a source URL that is not HTTPS.")
    if not package.asset_rights:
        reasons.append("No visual assets have documented rights.")
    if not package.checks.rights_confirmed:
        reasons.append("Asset rights have not been confirmed.")
    if not all(
        (
            package.checks.render_valid,
            package.checks.audio_valid,
            package.checks.subtitles_valid,
            package.checks.thumbnail_valid,
        )
    ):
        reasons.append("One or more media quality checks failed.")

    return GateResult(passed=not reasons, reasons=tuple(reasons))
