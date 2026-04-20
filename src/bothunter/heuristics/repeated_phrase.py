from __future__ import annotations

from collections import Counter

from bothunter.models import UserProfile


def score(profile: UserProfile) -> float:
    comments = [c.body for c in profile.recent_comments if c.body]
    if len(comments) < 3:
        return 0.5

    # 5-gram overlap across comments
    all_ngrams: list[str] = []
    for body in comments:
        words = body.lower().split()
        for i in range(len(words) - 4):
            all_ngrams.append(" ".join(words[i:i + 5]))

    if not all_ngrams:
        return 0.5

    counts = Counter(all_ngrams)
    repeated = sum(c - 1 for c in counts.values() if c > 1)
    ratio = repeated / len(all_ngrams)
    # normalize: 0% repetition → 0, 30%+ repetition → ~1
    return max(0.0, min(1.0, ratio / 0.3))
