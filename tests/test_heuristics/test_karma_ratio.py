from __future__ import annotations

from bothunter.heuristics.karma_ratio import score
from bothunter.models import UserProfile


def _profile(comment_karma, post_karma):
    return UserProfile(username="u", created_utc=None, comment_karma=comment_karma,
                       post_karma=post_karma, is_suspended=False, is_private=False,
                       recent_comments=[])


def test_zero_karma_returns_neutral():
    assert score(_profile(0, 0)) == 0.5


def test_all_comment_karma_scores_high():
    assert score(_profile(10000, 0)) > 0.7


def test_all_post_karma_scores_high():
    assert score(_profile(0, 10000)) > 0.7


def test_balanced_karma_scores_low():
    assert score(_profile(1000, 1000)) < 0.3
