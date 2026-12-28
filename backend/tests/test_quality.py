from cricket_media.quality import (
    AssetRights,
    Claim,
    ContentPackage,
    QualityChecks,
    validate_for_publication,
)
import asyncio

import httpx

from cricket_media.main import app


def valid_package() -> ContentPackage:
    return ContentPackage(
        claims=(Claim("Verified match statistic", ("https://icc-cricket.com/news",)),),
        asset_rights=(AssetRights.GENERATED,),
        checks=QualityChecks(
            render_valid=True,
            audio_valid=True,
            subtitles_valid=True,
            thumbnail_valid=True,
            rights_confirmed=True,
        ),
    )


def test_publication_requires_first_video_approval() -> None:
    result = validate_for_publication(valid_package(), first_video_approved=False)

    assert not result.passed
    assert any("explicit channel-owner approval" in reason for reason in result.reasons)


def test_publication_rejects_unsourced_claim_and_failed_quality_check() -> None:
    package = ContentPackage(
        claims=(Claim("Unverified statistic", ()),),
        asset_rights=(AssetRights.GENERATED,),
        checks=QualityChecks(
            render_valid=False,
            audio_valid=True,
            subtitles_valid=True,
            thumbnail_valid=True,
            rights_confirmed=True,
        ),
    )

    result = validate_for_publication(package, first_video_approved=True)

    assert not result.passed
    assert any("source evidence" in reason for reason in result.reasons)
    assert any("quality checks failed" in reason for reason in result.reasons)


def test_publication_passes_only_when_all_gates_pass() -> None:
    result = validate_for_publication(valid_package(), first_video_approved=True)

    assert result.passed
    assert result.reasons == ()


def test_readiness_does_not_enable_publishing_without_credentials() -> None:
    async def get_readiness():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.get("/api/readiness")

    response = asyncio.run(get_readiness())

    assert response.status_code == 200
    assert response.json()["publishing_enabled"] is False
