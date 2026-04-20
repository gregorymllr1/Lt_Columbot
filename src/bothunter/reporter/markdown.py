from __future__ import annotations

from datetime import datetime, timezone

from bothunter.models import Classification, SwarmGraph, Thread


def render_markdown(
    thread: Thread,
    classifications: list[Classification],
    graph: SwarmGraph,
) -> str:
    total = len(classifications)
    likely_bot = sum(1 for c in classifications if c.bot_probability > 0.7)
    suspicious = sum(1 for c in classifications if 0.4 <= c.bot_probability <= 0.7)
    likely_human = total - likely_bot - suspicious

    lines: list[str] = []
    lines.append(f"# Bot & swarm scan — {thread.title}")
    lines.append("")
    lines.append(f"- **Subreddit:** r/{thread.subreddit}")
    lines.append(f"- **Thread:** {thread.url}")
    lines.append(f"- **Scanned:** {datetime.now(timezone.utc).isoformat()}")
    lines.append(f"- **Commenters analyzed:** {total}")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append("| Likely human | Suspicious | Likely bot |")
    lines.append("|---|---|---|")
    lines.append(f"| {likely_human} ({_pct(likely_human, total)}) | "
                 f"{suspicious} ({_pct(suspicious, total)}) | "
                 f"{likely_bot} ({_pct(likely_bot, total)}) |")
    lines.append("")

    lines.append("## Swarms")
    lines.append("")
    if not graph.clusters:
        lines.append("_No swarms detected._")
    else:
        for cluster in graph.clusters:
            lines.append(f"### Swarm #{cluster.id} — {len(cluster.member_usernames)} accounts")
            lines.append(f"- **Mean probability:** {cluster.mean_bot_probability:.2f}")
            lines.append(f"- **Shared signals:** {', '.join(cluster.shared_signal_types)}")
            lines.append(f"- **Dominant narrative:** {cluster.dominant_narrative}")
            lines.append(f"- **Members:** {', '.join('u/' + u for u in cluster.member_usernames)}")
            lines.append("")
    lines.append("")

    lines.append("## Top 10 most likely bots")
    lines.append("")
    lines.append("| User | Probability | Signals | Swarm |")
    lines.append("|---|---|---|---|")
    top = sorted(classifications, key=lambda c: c.bot_probability, reverse=True)[:10]
    for c in top:
        signals = ", ".join(c.contributing_signals) or "—"
        swarm = f"#{c.swarm_id}" if c.swarm_id is not None else "—"
        lines.append(f"| u/{c.username} | {c.bot_probability:.2f} | {signals} | {swarm} |")
    lines.append("")

    lines.append("## Methodology")
    lines.append("")
    lines.append(
        "Probabilities fuse: account-age / karma-ratio / username-pattern / "
        "posting-cadence / subreddit-diversity / repeated-phrase / comment-length "
        "heuristics (40%), LLM content analysis including AI-generated text "
        "detection (35%), and graph centrality within detected swarm clusters "
        "(25%). Swarm membership requires ≥3 members, mean probability > 0.5, "
        "and at least two edge-signal types. All values are probabilistic — "
        "no hard bot labels are produced."
    )
    lines.append("")
    return "\n".join(lines)


def _pct(n: int, total: int) -> str:
    if total == 0:
        return "0%"
    return f"{100 * n / total:.0f}%"
