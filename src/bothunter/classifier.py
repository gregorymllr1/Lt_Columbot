from __future__ import annotations

from dataclasses import replace

from bothunter.models import (
    Classification,
    ContentSignals,
    EdgeWeights,
    HeuristicScores,
    SwarmCluster,
    SwarmGraph,
)


_HEURISTIC_NAMES = (
    "account_age", "karma_ratio", "username_pattern", "posting_cadence",
    "subreddit_diversity", "repeated_phrase", "comment_length",
)
_EDGE_SIGNAL_NAMES = ("temporal", "creation_cluster", "stylistic",
                      "shared_niche_subs", "narrative")


def classify(
    username: str,
    heur: HeuristicScores,
    content: ContentSignals,
    graph: SwarmGraph,
) -> Classification:
    heur_mean = sum(getattr(heur, n) for n in _HEURISTIC_NAMES) / len(_HEURISTIC_NAMES)
    content_score = content.ai_generated_probability  # 0..1
    graph_centrality = _centrality(username, graph)

    probability = (
        0.40 * heur_mean
        + 0.35 * content_score
        + 0.25 * graph_centrality
    )

    contributing: list[str] = []
    for name in _HEURISTIC_NAMES:
        if getattr(heur, name) >= 0.7:
            contributing.append(name)
    if content_score >= 0.7:
        contributing.append("ai_generated_text")
    if graph_centrality >= 0.5:
        contributing.append("graph_centrality")

    return Classification(
        username=username,
        bot_probability=max(0.0, min(1.0, probability)),
        contributing_signals=contributing,
        swarm_id=None,  # filled in by assign_swarms
    )


def _centrality(username: str, graph: SwarmGraph) -> float:
    total = 0.0
    count = 0
    for e in graph.edges:
        if username == e.user_a or username == e.user_b:
            total += e.total
            count += 1
    if count == 0:
        return 0.0
    # average edge weight (0..N) → squash to 0..1 via tanh-ish
    mean_weight = total / count
    return min(1.0, mean_weight / 2.0)


def assign_swarms(
    classifications: list[Classification],
    clusters: list[SwarmCluster],
    edges: list[EdgeWeights],
) -> list[Classification]:
    by_user = {c.username: c for c in classifications}
    out: dict[str, Classification] = dict(by_user)

    for cluster in clusters:
        if len(cluster.member_usernames) < 3:
            continue
        if cluster.mean_bot_probability <= 0.5:
            continue
        member_set = set(cluster.member_usernames)
        active_signal_types: set[str] = set()
        for e in edges:
            if e.user_a in member_set and e.user_b in member_set:
                for name in _EDGE_SIGNAL_NAMES:
                    if getattr(e, name) > 0.0:
                        active_signal_types.add(name)
        if len(active_signal_types) < 2:
            continue
        for u in cluster.member_usernames:
            if u in out:
                out[u] = replace(out[u], swarm_id=cluster.id)

    return [out[c.username] for c in classifications]
