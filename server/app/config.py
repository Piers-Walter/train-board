from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    rtt_username: str
    rtt_password: str
    origin_crs: str = "LET"
    destination_crs: Annotated[list[str], NoDecode] = ["CBG", "KGX", "STP"]
    cache_ttl_seconds: int = 60
    service_detail_ttl_seconds: int = 900
    departures_limit: int = 5

    @field_validator("destination_crs", mode="before")
    @classmethod
    def _split_csv(cls, value):
        if isinstance(value, str):
            return [item.strip().upper() for item in value.split(",") if item.strip()]
        return value

    @field_validator("origin_crs")
    @classmethod
    def _upper_origin(cls, value: str) -> str:
        return value.upper()
