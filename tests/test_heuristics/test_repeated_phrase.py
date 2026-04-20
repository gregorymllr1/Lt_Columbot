from __future__ import annotations

from datetime import datetime, timezone

from bothunter.heuristics.repeated_phrase import score
from bothunter.models import Comment, UserProfile


def _c(body, i):
    return Comment(id=f"c{i}", author="u", body=body,
                   created_utc=datetime(2026, 4, 1, tzinfo=timezone.utc),
                   score=0, parent_id="", subreddit="s")


def _profile(bodies):
    return UserProfile(username="u", created_utc=None, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=[_c(b, i) for i, b in enumerate(bodies)])


def test_unique_comments_score_low():
    bodies = [
        "I totally disagree with the headline here",
        "This documentary changed my perspective on nutrition",
        "Who else noticed the camera tricks in the third scene",
        "Good luck with your exams tomorrow, you'll do great",
    ]
    assert score(_profile(bodies)) < 0.3


def test_templated_comments_score_high():
    bodies = ["Check out this amazing deal now!"] * 10
    assert score(_profile(bodies)) > 0.7


def test_few_comments_returns_neutral():
    assert score(_profile([])) == 0.5
