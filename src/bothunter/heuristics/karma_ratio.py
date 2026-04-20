from __future__ import annotations

from bothunter.models import UserProfile


def score(profile: UserProfile) -> float:
    """Extreme skew between comment and post karma is bot-like."""
    total = profile.comment_karma + profile.post_karma
    if total <= 0:
        return 0.5
    comment_share = profile.comment_karma / total
    # max at 0 or 1 (extreme skew), min at 0.5 (balanced)
    skew = abs(comment_share - 0.5) * 2  # 0..1
    return skew
