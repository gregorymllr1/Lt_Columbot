from __future__ import annotations

from pathlib import Path

import pytest

from bothunter.config import load_config


def test_load_config_from_env_file(tmp_env_file: Path):
    cfg = load_config(tmp_env_file)
    assert cfg.reddit_client_id == "test_id"
    assert cfg.reddit_client_secret == "test_secret"
    assert cfg.anthropic_api_key == "test_anthropic"
    assert cfg.scan_cap == 500
    assert cfg.concurrency == 8


def test_load_config_missing_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.delenv("REDDIT_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("REDDIT_USER_AGENT", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("")
    with pytest.raises(RuntimeError, match="Missing required environment variable"):
        load_config(empty_env)
