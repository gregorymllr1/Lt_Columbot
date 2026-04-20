from __future__ import annotations

import json
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bothunter.llm_analyzer import analyze_user
from bothunter.models import Comment, UserProfile


def _profile():
    dt = datetime(2026, 4, 1, tzinfo=timezone.utc)
    comments = [
        Comment(id=f"c{i}", author="alice", body=f"comment body number {i}",
                created_utc=dt, score=1, parent_id="", subreddit="s")
        for i in range(20)
    ]
    return UserProfile(username="alice", created_utc=dt, comment_karma=10,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=comments)


def _fake_response(payload: dict):
    return SimpleNamespace(content=[SimpleNamespace(text=json.dumps(payload))])


@pytest.mark.asyncio
async def test_analyze_user_returns_parsed_signals():
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=AsyncMock(return_value=_fake_response({
            "ai_generated_probability": 0.82,
            "stylistic_fingerprint": [0.5] * 16,
            "topic_focus": ["crypto", "politics", "supplements"],
        }))
    ))

    signals = await analyze_user(_profile(), client=fake_client)
    assert signals.username == "alice"
    assert signals.ai_generated_probability == 0.82
    assert len(signals.stylistic_fingerprint) == 16
    assert signals.topic_focus == ["crypto", "politics", "supplements"]


@pytest.mark.asyncio
async def test_analyze_user_handles_no_comments():
    empty = UserProfile(username="ghost", created_utc=None, comment_karma=0,
                        post_karma=0, is_suspended=False, is_private=False,
                        recent_comments=[])
    fake_client = SimpleNamespace(messages=SimpleNamespace(create=AsyncMock()))

    signals = await analyze_user(empty, client=fake_client)
    # With no comments, skip the LLM call and return neutral defaults.
    fake_client.messages.create.assert_not_called()
    assert signals.ai_generated_probability == 0.5
    assert signals.stylistic_fingerprint == [0.0] * 16
    assert signals.topic_focus == []


@pytest.mark.asyncio
async def test_analyze_user_clamps_malformed_fingerprint():
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=AsyncMock(return_value=_fake_response({
            "ai_generated_probability": 1.7,  # out of range
            "stylistic_fingerprint": [0.1, 0.2],  # wrong length
            "topic_focus": ["a", "b", "c", "d"],  # too many
        }))
    ))
    signals = await analyze_user(_profile(), client=fake_client)
    assert 0.0 <= signals.ai_generated_probability <= 1.0
    assert len(signals.stylistic_fingerprint) == 16
    assert len(signals.topic_focus) == 3
