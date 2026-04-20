from __future__ import annotations

from statistics import mean, pstdev

from bothunter.models import UserProfile


def score(profile: UserProfile) -> float:
    lengths = [len(c.body) for c in profile.recent_comments if c.body]
    if len(lengths) < 3:
        return 0.5
    mu = mean(lengths)
    if mu <= 0:
        return 0.5
    cv = pstdev(lengths) / mu
    # Humans: cv typically > 1.0. Bots/templates: cv < 0.3.
    uniformity = max(0.0, 1.0 - min(cv, 1.0))
    return uniformity
