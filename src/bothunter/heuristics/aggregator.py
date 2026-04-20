from __future__ import annotations

from bothunter.heuristics import (
    account_age,
    comment_length,
    karma_ratio,
    posting_cadence,
    repeated_phrase,
    subreddit_diversity,
    username_pattern,
)
from bothunter.models import HeuristicScores, UserProfile


def score_all(profile: UserProfile) -> HeuristicScores:
    return HeuristicScores(
        username=profile.username,
        account_age=account_age.score(profile),
        karma_ratio=karma_ratio.score(profile),
        username_pattern=username_pattern.score(profile),
        posting_cadence=posting_cadence.score(profile),
        subreddit_diversity=subreddit_diversity.score(profile),
        repeated_phrase=repeated_phrase.score(profile),
        comment_length=comment_length.score(profile),
    )
