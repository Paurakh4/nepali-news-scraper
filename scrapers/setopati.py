"""
Setopati scraper — single-source mode with article-level summary extraction.

Pipeline:
  1. Scrape homepage → extract article URLs with titles
  2. For each article, fetch the individual page to extract:
     - Summary: first paragraphs from div.editor-box (or meta description fallback)
     - Published date: from .published-date (Nepali BS format, stored as-is)
  3. Adds delay between article page fetches (configurable via delay_between_articles)

Homepage structure:
  div.breaking-news-item > a > span.main-title       (breaking news)
  div.items.featured-item  > a > span.main-title      (featured)
  div.extra-news-item div.items.media > a > span.main-title  (list items)

Article page structure:
  <h1 class="news-big-title">Title</h1>
  div.editor-box > p[...]                             (body paragraphs)
  .published-date                                     (Nepali BS date)
  <meta name="description">                           (fallback summary)
"""

import logging
import time
import re

from bs4 import Tag

from .base import BaseScraper, nepali_now

logger = logging.getLogger(__name__)


class SetopatiScraper(BaseScraper):
    """Scraper for Setopati (setopati.com).

    Scrapes homepage for article links, then fetches each article page
    to extract a detailed summary and publication date.
    """

    # Homepage selectors
    ARTICLE_SELECTOR = (
        "div.breaking-news-item, "
        "div.items.featured-item, "
        "div.extra-news-item div.items.media"
    )
    LINK_SELECTOR = "a"
    TITLE_SELECTOR = "span.main-title"

    # Article-page selectors
    ARTICLE_TITLE_SELECTOR = "h1.news-big-title"
    ARTICLE_BODY_SELECTOR = "div.editor-box"
    ARTICLE_DATE_SELECTOR = "span.pub-date"
    SUMMARY_PARAGRAPH_SELECTOR = "p"

    # Delay between individual article page fetches (seconds)
    ARTICLE_DELAY = 1.5

    def scrape(self) -> list[dict]:
        soup = self.fetch_html()
        articles = []

        # Step 1: Extract article references from homepage
        raw_articles = self._extract_homepage_articles(soup)
        if not raw_articles:
            logger.warning("No articles found on homepage")
            return []

        logger.info(f"Found {len(raw_articles)} articles on homepage")
        articles = self._enrich_articles(raw_articles)
        return articles

    def _extract_homepage_articles(self, soup) -> list[dict]:
        """Extract (title, url) pairs from the homepage."""
        containers = soup.select(self.ARTICLE_SELECTOR)
        if not containers:
            containers = soup.select("h2 a, h3 a") or []

        raw = []
        seen_urls = set()
        for item in containers:
            try:
                if not isinstance(item, Tag):
                    continue

                link_tag = (
                    item.select_one(self.LINK_SELECTOR)
                    if item.name != "a"
                    else item
                )
                href = link_tag.get("href") if isinstance(link_tag, Tag) else None

                if item.name == "a":
                    title_tag = item
                else:
                    title_tag = (
                        item.select_one(self.TITLE_SELECTOR)
                        or item.select_one("a")
                    )

                if not title_tag:
                    continue

                title = (
                    title_tag.get_text(strip=True)
                    if isinstance(title_tag, Tag)
                    else str(title_tag).strip()
                )
                href = href or (
                    title_tag.get("href") if isinstance(title_tag, Tag) else None
                )

                if not title or not href:
                    continue

                url = self._resolve_url(href)

                # Deduplicate by URL
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                raw.append({"title": title, "url": url})
            except Exception as e:
                logger.debug(f"Skipping homepage item: {e}")
                continue

        return raw

    def _enrich_articles(self, raw_articles: list[dict]) -> list[dict]:
        """Fetch each article page to extract summary, published date, and verified title."""
        enriched = []
        total = len(raw_articles)

        for i, raw in enumerate(raw_articles):
            try:
                logger.info(
                    f"  Fetching article {i + 1}/{total}: "
                    f"{raw['title'][:50]}..."
                )
                details = self._fetch_article_page(raw["url"])
                if details:
                    article = {
                        "title": details.get("title") or raw["title"],
                        "summary": details.get("summary", ""),
                        "url": raw["url"],
                        "source": self.source_name,
                        "published_at": details.get("published_at"),
                        "scraped_at": nepali_now(),
                    }
                    enriched.append(self.normalize(article))
                else:
                    # Fallback: use homepage data without summary
                    article = {
                        "title": raw["title"],
                        "summary": "",
                        "url": raw["url"],
                        "source": self.source_name,
                        "published_at": None,
                        "scraped_at": nepali_now(),
                    }
                    enriched.append(self.normalize(article))

                # Polite delay between article fetches
                if i < total - 1:
                    time.sleep(self.ARTICLE_DELAY)

            except Exception as e:
                logger.debug(f"Failed to enrich article {raw['url']}: {e}")
                enriched.append(self.normalize({
                    "title": raw["title"],
                    "summary": "",
                    "url": raw["url"],
                    "source": self.source_name,
                    "published_at": None,
                    "scraped_at": nepali_now(),
                }))

        return enriched

    def _fetch_article_page(self, url: str) -> dict | None:
        """Fetch an individual article page and extract title, summary, and date."""
        try:
            soup = self.fetch_html(endpoint=url.removeprefix(self.url))
        except Exception:
            # Try absolute URL directly
            try:
                resp = self.session.get(url, timeout=self.timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "lxml")
            except Exception as e:
                logger.debug(f"Could not fetch article page {url}: {e}")
                return None

        result = {}

        # --- Extract title ---
        title_tag = soup.select_one(self.ARTICLE_TITLE_SELECTOR)
        if title_tag:
            result["title"] = title_tag.get_text(strip=True)

        # --- Extract summary (from body paragraphs) ---
        body = soup.select_one(self.ARTICLE_BODY_SELECTOR)
        if body:
            paragraphs = body.find_all(self.SUMMARY_PARAGRAPH_SELECTOR)
            summary_parts = []
            for p in paragraphs:
                text = p.get_text(strip=True)
                if text:
                    summary_parts.append(text)
                # Stop once we have enough content (~500 chars)
                if len(" ".join(summary_parts)) >= 500:
                    break
            if summary_parts:
                result["summary"] = " ".join(summary_parts)[:500]
            else:
                # Fallback: use whole body text (truncated)
                body_text = body.get_text(strip=True)
                if body_text:
                    result["summary"] = body_text[:500]

        # --- Fallback: meta description ---
        if not result.get("summary"):
            meta = soup.find("meta", attrs={"name": "description"})
            if meta and meta.get("content"):
                result["summary"] = meta["content"].strip()

        # --- Extract published date ---
        date_tag = soup.select_one(self.ARTICLE_DATE_SELECTOR)
        if date_tag:
            raw_date = date_tag.get_text(strip=True)
            if raw_date:
                # Remove prefix like "प्रकाशित मिति:"
                clean_date = re.sub(
                    r"^प्रकाशित मिति\s*:\s*", "", raw_date
                ).strip()
                # Normalize whitespace (get_text with strip removes some but not all)
                clean_date = re.sub(r"\s+", " ", clean_date)
                # Validate: must contain Nepali digits (०-९) or Nepali month names
                # Reject if it's just hashtags/English text
                has_nepali = bool(re.search(r"[\u0966-\u096F]", clean_date)) or \
                             any(m in clean_date for m in [
                                 "बैशाख", "जेठ", "असार", "श्रावण", "भदौ",
                                 "आश्विन", "कार्तिक", "मंसिर", "पुष",
                                 "माघ", "फाल्गुन", "चैत्र"
                             ])
                if has_nepali:
                    result["published_at"] = clean_date

        return result
