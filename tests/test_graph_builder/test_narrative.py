from __future__ import annotations

import json
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bothunter.graph_builder.narrative import judge_narratives
from bothunter.models import Comment, UserProfile


def _profile(name, bodies):
    dt = datetime(2026, 4, 1, tzinfo=timezone.utc)
    comments = [
        Comment(id=f"{name}{i}", author=name, body=b, created_utc=dt,
                score=0, parent_id="", subreddit="s")
        for i, b in enumerate(bodies)
    ]
    return UserProfile(username=name, created_utc=dt, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=comments)


def _fake_client(payload):
    return SimpleNamespace(messages=SimpleNamespace(
        create=AsyncMock(return_value=SimpleNamespace(
            content=[SimpleNamespace(text=json.dumps(payload))]
        ))
    ))


@pytest.mark.asyncio
async def test_judge_narratives_returns_scores_per_cluster():
    profiles = {
        "alice": _profile("alice", ["XCoin is the future", "Buy XCoin now"]),
        "bob": _profile("bob", ["XCoin will 10x", "XCoin to the moon"]),
    }
    clusters = {1: ["alice", "bob"]}
    client = _fake_client({
        "1": {"alignment": 0.92, "narrative": "pushing XCoin cryptocurrency"}
    })

    out = await judge_narratives(clusters, profiles, client=client)
    assert out[1] == (0.92, "pushing XCoin cryptocurrency")


@pytest.mark.asyncio
async def test_judge_narratives_empty_when_no_clusters():
    client = _fake_client({})
    out = await judge_narratives({}, {}, client=client)
    assert out == {}
    client.messages.create.assert_not_called()
