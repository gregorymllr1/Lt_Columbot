from __future__ import annotations

from bothunter.graph_builder.communities import detect_communities, top_clusters
from bothunter.models import EdgeWeights


def test_detect_communities_splits_disconnected_components():
    edges = [
        EdgeWeights(user_a="a", user_b="b", temporal=0.9),
        EdgeWeights(user_a="c", user_b="d", temporal=0.9),
    ]
    comms = detect_communities(edges, all_users=["a", "b", "c", "d"])
    assert set(comms.keys()) == {"a", "b", "c", "d"}
    assert comms["a"] == comms["b"]
    assert comms["c"] == comms["d"]
    assert comms["a"] != comms["c"]


def test_top_clusters_ranks_by_internal_density():
    edges = [
        EdgeWeights(user_a="a", user_b="b", temporal=0.9),
        EdgeWeights(user_a="a", user_b="c", temporal=0.9),
        EdgeWeights(user_a="b", user_b="c", temporal=0.9),
        EdgeWeights(user_a="d", user_b="e", temporal=0.1),
    ]
    comms = {"a": 0, "b": 0, "c": 0, "d": 1, "e": 1}
    ranked = top_clusters(comms, edges, top_n=10, min_size=2)
    assert list(ranked)[0] == 0  # dense cluster ranked first
