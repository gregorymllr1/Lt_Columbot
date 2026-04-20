from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Protocol

from bothunter.models import Comment, Thread


_PERMALINK_RE = re.compile(r"/comments/([a-z0-9]+)(?:/|$)", re.IGNORECASE)
_SHORT_RE = re.compile(r"redd\.it/([a-z0-9]+)", re.IGNORECASE)


class _RedditLike(Protocol):
    async def submission(self, id: str): ...


def parse_submission_id(url_or_permalink: str) -> str:
    for pattern in (_PERMALINK_RE, _SHORT_RE):
        m = pattern.search(url_or_permalink)
        if m:
            return m.group(1)
    raise ValueError(f"Could not parse Reddit submission id from: {url_or_permalink!r}")


async def fetch_thread(url: str, *, reddit: _RedditLike) -> Thread:
    submission_id = parse_submission_id(url)
    submission = await reddit.submission(id=submission_id)
    await submission.load()
    forest = submission.comments
    await forest.replace_more(limit=0)

    comments: list[Comment] = []
    seen_users: list[str] = []
    seen_set: set[str] = set()

    for raw in forest.list():
        author_name = raw.author.name if raw.author is not None else None
        c = Comment(
            id=raw.id,
            author=author_name,
            body=raw.body,
            created_utc=datetime.fromtimestamp(raw.created_utc, tz=timezone.utc),
            score=raw.score,
            parent_id=raw.parent_id,
            subreddit=raw.subreddit.display_name,
        )
        comments.append(c)
        if author_name and author_name not in seen_set:
            seen_set.add(author_name)
            seen_users.append(author_name)

    return Thread(
        id=submission.id,
        title=submission.title,
        subreddit=submission.subreddit.display_name,
        url=f"https://www.reddit.com{submission.permalink}",
        created_utc=datetime.fromtimestamp(submission.created_utc, tz=timezone.utc),
        comments=comments,
        unique_users=seen_users,
    )
