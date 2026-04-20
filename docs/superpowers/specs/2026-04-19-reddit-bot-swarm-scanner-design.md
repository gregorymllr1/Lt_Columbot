# Reddit Bot & Swarm Scanner — Design

**Date:** 2026-04-19
**Status:** Draft, pending implementation plan
**Working name:** `bothunter`

## 1. Problem

Reddit threads of any size often contain a mix of genuine commenters and inauthentic accounts: single-bot karma farmers, LLM-driven astroturf, and coordinated account networks pushing narratives or products. Given a thread URL, we want a grounded, inspectable read on:

1. How many commenters are likely human vs. likely bot (as probabilities, with shown signals).
2. Whether any of the bot-like accounts are connected to each other — part of a swarm or network — and what kind of connection it is.

Upvoter-level analysis is deliberately out of scope: Reddit's API does not expose upvoter identities, and workarounds either violate ToS or require authenticated scraping at scale.

## 2. Goals

- Given a Reddit thread URL, produce two artifacts per scan: an interactive `dashboard.html` and a `report.md`.
- Classify each unique commenter with a `bot_probability` (0–1) plus the specific signals that contributed.
- Detect candidate swarms (clusters of connected accounts) and characterize the connection types and shared narrative.
- Build a reusable **core engine** callable from multiple entry points — the v1 browser extension and (in v2) a Reddit bot account — without duplication.
- Respect Reddit API policy, rate limits, and ethical guardrails in code, not just in documentation.

## 3. Non-goals

- Upvoter identification or vote-flow analysis.
- Real-time thread monitoring.
- Historical cross-thread swarm tracking across time (candidate for v2).
- Hosted / public multi-user web version.
- Accusatory labeling. Output is probabilistic and signal-explained; "bot" never appears standalone without a confidence qualifier.
- Reddit-account summon interface (v2).

## 4. Architecture

Two deployable artifacts in v1 — the browser extension, and a local Python server that embeds the core engine behind an HTTP adapter. A future Reddit-bot entry point (v2) will be a third adapter calling the same engine.

```
┌─────────────────────┐       ┌──────────────────────────────────────┐
│  Browser Extension  │──────▶│         Local HTTP API               │
│  (Chrome/Firefox,   │  POST │      FastAPI @ localhost:8765        │
│  Manifest V3)       │       │                                      │
└─────────────────────┘       │  ┌────────────────────────────────┐  │
                              │  │        Core Engine             │  │
                              │  │                                │  │
                              │  │  fetcher → profiler →          │  │
                              │  │  heuristics → llm_analyzer →   │  │
                              │  │  graph_builder → classifier →  │  │
                              │  │  reporter                      │  │
                              │  └────────────────────────────────┘  │
                              │                                      │
                              │    SQLite cache (profiles, 24h TTL)  │
                              └──────────────────────────────────────┘
                                        │
                                        ▼
                              reports/<thread-id>/
                                ├─ dashboard.html  (interactive)
                                └─ report.md       (shareable)
```

**Rationale:**

- Core engine is a **library**. Adapters (HTTP, CLI, future Reddit bot) are thin shells — no duplicated logic.
- FastAPI for the v1 HTTP adapter: built-in async, SSE streaming for progress, auto-generated API docs.
- SQLite cache makes re-scans cheap and reduces pressure on Reddit's rate limit.
- The browser extension talks to `localhost:8765` only. No hosted service in v1.

## 5. Components

Each is a Python package with a single responsibility.

