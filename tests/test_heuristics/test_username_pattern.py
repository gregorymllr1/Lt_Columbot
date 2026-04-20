from __future__ import annotations

import pytest

from bothunter.heuristics.username_pattern import score
from bothunter.models import UserProfile


def _profile(name):
    return UserProfile(username=name, created_utc=None, comment_karma=0,
                       post_karma=0, is_suspended=False, is_private=False,
                       recent_comments=[])


@pytest.mark.parametrize("name,expected_high", [
    ("Happy_Cactus_4892", True),
    ("Running_Bear_1234", True),
    ("user_with_digits5678", True),
    ("cheese_lover", False),
    ("Gregory", False),
    ("xXx_MLG_xXx", False),
])
def test_username_pattern(name, expected_high):
    s = score(_profile(name))
    if expected_high:
        assert s >= 0.7, f"{name!r} expected >=0.7, got {s}"
    else:
        assert s <= 0.3, f"{name!r} expected <=0.3, got {s}"
