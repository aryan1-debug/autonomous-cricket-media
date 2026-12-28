from fastapi import FastAPI

from cricket_media.config import settings

app = FastAPI(title="Cricket Media Pipeline", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/readiness")
def readiness() -> dict[str, object]:
    return {
        "environment": settings.environment,
        "configured": {
            "google_cloud_project": bool(settings.google_cloud_project),
            "google_oauth": bool(
                settings.google_oauth_client_id
                and settings.google_oauth_client_secret
            ),
            "gemini": bool(settings.gemini_api_key),
        },
        "publishing_enabled": False,
    }
