from __future__ import annotations

from datetime import datetime, timezone

from bothunter.heuristics.subreddit_diversity import score
from bothunter.models import Comment, UserProfile


def _c(sub, i):
    dt = datetime(2026, 4, 1, tzinfo=timezone.utc)
    return Comment(id=f"c{i}", author="u", body="", created_utc=dt,
                   score=0, parent_id="", subreddit=sub)


def _profile(subs):
    return UserProfile(username="u", created_utc=None, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=[_c(s, i) for i, s in enumerate(subs)])


def test_empty_returns_neutral():
    assert score(_profile([])) == 0.5


def test_single_sub_scores_high():
    assert score(_profile(["politics"] * 50)) > 0.8


def test_diverse_subs_score_low():
    assert score(_profile([f"sub_{i}" for i in range(30)])) < 0.3
