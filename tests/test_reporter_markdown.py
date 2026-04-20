from __future__ import annotations

from datetime import datetime, timezone

from bothunter.models import Classification, SwarmCluster, SwarmGraph, Thread
from bothunter.reporter.markdown import render_markdown


def _thread():
    dt = datetime(2026, 4, 1, tzinfo=timezone.utc)
    return Thread(id="x", title="Test thread", subreddit="test",
                  url="https://reddit.com/r/test/comments/x/", created_utc=dt,
                  comments=[], unique_users=["alice", "bob", "carol"])


def test_render_markdown_has_expected_sections():
    classifications = [
        Classification(username="alice", bot_probability=0.91,
                       contributing_signals=["account_age", "ai_generated_text"],
                       swarm_id=1),
        Classification(username="bob", bot_probability=0.82,
                       contributing_signals=["repeated_phrase"], swarm_id=1),
        Classification(username="carol", bot_probability=0.15,
                       contributing_signals=[], swarm_id=None),
    ]
    graph = SwarmGraph(edges=[], clusters=[
        SwarmCluster(id=1, member_usernames=["alice", "bob"],
                     mean_bot_probability=0.87,
                     dominant_narrative="pushing XCoin",
                     shared_signal_types=["temporal", "narrative"]),
    ])

    md = render_markdown(_thread(), classifications, graph)
    assert "# " in md and "Test thread" in md
    assert "## Summary" in md
    assert "## Swarms" in md
    assert "pushing XCoin" in md
    assert "## Top 10 most likely bots" in md
    assert "alice" in md
    assert "## Methodology" in md
