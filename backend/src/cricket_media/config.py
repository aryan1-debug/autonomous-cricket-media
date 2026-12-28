from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CRICKET_",
        env_file=".env",
        extra="ignore",
    )

    environment: str = "development"
    database_url: str = "sqlite:///./cricket_media.db"
    research_database_path: str = r"data\research.sqlite3"
    rss_feeds_json: str = "[]"
    google_cloud_project: str | None = None
    google_oauth_client_id: str | None = None
    google_oauth_client_secret: str | None = None
    gemini_api_key: str | None = None


settings = Settings()