| Module | Job | Interface |
|---|---|---|
| `fetcher` | Pulls thread + unique commenters via PRAW. Handles rate limits, deleted/suspended accounts, pagination. | `fetch_thread(url) -> Thread` |
| `profiler` | For each commenter, pulls account metadata + last 100 comments. Uses SQLite cache. | `profile_user(username) -> UserProfile` |
| `heuristics` | Scores each user on cheap signals. Returns sub-scores only, never a verdict. | `score(profile) -> HeuristicScores` |
| `llm_analyzer` | Per-user content pass (Haiku 4.5): AI-generated text detection, stylistic fingerprint extraction, topic focus. Batch-friendly. | `analyze_user(profile) -> ContentSignals` |
| `graph_builder` | Pairwise comparisons across users. Computes edge weights for temporal, creation-date, stylistic, shared-sub signals (pure computation), then ONE Sonnet 4.6 call over candidate clusters for narrative alignment. Runs Louvain community detection over the weighted graph. | `build_graph(profiles, signals) -> SwarmGraph` |
| `classifier` | Fuses heuristic sub-scores + content signals + graph position into final `bot_probability` per user. | `classify(user, signals, graph) -> Classification` |
| `reporter` | Renders `dashboard.html` (Jinja2 template, Cytoscape.js graph, data embedded as JSON) and `report.md`. | `render(thread, classifications, graph) -> Paths` |
| `api` | FastAPI adapter: `POST /scan`, `GET /scan/{id}/status` (SSE), `GET /scan/{id}/report`. | HTTP endpoints |
| `extension` | Browser extension (Manifest V3). Popup with a "Scan this thread" button, progress bar, "Open report" link. | Chrome + Firefox |

**Enforced boundaries:**

- `fetcher` and `profiler` are the only modules that touch Reddit.
- `llm_analyzer` and the Sonnet call inside `graph_builder` are the only modules that touch the Claude API.
- `classifier` produces probabilities, never hard verdicts.
- `reporter` reads data and renders; it never computes scores. Report format can change independently of detection logic.

## 6. Data flow (one scan)

```
Extension click
     │  POST /scan { url }
     ▼
┌──────────────────────────────────────────────────────────────────┐
│ 1. fetcher.fetch_thread(url)                                     │
│    → Thread { id, title, subreddit, comments[], unique_users[] } │
│    Rate-limit aware; yields progress events                      │
└──────────────────────────────────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────────────────────────────────┐
│ 2. For each unique user (async, bounded concurrency = 8):        │
│      profile = profiler.profile_user(u)       ← SQLite cache     │
│      heur    = heuristics.score(profile)                         │
│      content = llm_analyzer.analyze_user(profile)  ← Haiku batch │
│    Emits progress as each user completes                         │
└──────────────────────────────────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────────────────────────────────┐
│ 3. graph_builder.build_graph(profiles, signals)                  │
│    • pairwise edges for temporal / creation-date / stylistic /   │
│      shared-sub signals                                          │
│    • ONE Sonnet call with top 10 candidate clusters (ranked by internal edge density) → narrative   │
│      alignment judgments                                         │
│    • Louvain community detection over the weighted graph        │
│    → SwarmGraph { nodes, edges, clusters[] }                     │
└──────────────────────────────────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────────────────────────────────┐
│ 4. classifier.classify(...) per user                             │
│    → Classification { bot_probability, contributing_signals[],   │
│      swarm_id? }                                                 │
└──────────────────────────────────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────────────────────────────────┐
│ 5. reporter.render(...)                                          │
│    → reports/<thread-id>/dashboard.html + report.md              │
└──────────────────────────────────────────────────────────────────┘
     │
     ▼
Extension polls status → "done" → opens dashboard.html
```

**Performance & cost budget:**

- Stage 2 is the slow path — concurrency capped at 8 to stay under Reddit's ~100 req/min authenticated limit.
- A 300-commenter thread: ~3–5 min first-time scan, ~30 sec when profiles are fully cached.
- Stage 3 Sonnet call is a **single** batched prompt over candidate clusters, not per-user.
- Expected LLM cost per 300-commenter thread: ~$0.30 Haiku + ~$0.10 Sonnet ≈ **$0.40 uncached**.
- Default scan cap: **500 unique commenters**. Above that, the extension warns and requires explicit confirmation.

## 7. Detection methodology

### 7.1 Per-user heuristics (no LLM)

