from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from bothunter.api import Dependencies, build_app
from bothunter.cache import ProfileCache


class _FakeAuthor:
    def __init__(self, name): self.name = name


class _FakeComment:
    def __init__(self, id, author, minute):
        epoch = datetime(2026, 4, 1, tzinfo=timezone.utc).timestamp() + minute * 60
        self.id = id
        self.author = _FakeAuthor(author) if author else None
        self.body = f"text from {author} at minute {minute}"
        self.created_utc = epoch
        self.score = 1
        self.parent_id = "t3_x"
        self.subreddit = SimpleNamespace(display_name="test")


class _FakeSubmission:
    def __init__(self):
        self.id = "x"
        self.title = "Test"
        self.subreddit = SimpleNamespace(display_name="test")
        self.permalink = "/r/test/comments/x/test/"
        self.created_utc = datetime(2026, 4, 1, tzinfo=timezone.utc).timestamp()
        self._comments = [
            _FakeComment("c1", "alice", 0),
            _FakeComment("c2", "bob", 1),
            _FakeComment("c3", "alice", 2),
        ]

    async def load(self): return None

    @property
    def comments(self):
        items = self._comments

        class _Forest:
            async def replace_more(self, limit=0): return None
            def list(self): return list(items)

        return _Forest()


class _FakeRedditor:
    def __init__(self, name):
        self.name = name
        self.created_utc = datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp()
        self.comment_karma = 100
        self.link_karma = 10
        self.is_suspended = False

    @property
    def comments(self):
        name = self.name

        class _Endpoint:
            def new(self, limit):
                async def gen():
                    yield _FakeComment("p1", name, 0)
                return gen()

        return _Endpoint()

    async def load(self): return None


class _FakeReddit:
    async def submission(self, id): return _FakeSubmission()
    async def redditor(self, name): return _FakeRedditor(name)


def _fake_anthropic():
    def _ctor():
        return SimpleNamespace(messages=SimpleNamespace(
            create=AsyncMock(return_value=SimpleNamespace(content=[
                SimpleNamespace(text=json.dumps({
                    "ai_generated_probability": 0.2,
                    "stylistic_fingerprint": [0.5] * 16,
                    "topic_focus": ["x"],
                }))
            ]))
        ))
    return _ctor


def test_scan_end_to_end(tmp_path: Path):
    deps = Dependencies(
        reddit_factory=lambda: _FakeReddit(),
        anthropic_factory=_fake_anthropic(),
        cache_factory=lambda: ProfileCache(tmp_path / "c.sqlite"),
        reports_dir=tmp_path / "reports",
        concurrency=4,
        scan_cap=100,
    )
    app = build_app(deps)
    client = TestClient(app)

    r = client.post("/scan", json={"url": "https://reddit.com/r/test/comments/x/test/"})
    assert r.status_code == 200
    sid = r.json()["scan_id"]

    # drain the SSE stream; stop at "done" or "error"
    with client.stream("GET", f"/scan/{sid}/status") as resp:
        lines = []
        for chunk in resp.iter_lines():
            if not chunk:
                continue
            lines.append(chunk)
            if chunk.endswith("done") or chunk.startswith("data: error"):
                break
    assert any("done" in line for line in lines)

    r = client.get(f"/scan/{sid}/report")
    assert r.status_code == 200
    assert "<html" in r.text.lower()
