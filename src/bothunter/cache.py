from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from bothunter.models import Comment, UserProfile


_SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    username   TEXT PRIMARY KEY,
    fetched_at TEXT NOT NULL,
    data       TEXT NOT NULL
);
"""


class ProfileCache:
    def __init__(self, path: Path):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def get(self, username: str, ttl: timedelta) -> Optional[UserProfile]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT fetched_at, data FROM profiles WHERE username = ?",
                (username,),
            ).fetchone()
        if row is None:
            return None
        fetched_at = datetime.fromisoformat(row[0])
        if datetime.now(timezone.utc) - fetched_at > ttl:
            return None
        return _deserialize_profile(json.loads(row[1]))

    def put(self, profile: UserProfile, fetched_at: datetime | None = None) -> None:
        when = (fetched_at or datetime.now(timezone.utc)).isoformat()
        payload = json.dumps(_serialize_profile(profile))
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO profiles (username, fetched_at, data) "
                "VALUES (?, ?, ?)",
                (profile.username, when, payload),
            )
            conn.commit()


def _serialize_profile(p: UserProfile) -> dict:
    d = asdict(p)
    d["created_utc"] = p.created_utc.isoformat() if p.created_utc else None
    d["recent_comments"] = [_serialize_comment(c) for c in p.recent_comments]
    return d


def _serialize_comment(c: Comment) -> dict:
    d = asdict(c)
    d["created_utc"] = c.created_utc.isoformat()
    return d


def _deserialize_profile(d: dict) -> UserProfile:
    return UserProfile(
        username=d["username"],
        created_utc=datetime.fromisoformat(d["created_utc"]) if d["created_utc"] else None,
        comment_karma=d["comment_karma"],
        post_karma=d["post_karma"],
        is_suspended=d["is_suspended"],
        is_private=d["is_private"],
        recent_comments=[_deserialize_comment(c) for c in d["recent_comments"]],
    )


def _deserialize_comment(d: dict) -> Comment:
    return Comment(
        id=d["id"],
        author=d["author"],
        body=d["body"],
        created_utc=datetime.fromisoformat(d["created_utc"]),
        score=d["score"],
        parent_id=d["parent_id"],
        subreddit=d["subreddit"],
    )
