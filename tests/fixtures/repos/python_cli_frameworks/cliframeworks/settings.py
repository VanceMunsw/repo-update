"""Configuration and environment fixture."""

from __future__ import annotations

import os
from os import environ

DEFAULT_CONFIG = {
    "profile": "dev",
    "timeout": 30,
}


class Settings:
    api_url = "https://example.test"
    retries = 3


def load_settings() -> dict[str, str | None]:
    return {
        "token": os.getenv("FRAMEWORK_TOKEN"),
        "region": os.environ["FRAMEWORK_REGION"],
        "mode": environ.get("FRAMEWORK_MODE"),
    }
