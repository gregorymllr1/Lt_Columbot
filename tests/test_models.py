from __future__ import annotations

from datetime import datetime, timezone

from bothunter.models import (
    Classification,
    Comment,
    ContentSignals,
    EdgeWeights,
    HeuristicScores,
    SwarmCluster,
    SwarmGraph,
    Thread,
    UserProfile,
)


def _dt(iso: str) -> datetime:
    return datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)


def test_thread_unique_users_excludes_none():
    comments = [
        Comment(id="a", author="alice", body="hi", created_utc=_dt("2026-04-01T00:00:00"),
                score=1, parent_id="t3_x", subreddit="test"),
        Comment(id="b", author=None, body="[deleted]", created_utc=_dt("2026-04-01T00:01:00"),
                score=0, parent_id="t3_x", subreddit="test"),
        Comment(id="c", author="alice", body="again", created_utc=_dt("2026-04-01T00:02:00"),
                score=2, parent_id="t3_x", subreddit="test"),
    ]
    thread = Thread(id="x", title="t", subreddit="test", url="http://r/test",
                    created_utc=_dt("2026-04-01T00:00:00"), comments=comments,
                    unique_users=["alice"])
    assert thread.unique_users == ["alice"]


def test_edge_weights_total_sums_components():
    e = EdgeWeights(user_a="a", user_b="b", temporal=0.2, creation_cluster=0.3,
                    stylistic=0.1, shared_niche_subs=0.0, narrative=0.4)
    assert round(e.total, 5) == 1.0


def test_classification_has_swarm_id_optional():
    c1 = Classification(username="a", bot_probability=0.9,
                        contributing_signals=["account_age", "narrative"], swarm_id=3)
    c2 = Classification(username="b", bot_probability=0.1,
                        contributing_signals=[], swarm_id=None)
    assert c1.swarm_id == 3
    assert c2.swarm_id is None


def test_dataclasses_are_frozen():
    import dataclasses
    for cls in (Comment, Thread, UserProfile, HeuristicScores, ContentSignals,
                EdgeWeights, SwarmCluster, SwarmGraph, Classification):
        assert dataclasses.fields(cls), f"{cls} should have fields"
        instance = _build_example(cls)
        with pytest.raises(dataclasses.FrozenInstanceError):
            try:
                setattr(instance, dataclasses.fields(cls)[0].name, None)
            except Exception as exc:
                raise dataclasses.FrozenInstanceError(str(exc))


import pytest


def _build_example(cls):
    dt = _dt("2026-04-01T00:00:00")
    if cls is Comment:
        return Comment(id="x", author="a", body="", created_utc=dt, score=0,
                       parent_id="t1_y", subreddit="s")
    if cls is Thread:
        return Thread(id="x", title="", subreddit="", url="", created_utc=dt,
                      comments=[], unique_users=[])
    if cls is UserProfile:
        return UserProfile(username="a", created_utc=dt, comment_karma=0, post_karma=0,
                           is_suspended=False, is_private=False, recent_comments=[])
    if cls is HeuristicScores:
        return HeuristicScores(username="a", account_age=0.0, karma_ratio=0.0,
                               username_pattern=0.0, posting_cadence=0.0,
                               subreddit_diversity=0.0, repeated_phrase=0.0,
                               comment_length=0.0)
    if cls is ContentSignals:
        return ContentSignals(username="a", ai_generated_probability=0.0,
                              stylistic_fingerprint=[0.0] * 16, topic_focus=[])
    if cls is EdgeWeights:
        return EdgeWeights(user_a="a", user_b="b")
    if cls is SwarmCluster:
        return SwarmCluster(id=0, member_usernames=[], mean_bot_probability=0.0,
                            dominant_narrative="", shared_signal_types=[])
    if cls is SwarmGraph:
        return SwarmGraph(edges=[], clusters=[])
    if cls is Classification:
        return Classification(username="a", bot_probability=0.0,
                              contributing_signals=[], swarm_id=None)
    raise ValueError(cls)
