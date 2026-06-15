"""
OnlineKhabar scraper.

Expected HTML structure (homepage):
  <article class="ok-post">                    <!-- article container -->
    <a href="https://www.onlinekhabar.com/..."> <!-- link to article -->
      <h2>Headline text</h2>                   <!-- or h3 inside the link -->
    </a>
    <div class="post-meta">                     <!-- optional: date -->
      <span class="date">...</span>
    </div>
  </article>

TODO: Verify and update CSS selectors against live site.
"""

import logging
from datetime import datetime

from bs4 import Tag

from .base import BaseScraper, nepali_now

logger = logging.getLogger(__name__)


class OnlineKhabarScraper(BaseScraper):
    """Scraper for OnlineKhabar (onlinekhabar.com)."""

    # --- CSS Selectors (may need updating) ---
    ARTICLE_SELECTOR = "article.ok-post, article.post, .list-group-item"
    LINK_SELECTOR = "a"
    TITLE_SELECTOR = "h2, h3, .title a"
    DATE_SELECTOR = ".post-meta .date, .date, time, .published-date"

    def scrape(self) -> list[dict]:
        soup = self.fetch_html()
        articles = []

        containers = soup.select(self.ARTICLE_SELECTOR)
        if not containers:
            # Fallback: try finding anchor+heading combos directly
            containers = soup.select("h2 a, h3 a") or []

        for item in containers:
            try:
                if isinstance(item, Tag):
                    article = self._extract_article(item)
                    if article and article["title"]:
                        articles.append(self.normalize(article))
            except Exception as e:
                logger.debug(f"Skipping item due to error: {e}")
                continue

        return articles

    def _extract_article(self, container: Tag) -> dict | None:
        # Find link and title
        link_tag = container.select_one(self.LINK_SELECTOR) if container.select_one(self.LINK_SELECTOR) else container
        href = link_tag.get("href") if isinstance(link_tag, Tag) else None

        # If the container itself is an <a> tag, use it directly
        if container.name == "a":
            href = container.get("href")
            title_tag = container
        else:
            title_tag = container.select_one(self.TITLE_SELECTOR) or container.select_one("a")

        if not title_tag:
            return None

        title = title_tag.get_text(strip=True) if isinstance(title_tag, Tag) else str(title_tag).strip()
        href = href or (title_tag.get("href") if isinstance(title_tag, Tag) else None)

        if not title or not href:
            return None

        # Resolve relative URLs
        url = href if href.startswith("http") else f"{self.url}{href}"

        # Extract publication date if available
        published_at = None
        date_tag = container.select_one(self.DATE_SELECTOR)
        if date_tag:
            datetime_str = date_tag.get_text(strip=True)
            if datetime_str:
                published_at = self._parse_date(datetime_str)

        return {
            "title": title,
            "url": url,
            "source": self.source_name,
            "published_at": published_at,
            "scraped_at": nepali_now(),
        }

    def _parse_date(self, date_str: str) -> str | None:
        """Try to parse a date string into ISO 8601 with Nepal tz."""
        # Nepali dates may be in formats like "२०८१ चैत १५" or "2025-03-28"
        # This is a best-effort parse — may need customization per source
        try:
            # Try standard ISO-ish formats
            for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%d %B %Y", "%B %d, %Y"]:
                try:
                    dt = datetime.strptime(date_str.strip(), fmt)
                    return dt.isoformat() + "+05:45"
                except ValueError:
                    continue
        except Exception:
            pass
        return None
