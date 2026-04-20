from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    reddit_client_id: str
    reddit_client_secret: str
    reddit_user_agent: str
    anthropic_api_key: str
    cache_path: Path
    reports_dir: Path
    scan_cap: int
    concurrency: int


def load_config(env_path: Path | None = None) -> Config:
    if env_path is not None:
        load_dotenv(env_path, override=True)
    else:
        load_dotenv(override=False)

    def require(key: str) -> str:
        value = os.environ.get(key, "").strip()
        if not value:
            raise RuntimeError(f"Missing required environment variable: {key}")
        return value

    return Config(
        reddit_client_id=require("REDDIT_CLIENT_ID"),
        reddit_client_secret=require("REDDIT_CLIENT_SECRET"),
        reddit_user_agent=require("REDDIT_USER_AGENT"),
        anthropic_api_key=require("ANTHROPIC_API_KEY"),
        cache_path=Path(os.environ.get("BOTHUNTER_CACHE_PATH", "./bothunter.sqlite")),
        reports_dir=Path(os.environ.get("BOTHUNTER_REPORTS_DIR", "./reports")),
        scan_cap=int(os.environ.get("BOTHUNTER_SCAN_CAP", "500")),
        concurrency=int(os.environ.get("BOTHUNTER_CONCURRENCY", "8")),
    )
