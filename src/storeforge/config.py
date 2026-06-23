"""Runtime configuration, loaded from environment / .env (pydantic-settings)."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="STOREFORGE_", env_file=".env")

    project_id: str = "mediaperf-rat-prod"
    location: str = "EU"               # keep BigQuery data in the EU multi-region
    raw_dataset: str = "raw"
    staging_dataset: str = "staging"
    marts_dataset: str = "marts"

    landing_bucket: str = "mediaperf-rat-landing"

    # Azure partner side (VusionGroup IoT device-registry export)
    azure_connection_string: str = ""

    countries: tuple[str, ...] = ("FR", "BE", "PL", "PT")


settings = Settings()
