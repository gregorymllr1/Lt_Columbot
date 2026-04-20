from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bothunter.heuristics.posting_cadence import score
from bothunter.models import Comment, UserProfile


def _comment_at(minutes_offset: int) -> Comment:
    dt = datetime(2026, 4, 1, tzinfo=timezone.utc) + timedelta(minutes=minutes_offset)
    return Comment(id=f"c{minutes_offset}", author="u", body="x", created_utc=dt,
                   score=1, parent_id="t3_x", subreddit="s")


def _profile(comments):
    return UserProfile(username="u", created_utc=None, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=comments)


def test_no_comments_returns_neutral():
    assert score(_profile([])) == 0.5


def test_uniform_cadence_scores_high():
    # one comment every 30 min, 24/7
    comments = [_comment_at(i * 30) for i in range(48)]
    assert score(_profile(comments)) > 0.7


def test_human_bursty_cadence_scores_low():
    # 4 clusters of bursty activity
    offsets = [0, 1, 2, 300, 301, 302, 600, 601, 602, 900, 901, 902]
    comments = [_comment_at(o) for o in offsets]
    assert score(_profile(comments)) < 0.4
