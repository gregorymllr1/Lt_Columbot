from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bothunter.heuristics.aggregator import score_all
from bothunter.models import Comment, UserProfile


def test_aggregator_runs_all_scorers_and_returns_scores():
    now = datetime.now(timezone.utc)
    comment = Comment(id="c", author="u", body="a test comment",
                      created_utc=now, score=1, parent_id="", subreddit="s")
    profile = UserProfile(username="Happy_Cactus_4892",
                          created_utc=now - timedelta(days=5),
                          comment_karma=100, post_karma=0,
                          is_suspended=False, is_private=False,
                          recent_comments=[comment] * 5)

    scores = score_all(profile)
    assert scores.username == "Happy_Cactus_4892"
    for name in ("account_age", "karma_ratio", "username_pattern",
                 "posting_cadence", "subreddit_diversity", "repeated_phrase",
                 "comment_length"):
        value = getattr(scores, name)
        assert 0.0 <= value <= 1.0, f"{name} = {value}"
