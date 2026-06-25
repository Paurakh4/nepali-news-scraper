#!/usr/bin/env python3
"""
Nepali News Scraper — Main Entry Point

Loads configuration, runs all enabled source scrapers (optionally in parallel),
deduplicates articles, writes consolidated output to data/latest_news.json,
and optionally archives a timestamped copy to data/history/.

Usage:
    python scraper.py                              # normal run
    python scraper.py --config custom_config.yaml  # custom config
    python scraper.py --source Setopati             # only specific source(s)
    python scraper.py --verbose                     # debug logging
    python scraper.py --no-history                  # skip history archive
    python scraper.py --dry-run                     # scrape but don't write
    python scraper.py --output custom.json          # custom output path
"""

import argparse
import concurrent.futures
import importlib
import json
import logging
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from scrapers.base import nepali_now, normalize_url, normalize_title


def setup_logging(log_path: str, verbose: bool = False) -> None:
    """Configure logging to both console and log file."""
    log_dir = Path(log_path).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Remove existing handlers (avoid duplicates on repeated calls)
    for h in list(root_logger.handlers):
        root_logger.removeHandler(h)

    # File handler (always INFO level)
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setLevel(logging.INFO)
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    root_logger.addHandler(fh)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if verbose else logging.INFO)
    ch.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(ch)


