from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Protocol

from bothunter.cache import ProfileCache
from bothunter.models import Comment, UserProfile


class _RedditLike(Protocol):
    async def redditor(self, name: str): ...


async def profile_user(
    username: str,
    *,
    reddit: _RedditLike,
    cache: ProfileCache,
    ttl: timedelta = timedelta(hours=24),
    comment_limit: int = 100,
) -> UserProfile:
    cached = cache.get(username, ttl=ttl)
    if cached is not None:
        return cached

    profile = await _fetch_profile(username, reddit=reddit, comment_limit=comment_limit)
    cache.put(profile)
    return profile


async def _fetch_profile(
    username: str, *, reddit, comment_limit: int
) -> UserProfile:
    try:
        redditor = await reddit.redditor(username)
        await _load_if_needed(redditor)
    except Exception:
        return UserProfile(
            username=username,
            created_utc=None,
            comment_karma=0,
            post_karma=0,
            is_suspended=True,
            is_private=False,
            recent_comments=[],
        )

    created = getattr(redditor, "created_utc", None)
    created_dt = (
        datetime.fromtimestamp(created, tz=timezone.utc) if created is not None else None
    )

    recent: list[Comment] = []
    try:
        async for raw in redditor.comments.new(limit=comment_limit):
            recent.append(_build_comment(raw))
    except Exception:
        # private or rate-limited — keep what we have
        pass

    return UserProfile(
        username=username,
        created_utc=created_dt,
        comment_karma=int(getattr(redditor, "comment_karma", 0) or 0),
        post_karma=int(getattr(redditor, "link_karma", 0) or 0),
        is_suspended=bool(getattr(redditor, "is_suspended", False)),
        is_private=False,
        recent_comments=recent,
    )


async def _load_if_needed(redditor) -> None:
    loader = getattr(redditor, "load", None)
    if loader is not None:
        await loader()


def _build_comment(raw) -> Comment:
    author = raw.author.name if getattr(raw, "author", None) is not None else None
    return Comment(
        id=raw.id,
        author=author,
        body=raw.body,
        created_utc=datetime.fromtimestamp(raw.created_utc, tz=timezone.utc),
        score=raw.score,
        parent_id=raw.parent_id,
        subreddit=raw.subreddit.display_name,
    )
