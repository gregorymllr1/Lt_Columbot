from __future__ import annotations

import json
from typing import Protocol

from bothunter.models import ContentSignals, UserProfile


_HAIKU_MODEL = "claude-haiku-4-5-20251001"

_SYSTEM = """You are a forensic text analyst. Given a sample of Reddit comments
from a single account, return a strict JSON object with three keys:

- "ai_generated_probability": float 0.0-1.0. Your estimate that these comments
  were produced by an LLM rather than a human (signals: hedging, bullet-point
  structure in casual contexts, list-heavy prose, formulaic transitions,
  "it's worth noting", "in conclusion", etc.).
- "stylistic_fingerprint": list of exactly 16 floats in [0.0, 1.0]. A compact
  fingerprint of the author's style. Suggested dimensions: avg sentence length,
  lexical variety, hedging rate, exclamation rate, question rate, code-switching,
  profanity rate, first-person rate, formality, emoji rate, past-tense rate,
  list-use rate, typo rate, contraction rate, adjective density, sentiment mean.
- "topic_focus": list of at most 3 short strings (each <=30 chars) naming the
  top narrative themes the author consistently pushes across these comments.

Return ONLY the JSON object. No prose, no markdown fences."""


class _AnthropicLike(Protocol):
    messages: "object"


def _select_sample(profile: UserProfile, max_size: int = 25) -> list[str]:
    comments = [c for c in profile.recent_comments if c.body.strip()]
    if not comments:
        return []
    recent = sorted(comments, key=lambda c: c.created_utc, reverse=True)[:15]
    longest = sorted(comments, key=lambda c: len(c.body), reverse=True)
    out: list[str] = [c.body for c in recent]
    seen = {c.id for c in recent}
    for c in longest:
        if c.id in seen:
            continue
        out.append(c.body)
        seen.add(c.id)
        if len(out) >= max_size:
            break
    return out


async def analyze_user(profile: UserProfile, *, client: _AnthropicLike) -> ContentSignals:
    sample = _select_sample(profile)
    if not sample:
        return ContentSignals(
            username=profile.username,
            ai_generated_probability=0.5,
            stylistic_fingerprint=[0.0] * 16,
            topic_focus=[],
        )

    joined = "\n\n---\n\n".join(sample)
    resp = await client.messages.create(
        model=_HAIKU_MODEL,
        max_tokens=1024,
        system=_SYSTEM,
        messages=[{"role": "user", "content": f"Comments from u/{profile.username}:\n\n{joined}"}],
    )
    text = resp.content[0].text
    data = json.loads(text)

    prob = _clamp(_as_float(data.get("ai_generated_probability"), 0.5))
    fp_raw = data.get("stylistic_fingerprint") or []
    fingerprint = [_clamp(_as_float(v, 0.0)) for v in fp_raw]
    fingerprint = (fingerprint + [0.0] * 16)[:16]
    topics = [str(t)[:30] for t in (data.get("topic_focus") or [])][:3]

    return ContentSignals(
        username=profile.username,
        ai_generated_probability=prob,
        stylistic_fingerprint=fingerprint,
        topic_focus=topics,
    )


def _as_float(v, default: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))
