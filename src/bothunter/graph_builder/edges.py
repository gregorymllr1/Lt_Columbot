from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from itertools import combinations
from math import log

from bothunter.models import ContentSignals, EdgeWeights, Thread, UserProfile


def build_edges(
    thread: Thread,
    profiles: dict[str, UserProfile],
    signals: dict[str, ContentSignals],
    *,
    temporal_window: timedelta = timedelta(seconds=60),
    creation_window: timedelta = timedelta(hours=24),
    stylistic_threshold: float = 0.85,
) -> list[EdgeWeights]:
    usernames = sorted(profiles)
    temporal = _temporal_coincidence(thread, usernames, temporal_window)
    shared_subs = _shared_niche_subs(profiles)

    edges: list[EdgeWeights] = []
    for a, b in combinations(usernames, 2):
        creation = _creation_cluster(profiles[a], profiles[b], creation_window)
        stylistic = _stylistic(signals.get(a), signals.get(b), stylistic_threshold)
        edges.append(
            EdgeWeights(
                user_a=a,
                user_b=b,
                temporal=temporal.get((a, b), 0.0),
                creation_cluster=creation,
                stylistic=stylistic,
                shared_niche_subs=shared_subs.get((a, b), 0.0),
                narrative=0.0,
            )
        )
    return edges


def _temporal_coincidence(
    thread: Thread, usernames: list[str], window: timedelta
) -> dict[tuple[str, str], float]:
    per_user_posts: dict[str, list] = defaultdict(list)
    for c in thread.comments:
        if c.author in usernames:
            per_user_posts[c.author].append(c.created_utc)

    hits: dict[tuple[str, str], int] = defaultdict(int)
    for a, b in combinations(usernames, 2):
        for ta in per_user_posts.get(a, []):
            for tb in per_user_posts.get(b, []):
                if abs((ta - tb).total_seconds()) <= window.total_seconds():
                    hits[(a, b)] += 1

    # Normalize by the smaller user's activity on this thread
    out: dict[tuple[str, str], float] = {}
    for (a, b), count in hits.items():
        denom = max(1, min(len(per_user_posts[a]), len(per_user_posts[b])))
        out[(a, b)] = min(1.0, count / denom)
    return out


def _creation_cluster(a: UserProfile, b: UserProfile, window: timedelta) -> float:
    if a.created_utc is None or b.created_utc is None:
        return 0.0
    diff = abs((a.created_utc - b.created_utc).total_seconds())
    return 1.0 if diff <= window.total_seconds() else 0.0


def _stylistic(a: ContentSignals | None, b: ContentSignals | None, threshold: float) -> float:
    if a is None or b is None:
        return 0.0
    fa, fb = a.stylistic_fingerprint, b.stylistic_fingerprint
    if len(fa) != len(fb) or not fa:
        return 0.0
    num = sum(x * y for x, y in zip(fa, fb))
    den_a = sum(x * x for x in fa) ** 0.5
    den_b = sum(y * y for y in fb) ** 0.5
    if den_a == 0 or den_b == 0:
        return 0.0
    sim = num / (den_a * den_b)
    return sim if sim >= threshold else 0.0


def _shared_niche_subs(profiles: dict[str, UserProfile]) -> dict[tuple[str, str], float]:
    user_subs: dict[str, Counter] = {
        u: Counter(c.subreddit for c in p.recent_comments) for u, p in profiles.items()
    }

    sub_freq: Counter = Counter()
    for subs in user_subs.values():
        for sub in subs:
            sub_freq[sub] += 1

    total_users = max(1, len(profiles))
    out: dict[tuple[str, str], float] = {}
    for a, b in combinations(sorted(user_subs), 2):
        shared = set(user_subs[a]) & set(user_subs[b])
        if not shared:
            continue
        weight = 0.0
        for sub in shared:
            # rarer across users → heavier weight
            rarity = 1.0 / (log(sub_freq[sub] + 1) + 1.0)
            weight += rarity
        weight /= max(1, total_users)
        out[(a, b)] = min(1.0, weight)
    return out
