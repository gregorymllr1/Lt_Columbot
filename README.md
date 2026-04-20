# bothunter

Probabilistic bot & swarm detection for Reddit threads.

Given a Reddit thread URL, bothunter scans every commenter, scores each on
bot-like heuristics + LLM content analysis, builds a cross-user connection
graph, and produces a standalone HTML dashboard and a markdown report.

See `docs/superpowers/specs/2026-04-19-reddit-bot-swarm-scanner-design.md`
for the design.

## What it does NOT do

- Identify upvoters (Reddit's API does not expose this).
- Label accounts as bots. Output is probabilistic, with every flagged user's
  contributing signals shown.

## Install

1. Register a Reddit app at https://www.reddit.com/prefs/apps (type: "script").
2. Clone this repo.
3. Create a venv and install:

   ```bash
   python -m venv .venv
   source .venv/Scripts/activate   # Windows (git-bash); on Unix: .venv/bin/activate
   pip install -e '.[dev]'
   ```

4. Copy `.env.example` to `.env` and fill in:

   ```
   REDDIT_CLIENT_ID=...
   REDDIT_CLIENT_SECRET=...
   REDDIT_USER_AGENT=bothunter/0.1 by /u/yourname
   ANTHROPIC_API_KEY=sk-ant-...
   ```

5. Start the local API:

   ```bash
   bothunter serve
   ```

6. Load the extension:
   - Chrome: `chrome://extensions` → Developer mode → Load unpacked → pick `extension/`.
   - Firefox: `about:debugging` → This Firefox → Load Temporary Add-on → pick `extension/manifest.json`.

7. Open a Reddit thread, click the extension icon, click **Scan this thread**.

## Development

- `pytest` — run all tests.
- `ruff check src tests` — lint.
- `playwright install chromium` — once, before running extension tests.

## Cost & performance

Expected cost per 300-commenter thread: ~$0.40 uncached (Haiku + one Sonnet call).
First scan ~3-5 min. Repeat scans (profiles cached 24h): ~30 sec.