def load_config(config_path: str) -> dict:
    """Load and validate YAML configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not config.get("sources"):
        raise ValueError("No sources defined in configuration")

    return config


def run_source(source_cfg: dict, settings: dict) -> tuple[str, list[dict], str]:
    """
    Dynamically import a scraper module, instantiate, and run it.
    Returns (source_name, articles, status_message).
    """
    module_path = source_cfg["module"]
    class_name = source_cfg["class"]
    source_name = source_cfg["name"]
    url = source_cfg["url"]
    timeout = settings.get("timeout", 15)
    user_agent = settings.get("user_agent")
    max_retries = source_cfg.get("max_retries", settings.get("max_retries", 3))
    retry_delay = source_cfg.get("retry_delay", settings.get("retry_delay", 1.0))
    max_articles = source_cfg.get("max_articles", 0)

    try:
        module = importlib.import_module(module_path)
        scraper_class = getattr(module, class_name)
        scraper = scraper_class(
            source_name=source_name,
            url=url,
            timeout=timeout,
            user_agent=user_agent,
            max_retries=max_retries,
            retry_delay=retry_delay,
            max_articles=max_articles,
        )
        articles = scraper.scrape()
        return source_name, articles, "ok"
    except Exception as e:
        logging.getLogger(__name__).error(f"  {source_name}: Failed — {e}")
        return source_name, [], str(e)


def deduplicate_cross_source(articles: list[dict]) -> list[dict]:
    """Deduplicate articles across sources by normalized URL and title."""
    seen_urls = set()
    seen_titles = set()
    result = []
    for article in articles:
        url_key = normalize_url(article.get("url", ""))
        title_key = normalize_title(article.get("title", ""))
        if url_key and url_key in seen_urls:
            continue
        if title_key and title_key in seen_titles:
            continue
        if url_key:
            seen_urls.add(url_key)
        if title_key:
            seen_titles.add(title_key)
        result.append(article)
    return result


def write_history(output_data: dict, history_dir: Path, retention_days: int) -> None:
    """Write a timestamped copy of the output to the history directory and prune old files."""
    history_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone(timedelta(hours=5, minutes=45)))
    filename = f"{timestamp.strftime('%Y-%m-%d_%H%M%S')}.json"
    history_path = history_dir / filename

    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    logging.getLogger(__name__).info(f"History saved: {history_path}")

    # Prune old history files
    if retention_days > 0:
        cutoff = datetime.now(timezone(timedelta(hours=5, minutes=45))) - timedelta(days=retention_days)
        for old_file in history_dir.glob("*.json"):
            try:
                file_time = datetime.strptime(old_file.stem, "%Y-%m-%d_%H%M%S")
                file_time = file_time.replace(tzinfo=timezone(timedelta(hours=5, minutes=45)))
                if file_time < cutoff:
                    old_file.unlink()
                    logging.getLogger(__name__).debug(f"Pruned old history: {old_file.name}")
            except (ValueError, OSError):
                continue


def main():
    parser = argparse.ArgumentParser(description="Nepali News Scraper")
    parser.add_argument("--config", default="config.yaml", help="Path to configuration file (default: config.yaml)")
    parser.add_argument("--source", action="append", help="Only scrape specified source(s) by name (can repeat)")
    parser.add_argument("--output", help="Custom output file path (relative to project root)")
    parser.add_argument("--verbose", action="store_true", help="Enable debug-level logging")
    parser.add_argument("--no-history", action="store_true", help="Skip writing historical archive")
    parser.add_argument("--dry-run", action="store_true", help="Scrape but don't write output files")
    args = parser.parse_args()

    # Resolve project root (directory containing this script)
    project_root = Path(__file__).resolve().parent

    # Load config
    config_path = project_root / args.config
    config = load_config(str(config_path))
    settings = config.get("settings", {})

    # Setup logging
    log_path = project_root / settings.get("log_file", "logs/scraper.log")
    setup_logging(str(log_path), verbose=args.verbose)

    log = logging.getLogger(__name__)
    log.info("=" * 50)
    log.info("Started scraping")
    log.info("=" * 50)

    # Filter sources
    sources = config["sources"]
    if args.source:
        source_names = set(args.source)
        sources = [s for s in sources if s["name"] in source_names]
        if not sources:
            log.error(f"No matching sources found for: {args.source}")
            sys.exit(1)

    enabled_sources = [s for s in sources if s.get("enabled", True)]
    skipped = [s for s in sources if not s.get("enabled", True)]
    for s in skipped:
        log.info(f"  {s['name']}: Skipped (disabled)")

    # Run scrapers
    all_articles: list[dict] = []
    source_results: list[dict] = []
    max_workers = settings.get("max_workers", 0)

    if max_workers > 1 and len(enabled_sources) > 1:
        log.info(f"Running {len(enabled_sources)} sources with {max_workers} workers")
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(run_source, s, settings): s
                for s in enabled_sources
            }
            for future in concurrent.futures.as_completed(futures):
                source_cfg = futures[future]
                try:
                    name, articles, status = future.result()
                except Exception as e:
                    name = source_cfg["name"]
                    articles = []
                    status = str(e)
                    log.error(f"  {name}: Exception — {e}")

                all_articles.extend(articles)
                source_results.append({"name": name, "count": len(articles), "status": status})
                log.info(f"  {name}: {len(articles)} articles")
    else:
        delay = settings.get("delay_between_sources", 2)
        for i, source_cfg in enumerate(enabled_sources):
            log.info(f"  --- {source_cfg['name']} ---")
            name, articles, status = run_source(source_cfg, settings)
            all_articles.extend(articles)
            source_results.append({"name": name, "count": len(articles), "status": status})
            log.info(f"  {name}: {len(articles)} articles")

            if delay > 0 and i < len(enabled_sources) - 1:
                time.sleep(delay)

    # Cross-source deduplication
    before_dedup = len(all_articles)
    all_articles = deduplicate_cross_source(all_articles)
    if before_dedup != len(all_articles):
        log.info(f"Deduplication: {before_dedup} → {len(all_articles)} articles ({before_dedup - len(all_articles)} duplicates removed)")

    # Build output
    scraped_at = nepali_now()
    output = {
        "scraped_at": scraped_at,
        "total_articles": len(all_articles),
        "sources": source_results,
        "articles": all_articles,
    }

    if args.dry_run:
        log.info("Dry run — skipping output write")
    else:
        # Write main output
        output_path = project_root / (args.output or settings.get("output_file", "data/latest_news.json"))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)

        # Write history
        if not args.no_history and settings.get("history_enabled", True):
            history_dir = project_root / settings.get("history_dir", "data/history")
            retention = settings.get("history_retention_days", 30)
            write_history(output, history_dir, retention)

    # Summary log
    log.info("")
    log.info("-" * 50)
    for result in source_results:
        status_str = "" if result["status"] == "ok" else f" ({result['status']})"
        log.info(f"  {result['name']}: {result['count']} articles{status_str}")
    log.info("-" * 50)
    log.info(f"Completed successfully")
    log.info(f"Total articles: {len(all_articles)}")
    if not args.dry_run:
        log.info(f"Output: {output_path}")
    log.info("=" * 50)

    sys.exit(0)


if __name__ == "__main__":
    main()
