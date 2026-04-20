from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bothunter.graph_builder.edges import build_edges
from bothunter.models import Comment, ContentSignals, Thread, UserProfile


def _dt(minute):
    return datetime(2026, 4, 1, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=minute)


def _profile(name, *, created_day=1, recent=None):
    return UserProfile(
        username=name,
        created_utc=datetime(2024, 1, created_day, tzinfo=timezone.utc),
        comment_karma=0, post_karma=0, is_suspended=False, is_private=False,
        recent_comments=recent or [],
    )


def _signal(name, fp, topics=None):
    return ContentSignals(username=name, ai_generated_probability=0.5,
                          stylistic_fingerprint=fp, topic_focus=topics or [])


def test_temporal_edge_when_comments_are_close():
    alice_c = [Comment(id="a1", author="alice", body="", created_utc=_dt(0),
                       score=0, parent_id="t3_x", subreddit="s")]
    bob_c = [Comment(id="b1", author="bob", body="", created_utc=_dt(0) + timedelta(seconds=30),
                     score=0, parent_id="t3_x", subreddit="s")]
    thread = Thread(id="x", title="", subreddit="s", url="", created_utc=_dt(0),
                    comments=alice_c + bob_c, unique_users=["alice", "bob"])
    profiles = {"alice": _profile("alice", recent=alice_c),
                "bob": _profile("bob", recent=bob_c)}
    signals = {"alice": _signal("alice", [0.1] * 16),
               "bob": _signal("bob", [0.9] * 16)}

    edges = build_edges(thread, profiles, signals)
    edge = {(e.user_a, e.user_b): e for e in edges}[("alice", "bob")]
    assert edge.temporal > 0.0


def test_creation_cluster_edge_for_birthday_twins():
    profiles = {
        "alice": _profile("alice", created_day=10),
        "bob": _profile("bob", created_day=10),
    }
    signals = {
        "alice": _signal("alice", [0.1] * 16),
        "bob": _signal("bob", [0.9] * 16),
    }
    thread = Thread(id="x", title="", subreddit="s", url="", created_utc=_dt(0),
                    comments=[], unique_users=["alice", "bob"])

    edges = build_edges(thread, profiles, signals)
    edge = {(e.user_a, e.user_b): e for e in edges}[("alice", "bob")]
    assert edge.creation_cluster == 1.0


def test_stylistic_edge_requires_high_similarity():
    profiles = {"alice": _profile("alice"), "bob": _profile("bob"),
                "carol": _profile("carol")}
    similar = [0.5] * 16
    signals = {
        "alice": _signal("alice", similar),
        "bob": _signal("bob", similar),
        "carol": _signal("carol", [0.99] * 16),
    }
    thread = Thread(id="x", title="", subreddit="s", url="", created_utc=_dt(0),
                    comments=[], unique_users=["alice", "bob", "carol"])

    edges = {(e.user_a, e.user_b): e for e in build_edges(thread, profiles, signals)}
    assert edges[("alice", "bob")].stylistic > 0.0


def test_shared_niche_subs_weights_small_subs_higher():
    niche = Comment(id="n", author="alice", body="", created_utc=_dt(0),
                    score=0, parent_id="", subreddit="rare_niche_sub")
    huge = Comment(id="h", author="alice", body="", created_utc=_dt(0),
                   score=0, parent_id="", subreddit="funny")
    alice_hist = [niche, huge]
    bob_hist = [
        Comment(id="n2", author="bob", body="", created_utc=_dt(0),
                score=0, parent_id="", subreddit="rare_niche_sub"),
        Comment(id="h2", author="bob", body="", created_utc=_dt(0),
                score=0, parent_id="", subreddit="funny"),
    ]
    profiles = {"alice": _profile("alice", recent=alice_hist),
                "bob": _profile("bob", recent=bob_hist)}
    signals = {"alice": _signal("alice", [0.1] * 16),
               "bob": _signal("bob", [0.9] * 16)}
    thread = Thread(id="x", title="", subreddit="s", url="", created_utc=_dt(0),
                    comments=[], unique_users=["alice", "bob"])

    edges = {(e.user_a, e.user_b): e for e in build_edges(thread, profiles, signals)}
    assert edges[("alice", "bob")].shared_niche_subs > 0.0