| Signal | Computation | Why it matters |
|---|---|---|
| `account_age_days` | `now - created_utc` | Fresh accounts (<30d) weigh up; very old accounts weigh down. |
| `karma_ratio` | `comment_karma / (post_karma + 1)` | Extreme values (all comments or all posts) are unusual. |
| `username_pattern` | Regex match for Reddit's auto-suggested patterns (`Adjective_Noun_\d{3,}`, `\w+\d{4,}$`). | Weak but real tell for disposable accounts. |
| `posting_cadence` | Std dev of inter-comment gaps; entropy of active hours. | 24/7 steady cadence is bot-like; humans are bursty. |
| `subreddit_diversity` | Shannon entropy over last-100 comments' subs. | Single-issue posters weigh up. |
| `repeated_phrase_rate` | n-gram self-repetition across own comment history. | Templated responses fingerprint cheap bots. |
| `comment_length_distribution` | Mean, std dev, outlier shape of comment lengths. | Uniform lengths = templated. |

Each signal returns a 0–1 sub-score. No verdict is produced at this stage.

### 7.2 Per-user LLM content signals (Haiku 4.5)

One batched prompt per user over a sample of up to 25 comments (selected: 15 most recent + 10 longest from the remaining history, deduplicated). Returns:

- `ai_generated_probability` — classical LLM-text markers (structure, hedging, tell-tale phrases).
- `stylistic_fingerprint` — a compact embedding vector used for cross-user similarity (target ≈16 dims; exact shape settled in implementation).
- `topic_focus` — top 3 narrative themes the user consistently pushes.

### 7.3 Cross-user graph signals

Edges between users are weighted sums of:

| Edge type | Computation |
|---|---|
| `temporal` | Count of posts within ≤60s on the same thread, normalized by each user's activity. |
| `creation_cluster` | 1 if accounts created within ±24h of each other; scaled by cluster size. |
| `stylistic` | Cosine similarity between `stylistic_fingerprint` vectors, threshold ≥0.85. |
| `shared_niche_subs` | Jaccard over subreddits, weighted by `1/log(sub_subscriber_count)` so niches count more. |
| `narrative` | Sonnet 4.6 judgment over top candidate clusters: "do these accounts push aligned talking points?" 0–1. |

Louvain community detection runs over the resulting weighted graph. Communities are candidate swarms.

### 7.4 Final classification

```
bot_probability = weighted_sum(
    heuristic_subscores,     # 40% weight
    llm_content_signals,     # 35% weight
    graph_position_features  # 25% weight  (centrality in dense cluster)
)
```

Interpretation bands (surfaced in the UI):
- `> 0.7` — likely bot
- `0.4 – 0.7` — suspicious
- `< 0.4` — likely human

A user is flagged as **part of a swarm** when **all three** hold:
1. They sit in a Louvain community of ≥3 members.
2. The community's mean `bot_probability` is > 0.5.
3. At least **two** edge types contribute to their connections (not a single-signal coincidence).

Probabilities and contributing signals are always shown together. No black-box verdicts.

## 8. Report structure

### 8.1 `dashboard.html` — single self-contained file

Sections, top to bottom:

1. **Header** — thread title, subreddit, scan timestamp, counts.
2. **Summary tiles** — likely human / suspicious / likely bot counts and percentages.
3. **Swarm map** — force-directed Cytoscape.js graph. Nodes colored by `bot_probability`, clusters outlined and labeled. Clicking a node opens a side panel with per-user detail. Hovering an edge shows connection type.
4. **Commenters table** — sortable, filterable. Columns: user, probability, signals (H / L / G icons for heuristic / LLM / graph), swarm id, top 2–3 contributing reasons.
5. **Swarms** — one expandable panel per detected cluster. Shows shared signals, dominant narrative, member list.
6. **Methodology & confidence** — plain-English explanation of every signal, calibration notes, known blind spots (cached data staleness, deleted-comment gaps, LLM-dependent signals marked unavailable when an API call fails).

Rendered by Jinja2, data embedded as JSON, graph rendered client-side. No server required to view.

### 8.2 `report.md` — pasteable companion

