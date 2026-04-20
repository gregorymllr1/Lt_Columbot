from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator, Callable, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from bothunter.classifier import assign_swarms, classify
from bothunter.fetcher import fetch_thread
from bothunter.graph_builder.communities import detect_communities, top_clusters
from bothunter.graph_builder.edges import build_edges
from bothunter.graph_builder.narrative import judge_narratives
from bothunter.heuristics.aggregator import score_all
from bothunter.llm_analyzer import analyze_user
from bothunter.models import Classification, SwarmCluster, SwarmGraph
from bothunter.profiler import profile_user
from bothunter.reporter.html import render_html
from bothunter.reporter.markdown import render_markdown


@dataclass
class _ScanState:
    id: str
    url: str
    status: str = "pending"
    progress: list[str] = field(default_factory=list)
    html_path: Optional[Path] = None
    md_path: Optional[Path] = None
    error: Optional[str] = None


@dataclass
class Dependencies:
    reddit_factory: Callable
    anthropic_factory: Callable
    cache_factory: Callable
    reports_dir: Path
    concurrency: int = 8
    scan_cap: int = 500


def build_app(deps: Dependencies) -> FastAPI:
    app = FastAPI(title="bothunter", version="0.1.0")
    scans: dict[str, _ScanState] = {}
    queues: dict[str, asyncio.Queue[str]] = {}

    @app.post("/scan")
    async def start_scan(payload: dict) -> dict:
        url = payload.get("url")
        if not url:
            raise HTTPException(400, "missing url")
        sid = uuid.uuid4().hex
        scans[sid] = _ScanState(id=sid, url=url)
        queues[sid] = asyncio.Queue()

        async def runner():
            try:
                await _run_scan(sid, url, deps, scans, queues)
            except Exception as exc:  # pragma: no cover (surface only)
                scans[sid].status = "failed"
                scans[sid].error = str(exc)
                await queues[sid].put(f"error: {exc}")

        asyncio.create_task(runner())
        return {"scan_id": sid}

    @app.get("/scan/{scan_id}/status")
    async def stream_status(scan_id: str):
        if scan_id not in scans:
            raise HTTPException(404, "unknown scan")
        q = queues[scan_id]

        async def gen() -> AsyncIterator[bytes]:
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=30)
                except asyncio.TimeoutError:
                    yield b": keep-alive\n\n"
                    continue
                yield f"data: {msg}\n\n".encode()
                if msg.startswith("done") or msg.startswith("error"):
                    return

        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.get("/scan/{scan_id}/report")
    async def get_report(scan_id: str, format: str = "html"):
        if scan_id not in scans:
            raise HTTPException(404, "unknown scan")
        state = scans[scan_id]
        if state.status != "done" or state.html_path is None:
            raise HTTPException(409, f"scan is {state.status}")
        if format == "json":
            return JSONResponse({"html_path": str(state.html_path),
                                 "md_path": str(state.md_path)})
        return FileResponse(state.html_path, media_type="text/html")

    return app


async def _run_scan(
    sid: str,
    url: str,
    deps: Dependencies,
    scans: dict[str, _ScanState],
    queues: dict[str, asyncio.Queue[str]],
) -> None:
    state = scans[sid]
    q = queues[sid]
    state.status = "running"

    reddit = deps.reddit_factory()
    anthropic_client = deps.anthropic_factory()
    cache = deps.cache_factory()

    await q.put("fetching thread")
    thread = await fetch_thread(url, reddit=reddit)

    unique = thread.unique_users[: deps.scan_cap]
    await q.put(f"profiling {len(unique)} users")
    sem = asyncio.Semaphore(deps.concurrency)

    async def _do(u: str):
        async with sem:
            profile = await profile_user(u, reddit=reddit, cache=cache)
            heur = score_all(profile)
            content = await analyze_user(profile, client=anthropic_client)
            await q.put(f"profiled u/{u}")
            return u, profile, heur, content

    results = await asyncio.gather(*(_do(u) for u in unique))
    profiles = {u: p for u, p, _, _ in results}
    heuristics = {u: h for u, _, h, _ in results}
    signals = {u: s for u, _, _, s in results}

    await q.put("building graph")
    edges = build_edges(thread, profiles, signals)
    communities = detect_communities(edges, all_users=list(profiles))
    candidates = top_clusters(communities, edges, top_n=10, min_size=3)

    await q.put("judging narrative alignment")
    narratives = await judge_narratives(candidates, profiles, client=anthropic_client)

    # preliminary classification to compute cluster means
    pre = [
        classify(u, heuristics[u], signals[u], SwarmGraph(edges=edges, clusters=[]))
        for u in profiles
    ]
    prob_by_user = {c.username: c.bot_probability for c in pre}

    clusters: list[SwarmCluster] = []
    for cid, members in candidates.items():
        alignment, narrative = narratives.get(cid, (0.0, "none"))
        signal_types = _active_signal_types(edges, set(members))
        mean_prob = sum(prob_by_user.get(u, 0.0) for u in members) / max(1, len(members))
        clusters.append(SwarmCluster(
            id=cid, member_usernames=members,
            mean_bot_probability=mean_prob,
            dominant_narrative=narrative,
            shared_signal_types=signal_types,
        ))
    final_graph = SwarmGraph(edges=edges, clusters=clusters)
    final_classifications = assign_swarms(pre, clusters, edges)

    await q.put("rendering reports")
    reports_dir = deps.reports_dir / thread.id
    reports_dir.mkdir(parents=True, exist_ok=True)
    html_path = reports_dir / "dashboard.html"
    md_path = reports_dir / "report.md"
    html_path.write_text(render_html(thread, final_classifications, final_graph),
                         encoding="utf-8")
    md_path.write_text(render_markdown(thread, final_classifications, final_graph),
                       encoding="utf-8")

    state.html_path = html_path
    state.md_path = md_path
    state.status = "done"
    await q.put("done")


def _active_signal_types(edges, member_set: set[str]) -> list[str]:
    types = []
    for name in ("temporal", "creation_cluster", "stylistic",
                 "shared_niche_subs", "narrative"):
        if any(
            e.user_a in member_set and e.user_b in member_set and getattr(e, name, 0) > 0
            for e in edges
        ):
            types.append(name)
    return types
