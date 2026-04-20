from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from bothunter.api import Dependencies, build_app
from bothunter.cache import ProfileCache
from bothunter.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(prog="bothunter")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Run the local HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--env-file", type=Path, default=None)
    args = parser.parse_args()

    if args.command == "serve":
        cfg = load_config(args.env_file)

        def reddit_factory():
            import asyncpraw
            return asyncpraw.Reddit(
                client_id=cfg.reddit_client_id,
                client_secret=cfg.reddit_client_secret,
                user_agent=cfg.reddit_user_agent,
            )

        def anthropic_factory():
            from anthropic import AsyncAnthropic
            return AsyncAnthropic(api_key=cfg.anthropic_api_key)

        def cache_factory():
            return ProfileCache(cfg.cache_path)

        deps = Dependencies(
            reddit_factory=reddit_factory,
            anthropic_factory=anthropic_factory,
            cache_factory=cache_factory,
            reports_dir=cfg.reports_dir,
            concurrency=cfg.concurrency,
            scan_cap=cfg.scan_cap,
        )
        app = build_app(deps)
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
