from __future__ import annotations

from datetime import datetime, timezone

from bothunter.models import (
    Classification,
    EdgeWeights,
    SwarmCluster,
    SwarmGraph,
    Thread,
)
from bothunter.reporter.html import render_html


def test_render_html_contains_title_and_data_block():
    thread = Thread(id="x", title="Hello <world>", subreddit="test",
                    url="https://reddit.com/r/test/comments/x/",
                    created_utc=datetime(2026, 4, 1, tzinfo=timezone.utc),
                    comments=[], unique_users=["alice", "bob"])
    classifications = [
        Classification(username="alice", bot_probability=0.9,
                       contributing_signals=["account_age"], swarm_id=1),
        Classification(username="bob", bot_probability=0.1,
                       contributing_signals=[], swarm_id=None),
    ]
    graph = SwarmGraph(
        edges=[EdgeWeights(user_a="alice", user_b="bob", temporal=0.5)],
        clusters=[SwarmCluster(id=1, member_usernames=["alice"],
                               mean_bot_probability=0.9,
                               dominant_narrative="testing",
                               shared_signal_types=["temporal"])],
    )

    html = render_html(thread, classifications, graph)
    assert "Hello &lt;world&gt;" in html  # escaped
    assert '<script type="application/json" id="scan-data">' in html
    assert '"alice"' in html
    assert "cytoscape" in html.lower()
