from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from bothunter.cache import ProfileCache
from bothunter.models import Comment, UserProfile


def _profile(username: str = "alice") -> UserProfile:
    dt = datetime(2024, 1, 1, tzinfo=timezone.utc)
    c = Comment(id="c1", author=username, body="hi", created_utc=dt,
                score=1, parent_id="t3_x", subreddit="s")
    return UserProfile(username=username, created_utc=dt, comment_karma=10,
                       post_karma=5, is_suspended=False, is_private=False,
                       recent_comments=[c])


def test_cache_miss_returns_none(tmp_path: Path):
    cache = ProfileCache(tmp_path / "c.sqlite")
    assert cache.get("alice", ttl=timedelta(hours=24)) is None


def test_cache_roundtrip(tmp_path: Path):
    cache = ProfileCache(tmp_path / "c.sqlite")
    p = _profile()
    cache.put(p)
    got = cache.get("alice", ttl=timedelta(hours=24))
    assert got == p


def test_cache_respects_ttl(tmp_path: Path):
    cache = ProfileCache(tmp_path / "c.sqlite")
    cache.put(_profile(), fetched_at=datetime.now(timezone.utc) - timedelta(hours=48))
    assert cache.get("alice", ttl=timedelta(hours=24)) is None


def test_cache_overwrites_on_put(tmp_path: Path):
    cache = ProfileCache(tmp_path / "c.sqlite")
    cache.put(_profile())
    updated = UserProfile(username="alice", created_utc=_profile().created_utc,
                          comment_karma=999, post_karma=5, is_suspended=False,
                          is_private=False, recent_comments=[])
    cache.put(updated)
    got = cache.get("alice", ttl=timedelta(hours=24))
    assert got is not None
    assert got.comment_karma == 999
