"""
Ratopati scraper.

Expected HTML structure (homepage):
  <div class="news-list">                       <!-- article list -->
    <div class="item">                          <!-- article container -->
      <a href="https://www.ratopati.com/...">
        <h2>Headline text</h2>
      </a>
      <span class="date">...</span>             <!-- optional -->
    </div>
  </div>

TODO: Verify and update CSS selectors against live site.
"""

import logging
from datetime import datetime

from bs4 import Tag

from .base import BaseScraper, nepali_now

logger = logging.getLogger(__name__)


class RatopatiScraper(BaseScraper):
    """Scraper for Ratopati (ratopati.com)."""

    # --- CSS Selectors (may need updating) ---
    ARTICLE_SELECTOR = (
        "article, "
        ".item, "
        ".news-item, "
        ".post-item, "
        ".news-card, "
        ".story-item"
    )
    LINK_SELECTOR = "a"
    TITLE_SELECTOR = "h2, h3, .title, .headline, .news-title a"
    DATE_SELECTOR = ".date, time, .published-date, .meta, .news-date"

    def scrape(self) -> list[dict]:
        soup = self.fetch_html()
        articles = []

        containers = soup.select(self.ARTICLE_SELECTOR)
        if not containers:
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
        link_tag = container.select_one(self.LINK_SELECTOR) if container.name != "a" else container
        href = link_tag.get("href") if isinstance(link_tag, Tag) else None

        if container.name == "a":
            title_tag = container
        else:
            title_tag = container.select_one(self.TITLE_SELECTOR) or container.select_one("a")

        if not title_tag:
            return None

        title = title_tag.get_text(strip=True) if isinstance(title_tag, Tag) else str(title_tag).strip()
        href = href or (title_tag.get("href") if isinstance(title_tag, Tag) else None)

        if not title or not href:
            return None

        url = href if href.startswith("http") else f"{self.url}{href}"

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
        try:
            for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%d %B %Y", "%B %d, %Y", "%d %b %Y"]:
                try:
                    dt = datetime.strptime(date_str.strip(), fmt)
                    return dt.isoformat() + "+05:45"
                except ValueError:
                    continue
        except Exception:
            pass
        return None
