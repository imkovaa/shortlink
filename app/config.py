"""Configuration lue depuis les variables d'environnement."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_path: str = "shortlink.db"
    api_key: str = "change-me"
    base_url: str = "http://localhost:8000"
    code_length: int = 7

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            database_path=os.getenv("SHORTLINK_DB", cls.database_path),
            api_key=os.getenv("SHORTLINK_API_KEY", cls.api_key),
            base_url=os.getenv("SHORTLINK_BASE_URL", cls.base_url).rstrip("/"),
        )
