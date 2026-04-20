from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class Comment:
    id: str
    author: Optional[str]  # None if deleted/removed
    body: str
    created_utc: datetime
    score: int
    parent_id: str
    subreddit: str


@dataclass(frozen=True)
class Thread:
    id: str
    title: str
    subreddit: str
    url: str
    created_utc: datetime
    comments: list[Comment]
    unique_users: list[str]


@dataclass(frozen=True)
class UserProfile:
    username: str
    created_utc: Optional[datetime]
    comment_karma: int
    post_karma: int
    is_suspended: bool
    is_private: bool
    recent_comments: list[Comment]


@dataclass(frozen=True)
class HeuristicScores:
    username: str
    account_age: float
    karma_ratio: float
    username_pattern: float
    posting_cadence: float
    subreddit_diversity: float
    repeated_phrase: float
    comment_length: float


@dataclass(frozen=True)
class ContentSignals:
    username: str
    ai_generated_probability: float
    stylistic_fingerprint: list[float]
    topic_focus: list[str]


@dataclass(frozen=True)
class EdgeWeights:
    user_a: str
    user_b: str
    temporal: float = 0.0
    creation_cluster: float = 0.0
    stylistic: float = 0.0
    shared_niche_subs: float = 0.0
    narrative: float = 0.0

    @property
    def total(self) -> float:
        return (
            self.temporal
            + self.creation_cluster
            + self.stylistic
            + self.shared_niche_subs
            + self.narrative
        )


@dataclass(frozen=True)
class SwarmCluster:
    id: int
    member_usernames: list[str]
    mean_bot_probability: float
    dominant_narrative: str
    shared_signal_types: list[str]


@dataclass(frozen=True)
class SwarmGraph:
    edges: list[EdgeWeights]
    clusters: list[SwarmCluster]


@dataclass(frozen=True)
class Classification:
    username: str
    bot_probability: float
    contributing_signals: list[str]
    swarm_id: Optional[int]
