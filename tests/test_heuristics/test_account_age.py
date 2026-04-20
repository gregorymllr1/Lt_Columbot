from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bothunter.heuristics.account_age import score
from bothunter.models import UserProfile


def _profile(created_at):
    return UserProfile(username="u", created_utc=created_at, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=[])


def test_fresh_account_scores_high():
    now = datetime.now(timezone.utc)
    assert score(_profile(now - timedelta(days=3))) > 0.8


def test_old_account_scores_low():
    now = datetime.now(timezone.utc)
    assert score(_profile(now - timedelta(days=3650))) < 0.2


def test_missing_created_utc_returns_neutral():
    assert score(_profile(None)) == 0.5
