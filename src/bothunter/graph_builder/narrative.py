from __future__ import annotations

import json
from typing import Protocol

from bothunter.models import UserProfile


_SONNET_MODEL = "claude-sonnet-4-6"

_SYSTEM = """You are a narrative-alignment analyst. For each numbered candidate
cluster of Reddit accounts, judge whether the members push aligned talking
points — even across different wordings. Consider narrative overlap, not just
surface similarity.

Return a strict JSON object where each key is the cluster id (as a string),
and each value is {"alignment": 0.0-1.0, "narrative": "<=80 chars describing
the shared narrative, or 'none' if not aligned"}.

Return ONLY the JSON object."""


class _AnthropicLike(Protocol):
    messages: "object"


async def judge_narratives(
    clusters: dict[int, list[str]],
    profiles: dict[str, UserProfile],
    *,
    client: _AnthropicLike,
    comments_per_user: int = 8,
) -> dict[int, tuple[float, str]]:
    if not clusters:
        return {}

    prompt_parts: list[str] = []
    for cid, members in clusters.items():
        prompt_parts.append(f"=== Cluster {cid} ===")
        for u in members:
            profile = profiles.get(u)
            sample = profile.recent_comments[:comments_per_user] if profile else []
            bodies = " | ".join(c.body[:200] for c in sample if c.body)
            prompt_parts.append(f"u/{u}: {bodies}")
        prompt_parts.append("")

    resp = await client.messages.create(
        model=_SONNET_MODEL,
        max_tokens=2048,
        system=_SYSTEM,
        messages=[{"role": "user", "content": "\n".join(prompt_parts)}],
    )
    data = json.loads(resp.content[0].text)

    out: dict[int, tuple[float, str]] = {}
    for cid in clusters:
        entry = data.get(str(cid)) or {}
        alignment = _clamp(_as_float(entry.get("alignment"), 0.0))
        narrative = str(entry.get("narrative") or "none")[:80]
        out[cid] = (alignment, narrative)
    return out


def _as_float(v, default: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))
