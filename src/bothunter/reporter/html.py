from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from bothunter import __version__
from bothunter.models import Classification, SwarmGraph, Thread


_TEMPLATE_DIR = Path(__file__).parent / "templates"


def render_html(
    thread: Thread,
    classifications: list[Classification],
    graph: SwarmGraph,
) -> str:
    env = Environment(
        loader=FileSystemLoader(_TEMPLATE_DIR),
        autoescape=select_autoescape(["html", "j2"]),
    )
    template = env.get_template("dashboard.html.j2")

    total = len(classifications)
    likely_bot = sum(1 for c in classifications if c.bot_probability > 0.7)
    suspicious = sum(1 for c in classifications if 0.4 <= c.bot_probability <= 0.7)
    likely_human = total - likely_bot - suspicious

    prob_by_user = {c.username: c.bot_probability for c in classifications}
    swarm_by_user = {c.username: c.swarm_id for c in classifications}
    graph_data = {
        "nodes": [
            {"id": u, "prob": prob_by_user.get(u, 0.0), "swarm": swarm_by_user.get(u)}
            for u in sorted(prob_by_user)
        ],
        "edges": [
            {
                "id": f"{e.user_a}--{e.user_b}",
                "source": e.user_a,
                "target": e.user_b,
                "weight": e.total,
            }
            for e in graph.edges
            if e.total > 0.0
        ],
    }

    return template.render(
        thread=thread,
        classifications=sorted(classifications, key=lambda c: c.bot_probability, reverse=True),
        clusters=graph.clusters,
        total=total,
        likely_bot=likely_bot,
        suspicious=suspicious,
        likely_human=likely_human,
        pct_human=_pct(likely_human, total),
        pct_susp=_pct(suspicious, total),
        pct_bot=_pct(likely_bot, total),
        scanned_at=datetime.now(timezone.utc).isoformat(),
        version=__version__,
        graph_data_json=json.dumps(graph_data),
    )


def _pct(n: int, total: int) -> int:
    return 0 if total == 0 else round(100 * n / total)
