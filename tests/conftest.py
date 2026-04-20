from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def tmp_env_file(tmp_path: Path) -> Path:
    env = tmp_path / ".env"
    env.write_text(
        "\n".join(
            [
                "REDDIT_CLIENT_ID=test_id",
                "REDDIT_CLIENT_SECRET=test_secret",
                "REDDIT_USER_AGENT=bothunter-test/0.1",
                "ANTHROPIC_API_KEY=test_anthropic",
            ]
        )
    )
    return env
