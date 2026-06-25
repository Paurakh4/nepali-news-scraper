"""
Annapurna Post scraper.

Uses cloudscraper to bypass Cloudflare anti-bot protection.

HTML structure (homepage, discovered via live DOM inspection):
  Primary — div.grid__card (122 on page):
    div.card__img
      a[href="/story/XXXXX/"]
        img
    div.card__overlay
      h3.card__title
        a[href="/story/XXXXX/"]     ← title text & link

  Secondary — article.wc__hero (World Cup hero):
    h3.wc__hero-title                ← title text
    a[href="/story/XXXXX/"]          ← link

  Tertiary — article.wc__card (World Cup cards):
    div.wc__card-body                 ← title text
    a[href="/story/XXXXX/"]          ← link

  No dates are available on the homepage.
"""

import logging
import time

from bs4 import Tag

from .base import BaseScraper, nepali_now

logger = logging.getLogger(__name__)


class AnnapurnaScraper(BaseScraper):
    """Scraper for Annapurna Post (annapurnapost.com).

    Overrides fetch_html() to use cloudscraper for Cloudflare bypass.
    """

    ARTICLE_SELECTOR = "div.grid__card, article.wc__hero, article.wc__card"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._cloudscraper = None
        try:
            import cloudscraper
            self._cloudscraper = cloudscraper.create_scraper(
                browser={"browser": "chrome", "platform": "linux", "mobile": False},
                delay=0,
            )
            self._cloudscraper.headers.update({"User-Agent": self.user_agent})
        except ImportError:
            logger.warning("cloudscraper not installed; falling back to base fetch_html")

    def fetch_html(self, endpoint: str = ""):
        """
        Bypass Cloudflare protection using cloudscraper.
        Falls back to base class fetch_html if cloudscraper is unavailable.
        Retries on transient failures with exponential backoff.
        """
        if self._cloudscraper is None:
            return super().fetch_html(endpoint)

        full_url = f"{self.url}/{endpoint.lstrip('/')}" if endpoint else self.url
        last_exc = None
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.debug(f"Fetching (cloudscraper, attempt {attempt}/{self.max_retries}): {full_url}")
                resp = self._cloudscraper.get(full_url, timeout=self.timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                from bs4 import BeautifulSoup
                return BeautifulSoup(resp.text, "lxml")
            except Exception as e:
                last_exc = e
                logger.warning(f"  {self.source_name}: Attempt {attempt} failed — {e}")
                if hasattr(e, 'response') and e.response is not None and e.response.status_code < 500:
                    raise
            if attempt < self.max_retries:
                time.sleep(self.retry_delay * (2 ** (attempt - 1)))
        raise last_exc

    def scrape(self) -> list[dict]:
        soup = self.fetch_html()
        articles = []

        containers = soup.select(self.ARTICLE_SELECTOR)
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
        # --- Extract link ---
        link_tag = container.find("a", href=True)
        if not link_tag:
            return None
        href = link_tag["href"]

        # --- Extract title ---
        title = None
        # Primary: h3.card__title or h3.wc__hero-title
        title_tag = container.select_one("h3.card__title, h3.wc__hero-title")
        if title_tag:
            title = title_tag.get_text(strip=True)
        # Tertiary: div.wc__card-body
        if not title:
            body = container.select_one("div.wc__card-body")
            if body:
                title = body.get_text(strip=True)

        if not title:
            return None

        url = self._resolve_url(href)

        return {
            "title": title,
            "url": url,
            "source": self.source_name,
            "published_at": None,  # No dates on homepage
            "scraped_at": nepali_now(),
        }