- Same header and summary tiles (as a table).
- Table of detected swarms: members, signals, narrative.
- Top-10 most-likely-bot commenters table.
- Methodology footer.
- No graph (markdown can't render one); links back to the dashboard file.

### 8.3 Things deliberately excluded from the report

- No hard labels ("account X IS a bot"). Everything is probability + signals.
- No attribution to real-world entities. "These accounts show coordination patterns," not "these accounts are run by Company X."
- No PII beyond what's publicly visible on Reddit.

## 9. Edge cases

| Case | Handling |
|---|---|
| Deleted / suspended user in comments | Skip from profile stage; include in thread count with flag `unavailable`. Never raise. |
| Private profile | Mark `profile_private=true`, score using only thread-visible signals. |
| Shadow-banned account | Comments appear as `[removed]` to the logged-out API. Detected; excluded from per-user analysis. |
| Thread locked or deleted mid-scan | Fetcher completes with partial data; report marked `partial=true`. |
| Reddit rate-limit hit | Exponential backoff; progress event "slowed: waiting on rate limit"; scan never fails from rate-limit alone. |
| Thread > 500 commenters | Extension warns; requires explicit "scan anyway" click. Cap is configurable. |
| LLM API failure | Graph + heuristic signals still run; report marks LLM-dependent signals as `unavailable`; `bot_probability` is down-weighted accordingly and the fact surfaced in the report. |
| Cache hit | Profile ≤ 24h old reused. Stale profiles re-fetched. User can force-refresh via `?no_cache=1`. |
| Self-scan recursion (v2 Reddit bot in the thread) | The tool's own future bot account is whitelisted from analysis. |
| Very small threads (<10 commenters) | Classification runs; swarm detection suppressed (noise floor too high); fact surfaced in report. |

## 10. Testing strategy

- **Unit tests** per module, mocked PRAW + mocked Anthropic SDK. Each heuristic has a table-driven test.
- **Integration tests** with VCR.py recorded PRAW fixtures. Zero live API calls in CI.
- **Golden-report tests** — a known thread snapshot must produce a known classification distribution within tolerance. Catches scoring regressions.
- **End-to-end smoke test** — one live scan of a small, innocuous opt-in thread, run manually before releases.
- **Extension tests** — Playwright loads the extension, verifies popup → API call → report-open flow against a mocked local API.

## 11. Ethical guardrails (enforced in code)

- **Probabilities, not labels.** "Bot" never appears in user-facing text without a confidence qualifier.
- **Public data only.** No scraping of deleted comments, no login-authenticated scraping, no rate-limit evasion, no block evasion.
- **Methodology always shown.** Every flagged user links to the exact signals that contributed.
- **Honest User-Agent** per Reddit API policy: `bothunter/<version> by /u/<owner>`.
- **Rate-limit respect.** Hardcoded concurrency ceiling; honors `Retry-After` and 429 responses.
- **Bounded retention.** Cache TTL 24h. Purgeable via CLI. No retention beyond cache.

## 12. Tech stack

- **Language:** Python 3.11+
- **Reddit API:** PRAW (async mode)
- **LLM API:** `anthropic` SDK — Haiku 4.5 for per-user, Sonnet 4.6 for cross-user narrative pass. Prompt caching enabled for the narrative prompt.
- **Graph:** `networkx` for graph construction, `python-louvain` for community detection.
- **HTTP adapter:** FastAPI + `uvicorn`. SSE for progress streaming.
- **Templating:** Jinja2.
- **Dashboard viz:** Cytoscape.js (bundled, offline).
- **Storage:** SQLite via `sqlite3` stdlib; schema kept small.
- **Testing:** pytest, VCR.py, Playwright.
- **Extension:** Vanilla JS, Manifest V3, targets Chrome + Firefox.

## 13. Out of scope (v1)

- Upvoter analysis.
- Real-time thread monitoring.
- Cross-thread / historical swarm tracking (v2 candidate).
- Reddit-account summon interface (v2).
- Hosted public web version (v2).
- Multi-user auth, accounts, teams.

## 14. Setup prerequisites

- Reddit app registered at https://www.reddit.com/prefs/apps (script-type). Client id + secret required.
- Anthropic API key.
- Python 3.11+.

A one-command setup script writes these into a local `.env` in the project directory.
