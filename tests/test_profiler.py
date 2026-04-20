from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from bothunter.cache import ProfileCache
from bothunter.models import UserProfile
from bothunter.profiler import profile_user


class _FakeRedditor:
    def __init__(self, *, name, created_utc, comment_karma, post_karma,
                 is_suspended=False, comments=None):
        self.name = name
        self.created_utc = created_utc
        self.comment_karma = comment_karma
        self.link_karma = post_karma
        self.is_suspended = is_suspended
        self._comments = comments or []

    @property
    def comments(self):
        owner = self

        class _CommentsEndpoint:
            def new(inner_self, limit):
                async def _gen():
                    for c in owner._comments[:limit]:
                        yield c
                return _gen()

        return _CommentsEndpoint()


class _FakeReddit:
    def __init__(self, redditor):
        self._redditor = redditor

    async def redditor(self, name):
        if self._redditor is None:
            raise RuntimeError("not found")
        assert name == self._redditor.name
        return self._redditor


@pytest.mark.asyncio
async def test_profile_user_fetches_and_caches(tmp_path: Path):
    epoch = datetime(2024, 6, 1, tzinfo=timezone.utc).timestamp()
    fake_comment = SimpleNamespace(
        id="c1", author=SimpleNamespace(name="alice"), body="hi",
        created_utc=epoch + 100, score=1, parent_id="t3_x",
        subreddit=SimpleNamespace(display_name="test"),
    )
    redditor = _FakeRedditor(name="alice", created_utc=epoch, comment_karma=50,
                             post_karma=10, comments=[fake_comment])
    cache = ProfileCache(tmp_path / "c.sqlite")

    profile = await profile_user("alice", reddit=_FakeReddit(redditor), cache=cache,
                                 ttl=timedelta(hours=24))
    assert profile.username == "alice"
    assert profile.comment_karma == 50
    assert profile.is_suspended is False
    assert len(profile.recent_comments) == 1

    # second call hits the cache — even with a broken reddit client, returns same
    profile_cached = await profile_user("alice", reddit=_FakeReddit(None),
                                        cache=cache, ttl=timedelta(hours=24))
    assert profile_cached == profile


@pytest.mark.asyncio
async def test_profile_user_handles_suspended(tmp_path: Path):
    class _Raising:
        async def redditor(self, name):
            raise _Suspended()

    class _Suspended(Exception):
        pass

    cache = ProfileCache(tmp_path / "c.sqlite")
    profile = await profile_user("ghost", reddit=_Raising(), cache=cache,
                                 ttl=timedelta(hours=24))
    assert profile.is_suspended is True
    assert profile.recent_comments == []
    assert profile.created_utc is None
