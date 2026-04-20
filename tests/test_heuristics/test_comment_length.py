from __future__ import annotations

from datetime import datetime, timezone

from bothunter.heuristics.comment_length import score
from bothunter.models import Comment, UserProfile


def _c(body, i):
    return Comment(id=f"c{i}", author="u", body=body,
                   created_utc=datetime(2026, 4, 1, tzinfo=timezone.utc),
                   score=0, parent_id="", subreddit="s")


def _profile(bodies):
    return UserProfile(username="u", created_utc=None, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=[_c(b, i) for i, b in enumerate(bodies)])


def test_uniform_length_scores_high():
    assert score(_profile(["a" * 100 for _ in range(20)])) > 0.7


def test_varied_length_scores_low():
    bodies = ["hi", "a lot to say here, mostly about the thing I mentioned earlier" * 5,
              "yeah", "yup agreed with above", "I guess", "idk honestly"] * 4
    assert score(_profile(bodies)) < 0.4


def test_empty_returns_neutral():
    assert score(_profile([])) == 0.5
