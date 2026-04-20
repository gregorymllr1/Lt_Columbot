from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from bothunter.fetcher import fetch_thread, parse_submission_id


def test_parse_submission_id_from_full_url():
    url = "https://www.reddit.com/r/test/comments/abc123/my_post/"
    assert parse_submission_id(url) == "abc123"


def test_parse_submission_id_from_short_url():
    assert parse_submission_id("https://redd.it/abc123") == "abc123"


def test_parse_submission_id_raises_on_invalid():
    with pytest.raises(ValueError):
        parse_submission_id("not a reddit url")


class _FakeAuthor:
    def __init__(self, name):
        self.name = name


class _FakeComment:
    def __init__(self, *, id, author, body, created_utc, score, parent_id, subreddit):
        self.id = id
        self.author = _FakeAuthor(author) if author else None
        self.body = body
        self.created_utc = created_utc
        self.score = score
        self.parent_id = parent_id
        self.subreddit = SimpleNamespace(display_name=subreddit)


class _FakeSubmission:
    def __init__(self, *, id, title, subreddit, permalink, created_utc, comments):
        self.id = id
        self.title = title
        self.subreddit = SimpleNamespace(display_name=subreddit)
        self.permalink = permalink
        self.created_utc = created_utc
        self._comments = comments

    async def load(self):
        return None

    @property
    def comments(self):
        class _Forest:
            def __init__(self, items):
                self._items = items

            async def replace_more(self, limit=0):
                return None

            def list(self):
                return list(self._items)

        return _Forest(self._comments)


class _FakeReddit:
    def __init__(self, submission):
        self._submission = submission

    async def submission(self, id):
        assert id == self._submission.id
        return self._submission


@pytest.mark.asyncio
async def test_fetch_thread_builds_thread_with_unique_users():
    epoch = datetime(2026, 4, 1, tzinfo=timezone.utc).timestamp()
    comments = [
        _FakeComment(id="c1", author="alice", body="one", created_utc=epoch,
                     score=1, parent_id="t3_x", subreddit="test"),
        _FakeComment(id="c2", author=None, body="[deleted]", created_utc=epoch + 60,
                     score=0, parent_id="t3_x", subreddit="test"),
        _FakeComment(id="c3", author="bob", body="two", created_utc=epoch + 120,
                     score=3, parent_id="t1_c1", subreddit="test"),
        _FakeComment(id="c4", author="alice", body="three", created_utc=epoch + 180,
                     score=2, parent_id="t3_x", subreddit="test"),
    ]
    submission = _FakeSubmission(
        id="x", title="Title", subreddit="test",
        permalink="/r/test/comments/x/title/", created_utc=epoch, comments=comments
    )
    reddit = _FakeReddit(submission)

    url = "https://www.reddit.com/r/test/comments/x/title/"
    thread = await fetch_thread(url, reddit=reddit)

    assert thread.id == "x"
    assert thread.subreddit == "test"
    assert len(thread.comments) == 4
    assert thread.unique_users == ["alice", "bob"]
