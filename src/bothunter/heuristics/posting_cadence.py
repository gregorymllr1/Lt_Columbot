from __future__ import annotations

from math import log2
from statistics import pstdev

from bothunter.models import UserProfile


def score(profile: UserProfile) -> float:
    """Low variance in inter-post gaps + flat active-hours distribution → bot-like."""
    comments = sorted(profile.recent_comments, key=lambda c: c.created_utc)
    if len(comments) < 3:
        return 0.5

    gaps = [
        (b.created_utc - a.created_utc).total_seconds()
        for a, b in zip(comments, comments[1:])
    ]
    mean_gap = sum(gaps) / len(gaps)
    if mean_gap <= 0:
        return 0.5
    cv = pstdev(gaps) / mean_gap  # coefficient of variation

    # Humans: cv typically > 1.5 (bursty).  Bots: cv < 0.5 (steady).
    steadiness = max(0.0, 1.0 - min(cv / 1.5, 1.0))  # 0..1, higher = steadier

    # Hour-of-day entropy. 24 bins; flat distribution = high entropy = bot-like.
    hour_counts = [0] * 24
    for c in comments:
        hour_counts[c.created_utc.hour] += 1
    total = sum(hour_counts)
    if total == 0:
        return steadiness
    probs = [h / total for h in hour_counts if h > 0]
    entropy = -sum(p * log2(p) for p in probs)
    max_entropy = log2(24)
    flatness = entropy / max_entropy  # 0..1

    return max(0.0, min(1.0, 0.6 * steadiness + 0.4 * flatness))
