#!/usr/bin/env python3
"""
Nepali News Scraper — Main Entry Point

Loads configuration, runs all enabled source scrapers,
and writes the consolidated output to data/latest_news.json.

Usage:
    python scraper.py              # normal run
    python scraper.py --config custom_config.yaml   # custom config
"""

import argparse
import importlib
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml


def setup_logging(log_path: str) -> None:
    """Configure logging to both console and log file."""
    log_dir = Path(log_path).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # File handler
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    root_logger.addHandler(fh)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(ch)


def load_config(config_path: str) -> dict:
    """Load and validate YAML configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not config.get("sources"):
        raise ValueError("No sources defined in configuration")

    return config


def nepali_now() -> str:
    """Return current time in Nepal timezone (+05:45) as ISO 8601 string."""
    dt = datetime.now(timezone.utc)
    return dt.isoformat().replace("+00:00", "+05:45").split(".")[0] + "+05:45"


def run_source(source_cfg: dict, settings: dict) -> list[dict]:
    """
    Dynamically import a scraper module, instantiate, and run it.
    Returns list of articles (may be empty on failure).
    """
    module_path = source_cfg["module"]
    class_name = source_cfg["class"]
    source_name = source_cfg["name"]
    url = source_cfg["url"]
    timeout = settings.get("timeout", 15)
    user_agent = settings.get("user_agent")

    try:
        module = importlib.import_module(module_path)
        scraper_class = getattr(module, class_name)
        scraper = scraper_class(
            source_name=source_name,
            url=url,
            timeout=timeout,
            user_agent=user_agent,
        )
        articles = scraper.scrape()
        return articles
    except Exception as e:
        logging.getLogger(__name__).error(f"  {source_name}: Failed — {e}")
        return []


def main():
    parser = argparse.ArgumentParser(description="Nepali News Scraper")
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to configuration file (default: config.yaml)",
    )
    args = parser.parse_args()

    # Resolve project root (directory containing this script)
    project_root = Path(__file__).resolve().parent

    # Load config
    config_path = project_root / args.config
    config = load_config(str(config_path))
    settings = config.get("settings", {})

    # Setup logging
    log_path = project_root / settings.get("log_file", "logs/scraper.log")
    setup_logging(str(log_path))

    log = logging.getLogger(__name__)
    log.info("=" * 50)
    log.info("Started scraping")
    log.info("=" * 50)

    all_articles: list[dict] = []
    source_results: list[str] = []
    delay = settings.get("delay_between_sources", 2)

    for source_cfg in config["sources"]:
        if not source_cfg.get("enabled", True):
            log.info(f"  {source_cfg['name']}: Skipped (disabled)")
            continue

        log.info(f"  --- {source_cfg['name']} ---")
        articles = run_source(source_cfg, settings)
        all_articles.extend(articles)
        source_results.append(f"  {source_cfg['name']}: {len(articles)} articles")
        log.info(f"  {source_cfg['name']}: {len(articles)} articles")

        # Polite delay between sources
        if delay > 0 and source_cfg != config["sources"][-1]:
            time.sleep(delay)

    # Build output
    scraped_at = nepali_now()
    output = {
        "scraped_at": scraped_at,
        "total_articles": len(all_articles),
        "articles": all_articles,
    }

    # Write output
    output_path = project_root / settings.get("output_file", "data/latest_news.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    # Summary log
    log.info("")
    log.info("-" * 50)
    for result in source_results:
        log.info(result)
    log.info("-" * 50)
    log.info(f"Completed successfully")
    log.info(f"Total articles: {len(all_articles)}")
    log.info(f"Output: {output_path}")
    log.info("=" * 50)

    # Exit with 0 even if some sources failed (FR-6: partial success is OK)
    sys.exit(0)


if __name__ == "__main__":
    main()
