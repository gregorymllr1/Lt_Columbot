from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from bothunter.classifier import assign_swarms, classify
from bothunter.graph_builder.communities import detect_communities, top_clusters
from bothunter.graph_builder.edges import build_edges
from bothunter.graph_builder.narrative import judge_narratives
from bothunter.heuristics.aggregator import score_all
from bothunter.llm_analyzer import analyze_user
from bothunter.models import Comment, SwarmCluster, SwarmGraph, Thread, UserProfile


FIXTURES = Path(__file__).parent / "fixtures"


def _thread_and_profiles():
    data = json.loads((FIXTURES / "golden_thread.json").read_text())
    now = datetime(2026, 4, 1, tzinfo=timezone.utc)
    thread_comments: list[Comment] = []
    profiles: dict[str, UserProfile] = {}

    for i, user in enumerate(data["commenters"]):
        created = now - timedelta(days=user["created_days_ago"])
        hist: list[Comment] = []
        for j, body in enumerate(user["bodies"]):
            dt = now - timedelta(minutes=i * 5 + j)
            c = Comment(
                id=f"{user['username']}_{j}",
                author=user["username"],
                body=body,
                created_utc=dt,
                score=1,
                parent_id="t3_x",
                subreddit="test",
            )
            hist.append(c)
            thread_comments.append(c)
        profiles[user["username"]] = UserProfile(
            username=user["username"],
            created_utc=created,
            comment_karma=user["comment_karma"],
            post_karma=user["post_karma"],
            is_suspended=False,
            is_private=False,
            recent_comments=hist,
        )

    thread = Thread(
        id=data["thread_id"],
        title=data["title"],
        subreddit=data["subreddit"],
        url="https://r/test",
        created_utc=now,
        comments=thread_comments,
        unique_users=list(profiles),
    )
    return thread, profiles


def _fake_anthropic_client(ai_prob_by_user: dict[str, float]):
    """Build a mock Anthropic client that handles both analyze_user and
    judge_narratives calls by inspecting prompt content."""

    async def fake_create(*, model, max_tokens, system, messages):
        content = messages[0]["content"]

        # analyze_user sends "Comments from u/<username>:\n\n..."
        if "Comments from u/" in content:
            name = content.split("Comments from u/", 1)[1].split(":", 1)[0].strip()
            prob = ai_prob_by_user.get(name, 0.5)
            if prob > 0.7:
                fingerprint = [0.6] * 16
            elif name == "gregory":
                fingerprint = [
                    0.2, 0.3, 0.1, 0.4, 0.3, 0.2, 0.5, 0.1,
                    0.4, 0.2, 0.1, 0.3, 0.2, 0.4, 0.5, 0.3,
                ]
            else:
                fingerprint = [
                    0.9, 0.8, 0.7, 0.85, 0.9, 0.75, 0.6, 0.8,
                    0.85, 0.9, 0.7, 0.8, 0.9, 0.7, 0.6, 0.85,
                ]
            payload = {
                "ai_generated_probability": prob,
                "stylistic_fingerprint": fingerprint,
                "topic_focus": ["buy-now"] if prob > 0.7 else ["misc"],
            }
        # judge_narratives sends "=== Cluster <cid> ==="
        else:
            payload = {"1": {"alignment": 0.9, "narrative": "shilling a product"}}

        return SimpleNamespace(
            content=[SimpleNamespace(text=json.dumps(payload))]
        )

    return SimpleNamespace(messages=SimpleNamespace(create=fake_create))


@pytest.mark.asyncio
async def test_golden_distribution_and_swarm():
    thread, profiles = _thread_and_profiles()
    expected = json.loads((FIXTURES / "golden_expected.json").read_text())

    client = _fake_anthropic_client({
        "Happy_Cactus_4892": 0.9,
        "Running_Bear_4455": 0.88,
        "Sunny_Penguin_7321": 0.87,
        "gregory": 0.1,
        "real_person_87": 0.15,
    })

    # Step 1: heuristic scores + LLM content analysis
    content: dict = {}
    heuristics: dict = {}
    for u, profile in profiles.items():
        heuristics[u] = score_all(profile)
        content[u] = await analyze_user(profile, client=client)

    # Step 2: graph construction
    edges = build_edges(thread, profiles, content)

    # Step 3: community detection
    communities = detect_communities(edges, all_users=list(profiles))
    candidates = top_clusters(communities, edges, top_n=10, min_size=2)

    # Step 4: narrative judgement
    narratives = await judge_narratives(candidates, profiles, client=client)

    # Step 5: classify each user (pre-swarm)
    pre = [
        classify(u, heuristics[u], content[u], SwarmGraph(edges=edges, clusters=[]))
        for u in profiles
    ]
    prob_by_user = {c.username: c.bot_probability for c in pre}

    # Step 6: build SwarmCluster objects and assign swarms
    clusters: list[SwarmCluster] = []
    for cid, members in candidates.items():
        alignment, narrative = narratives.get(cid, (0.0, "none"))
        mean_prob = sum(prob_by_user[u] for u in members) / len(members)
        clusters.append(
            SwarmCluster(
                id=cid,
                member_usernames=members,
                mean_bot_probability=mean_prob,
                dominant_narrative=narrative,
                shared_signal_types=[],
            )
        )

    final = assign_swarms(pre, clusters, edges)

    # Diagnostics on failure
    for c in final:
        print(f"  {c.username}: prob={c.bot_probability:.3f} swarm={c.swarm_id} "
              f"signals={c.contributing_signals}")
    print(f"  communities={communities}")
    print(f"  candidates={candidates}")

    # Assertions
    likely_bot = sum(1 for c in final if c.bot_probability > 0.7)
    suspicious = sum(1 for c in final if 0.4 <= c.bot_probability <= 0.7)
    likely_human = sum(1 for c in final if c.bot_probability < 0.4)

    assert likely_bot >= expected["likely_bot"], \
        f"got {likely_bot} likely bots, expected >= {expected['likely_bot']}"
    assert suspicious <= expected["suspicious_max"], \
        f"got {suspicious} suspicious, expected <= {expected['suspicious_max']}"
    assert likely_human >= expected["likely_human_min"], \
        f"got {likely_human} human, expected >= {expected['likely_human_min']}"

    if expected["swarm_required"]:
        bot_swarm_members = [c for c in final if c.swarm_id is not None]
        assert len(bot_swarm_members) >= expected["swarm_min_size"], \
            f"expected swarm of at least {expected['swarm_min_size']}, " \
            f"got {len(bot_swarm_members)}"
