from __future__ import annotations

from datetime import datetime, timezone
from math import exp

from bothunter.models import UserProfile


def score(profile: UserProfile) -> float:
    """Fresh accounts → high score. Decays exponentially with age."""
    if profile.created_utc is None:
        return 0.5
    age_days = (datetime.now(timezone.utc) - profile.created_utc).days
    # exp decay: 0 days ≈ 1.0, 30 days ≈ 0.75, 365 days ≈ 0.08
    return max(0.0, min(1.0, exp(-age_days / 150.0)))
