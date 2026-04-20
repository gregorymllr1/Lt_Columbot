from __future__ import annotations

from collections import Counter
from math import log2

from bothunter.models import UserProfile


def score(profile: UserProfile) -> float:
    comments = profile.recent_comments
    if not comments:
        return 0.5
    counts = Counter(c.subreddit for c in comments)
    total = sum(counts.values())
    probs = [n / total for n in counts.values()]
    entropy = -sum(p * log2(p) for p in probs if p > 0)
    max_entropy = log2(len(counts)) if len(counts) > 1 else 1.0
    diversity = entropy / max_entropy if max_entropy > 0 else 0.0
    return max(0.0, min(1.0, 1.0 - diversity))  # low diversity → high score
