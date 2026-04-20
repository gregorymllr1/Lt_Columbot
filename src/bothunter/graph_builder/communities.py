from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import community as community_louvain  # from python-louvain
import networkx as nx

from bothunter.models import EdgeWeights


def detect_communities(
    edges: list[EdgeWeights], *, all_users: list[str]
) -> dict[str, int]:
    g = nx.Graph()
    g.add_nodes_from(all_users)
    for e in edges:
        w = e.total
        if w > 0:
            g.add_edge(e.user_a, e.user_b, weight=w)
    if g.number_of_edges() == 0:
        return {u: i for i, u in enumerate(all_users)}
    partition = community_louvain.best_partition(g, weight="weight", random_state=42)
    return partition


def top_clusters(
    communities: dict[str, int],
    edges: list[EdgeWeights],
    *,
    top_n: int = 10,
    min_size: int = 3,
) -> dict[int, list[str]]:
    by_cluster: dict[int, list[str]] = defaultdict(list)
    for user, cid in communities.items():
        by_cluster[cid].append(user)

    density: dict[int, float] = {}
    for cid, members in by_cluster.items():
        if len(members) < min_size:
            continue
        weight_sum = 0.0
        member_set = set(members)
        for e in edges:
            if e.user_a in member_set and e.user_b in member_set:
                weight_sum += e.total
        possible = max(1, len(list(combinations(members, 2))))
        density[cid] = weight_sum / possible

    ranked = sorted(density.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
    return {cid: sorted(by_cluster[cid]) for cid, _ in ranked}
