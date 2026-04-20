from __future__ import annotations

import re

from bothunter.models import UserProfile


_AUTO_SUGGESTED_RE = re.compile(r"^[A-Z][a-z]+_[A-Z][a-z]+_\d{3,}$")
_TRAILING_DIGITS_RE = re.compile(r"[A-Za-z]{3,}\d{4,}$")


def score(profile: UserProfile) -> float:
    name = profile.username
    if _AUTO_SUGGESTED_RE.match(name):
        return 0.9
    if _TRAILING_DIGITS_RE.search(name):
        return 0.75
    return 0.1
