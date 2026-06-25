"""
RSS/Atom feed scraper — uses feedparser for reliable structured data.

Many Nepali news sites offer RSS feeds which are more stable than HTML scraping.
If a source has an `rss_url` in config, use this scraper instead of HTML scraping.

feedparser handles both RSS 2.0 and Atom formats, and provides:
  - title, link, summary, published_date in a consistent structure
"""

import logging

import feedparser

from .base import BaseScraper, nepali_now

logger = logging.getLogger(__name__)


class RSSScraper(BaseScraper):
    """Scraper that fetches and parses RSS/Atom feeds."""

    def scrape(self) -> list[dict]:
        feed = feedparser.parse(self.url)

        if feed.bozo and not feed.entries:
            logger.warning(f"  {self.source_name}: Feed parse error — {feed.bozo_exception}")
            return []

        if not feed.entries:
            logger.warning(f"  {self.source_name}: No entries in feed")
            return []

        logger.info(f"  {self.source_name}: Found {len(feed.entries)} entries in feed")

        articles = []
        for entry in feed.entries:
            title = entry.get("title", "").strip()
            url = entry.get("link", "").strip()

            if not title or not url:
                continue

            summary = entry.get("summary", "").strip()
            if not summary:
                content = entry.get("content", [])
                if content:
                    summary = content[0].get("value", "").strip()

            published_at = None
            if entry.get("published_parsed"):
                from datetime import datetime, timedelta, timezone
                pt = entry.published_parsed
                dt = datetime(*pt[:6], tzinfo=timezone.utc)
                dt = dt.astimezone(timezone(timedelta(hours=5, minutes=45)))
                published_at = dt.isoformat(timespec="seconds")
            elif entry.get("updated_parsed"):
                from datetime import datetime, timedelta, timezone
                pt = entry.updated_parsed
                dt = datetime(*pt[:6], tzinfo=timezone.utc)
                dt = dt.astimezone(timezone(timedelta(hours=5, minutes=45)))
                published_at = dt.isoformat(timespec="seconds")

            article = {
                "title": title,
                "url": url,
                "summary": summary[:500] if summary else "",
                "source": self.source_name,
                "published_at": published_at,
                "scraped_at": nepali_now(),
            }
            articles.append(self.normalize(article))

        if self.max_articles > 0:
            articles = articles[: self.max_articles]

        return articles
