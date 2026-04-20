from __future__ import annotations

from datetime import datetime, timezone

from bothunter.classifier import classify, assign_swarms
from bothunter.models import (
    Classification,
    ContentSignals,
    EdgeWeights,
    HeuristicScores,
    SwarmCluster,
    SwarmGraph,
)


def _heur(name, val):
    return HeuristicScores(username=name, account_age=val, karma_ratio=val,
                           username_pattern=val, posting_cadence=val,
                           subreddit_diversity=val, repeated_phrase=val,
                           comment_length=val)


def _sig(name, ai):
    return ContentSignals(username=name, ai_generated_probability=ai,
                          stylistic_fingerprint=[0.5] * 16, topic_focus=[])


def test_classify_combines_signals_with_spec_weights():
    # All-high signals → high probability
    heur = _heur("u", 1.0)
    sig = _sig("u", 1.0)
    graph = SwarmGraph(edges=[], clusters=[])
    c = classify("u", heur, sig, graph)
    assert c.bot_probability >= 0.75
    assert c.swarm_id is None


def test_classify_returns_zero_when_all_signals_zero():
    heur = _heur("u", 0.0)
    sig = _sig("u", 0.0)
    graph = SwarmGraph(edges=[], clusters=[])
    c = classify("u", heur, sig, graph)
    assert c.bot_probability < 0.1


def test_assign_swarms_requires_three_conditions():
    # Cluster of 3, mean > 0.5, two edge types
    graph_edges = [
        EdgeWeights(user_a="a", user_b="b", temporal=0.9, stylistic=0.9),
        EdgeWeights(user_a="b", user_b="c", temporal=0.9, stylistic=0.9),
        EdgeWeights(user_a="a", user_b="c", temporal=0.9, stylistic=0.9),
    ]
    cluster = SwarmCluster(id=1, member_usernames=["a", "b", "c"],
                           mean_bot_probability=0.8,
                           dominant_narrative="x", shared_signal_types=[])
    classifications = [
        Classification(username="a", bot_probability=0.8, contributing_signals=[], swarm_id=None),
        Classification(username="b", bot_probability=0.8, contributing_signals=[], swarm_id=None),
        Classification(username="c", bot_probability=0.8, contributing_signals=[], swarm_id=None),
    ]
    assigned = assign_swarms(classifications, [cluster], graph_edges)
    assert all(c.swarm_id == 1 for c in assigned)


def test_assign_swarms_rejects_single_signal_cluster():
    # Three members, mean > 0.5, but only ONE edge type → not a swarm
    graph_edges = [
        EdgeWeights(user_a="a", user_b="b", stylistic=0.9),
        EdgeWeights(user_a="b", user_b="c", stylistic=0.9),
    ]
    cluster = SwarmCluster(id=1, member_usernames=["a", "b", "c"],
                           mean_bot_probability=0.8,
                           dominant_narrative="", shared_signal_types=[])
    classifications = [
        Classification(username=u, bot_probability=0.8, contributing_signals=[], swarm_id=None)
        for u in ("a", "b", "c")
    ]
    assigned = assign_swarms(classifications, [cluster], graph_edges)
    assert all(c.swarm_id is None for c in assigned)
