"""
Base scraper classes — all source scrapers inherit from these.

Provides:
- nepali_now() — current time in Nepal timezone (UTC+05:45) as ISO 8601
- BaseScraper — abstract base with fetch_html() (with retry), normalize(), dedup helpers
- GenericScraper — concrete scraper driven by CSS selectors (covers most sources)
"""

import logging
import re
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, urlunparse

import requests
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

NEPAL_TZ = timezone(timedelta(hours=5, minutes=45))


def nepali_now() -> str:
    """Return current time in Nepal timezone (UTC+05:45) as ISO 8601 string."""
    dt = datetime.now(NEPAL_TZ)
    return dt.isoformat(timespec="seconds")


def normalize_url(url: str) -> str:
    """Normalize a URL for deduplication: lowercase scheme+host, strip trailing slash, remove fragment."""
    if not url:
        return ""
    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    netloc = (parsed.netloc or "").lower()
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((scheme, netloc, path, parsed.params, parsed.query, ""))


def normalize_title(title: str) -> str:
    """Normalize a title for deduplication: lowercase, strip whitespace and punctuation."""
    if not title:
        return ""
    return re.sub(r"[^\w\s]", "", title.lower().strip()).replace(" ", "")


class BaseScraper(ABC):
    """Abstract base class for all news source scrapers."""

    def __init__(
        self,
        source_name: str,
        url: str,
        timeout: int = 15,
        user_agent: str = None,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        max_articles: int = 0,
    ):
        self.source_name = source_name
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.user_agent = user_agent or (
            "Mozilla/5.0 (compatible; NepaliNewsScraper/1.0)"
        )
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.max_articles = max_articles
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.user_agent})

    def fetch_html(self, endpoint: str = "") -> BeautifulSoup:
        """
        Fetch HTML from the source URL (+ optional endpoint path).
        Retries on transient failures with exponential backoff.
        Returns a BeautifulSoup object.
        Raises requests.RequestException on failure after all retries.
        """
        full_url = f"{self.url}/{endpoint.lstrip('/')}" if endpoint else self.url
        last_exc = None
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.debug(f"Fetching (attempt {attempt}/{self.max_retries}): {full_url}")
                resp = self.session.get(full_url, timeout=self.timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                return BeautifulSoup(resp.text, "lxml")
            except (requests.ConnectionError, requests.Timeout) as e:
                last_exc = e
                logger.warning(f"  {self.source_name}: Attempt {attempt} failed — {e}")
            except requests.HTTPError as e:
                last_exc = e
                if e.response is not None and e.response.status_code < 500:
                    raise
                logger.warning(f"  {self.source_name}: Attempt {attempt} failed — {e}")
            if attempt < self.max_retries:
                backoff = self.retry_delay * (2 ** (attempt - 1))
                time.sleep(backoff)
        raise last_exc

    def normalize(self, article: dict) -> dict:
        """
        Ensure an article dict has all required fields with sensible defaults.
        Expected keys: title, summary, url, source, published_at, scraped_at
        """
        return {
            "title": (article.get("title") or "").strip(),
            "summary": (article.get("summary") or "").strip(),
            "url": (article.get("url") or "").strip(),
            "source": article.get("source") or self.source_name,
            "published_at": article.get("published_at"),
            "scraped_at": article.get("scraped_at") or nepali_now(),
        }

    def _resolve_url(self, href: str) -> str:
        """Resolve a potentially relative URL against the source's base URL."""
        if not href:
            return ""
        if href.startswith("http"):
            return href
        if href.startswith("/"):
            return f"{self.url}{href}"
        return f"{self.url}/{href}"

    @staticmethod
    def deduplicate(articles: list[dict]) -> list[dict]:
        """Deduplicate articles by normalized URL and normalized title."""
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

    @abstractmethod
    def scrape(self) -> list[dict]:
        """Scrape articles from the source. Returns a list of normalized article dicts."""
        ...


class GenericScraper(BaseScraper):
    """Concrete scraper driven by CSS selectors — covers most standard news sites."""

    ARTICLE_SELECTOR = "article, .article-item, .news-item, .post-item"
    LINK_SELECTOR = "a"
    TITLE_SELECTOR = "h2, h3, .title, .headline"
    DATE_SELECTOR = ".date, time, .published-date, .meta-date"
    SUMMARY_SELECTOR = ".summary, .excerpt, .description"

    # Set to True to enable per-article page fetching for summary extraction
    ENRICH_ARTICLES = False
    ARTICLE_DELAY = 1.5
    ARTICLE_BODY_SELECTOR = "div.article-body, div.content, div.post-content, article"
    ARTICLE_TITLE_SELECTOR = "h1"
    ARTICLE_DATE_SELECTOR = ""
    SUMMARY_PARAGRAPH_SELECTOR = "p"
    SUMMARY_MAX_CHARS = 500

    def scrape(self) -> list[dict]:
        soup = self.fetch_html()
        raw_articles = self._extract_homepage_articles(soup)
        if not raw_articles:
            logger.warning(f"  {self.source_name}: No articles found on homepage")
            return []

        logger.info(f"  {self.source_name}: Found {len(raw_articles)} articles on homepage")

        if self.ENRICH_ARTICLES:
            articles = self._enrich_articles(raw_articles)
        else:
            articles = [self.normalize(a) for a in raw_articles]

        if self.max_articles > 0:
            articles = articles[: self.max_articles]

        return articles

    def _extract_homepage_articles(self, soup) -> list[dict]:
        """Extract (title, url, published_at, summary) from homepage containers."""
        containers = soup.select(self.ARTICLE_SELECTOR)
        if not containers:
            containers = soup.select("h2 a, h3 a") or []

        raw = []
        for item in containers:
            try:
                if not isinstance(item, Tag):
                    continue
                article = self._extract_article(item)
                if article and article.get("title"):
                    raw.append(article)
            except Exception as e:
                logger.debug(f"  {self.source_name}: Skipping homepage item — {e}")
                continue
        return raw

    def _extract_article(self, container: Tag) -> dict | None:
        """Extract a single article dict from a homepage container element."""
        link_tag = container if container.name == "a" else container.select_one(self.LINK_SELECTOR)
        href = link_tag.get("href") if isinstance(link_tag, Tag) else None

        if container.name == "a":
            title_tag = container
        else:
            title_tag = container.select_one(self.TITLE_SELECTOR) or link_tag

        if not title_tag:
            return None

        title = title_tag.get_text(strip=True) if isinstance(title_tag, Tag) else str(title_tag).strip()
        href = href or (title_tag.get("href") if isinstance(title_tag, Tag) else None)

        if not title or not href:
            return None

        url = self._resolve_url(href)

        published_at = None
        if self.DATE_SELECTOR:
            date_tag = container.select_one(self.DATE_SELECTOR)
            if date_tag:
                datetime_str = date_tag.get_text(strip=True)
                if datetime_str:
                    published_at = self._parse_date(datetime_str)

        summary = ""
        if self.SUMMARY_SELECTOR:
            summary_tag = container.select_one(self.SUMMARY_SELECTOR)
            if summary_tag:
                summary = summary_tag.get_text(strip=True)[: self.SUMMARY_MAX_CHARS]

        return {
            "title": title,
            "url": url,
            "summary": summary,
            "source": self.source_name,
            "published_at": published_at,
            "scraped_at": nepali_now(),
        }

    def _enrich_articles(self, raw_articles: list[dict]) -> list[dict]:
        """Fetch each article page to extract summary and published date."""
        enriched = []
        total = len(raw_articles)
        for i, raw in enumerate(raw_articles):
            try:
                logger.info(f"  {self.source_name}: Fetching article {i + 1}/{total}: {raw['title'][:50]}...")
                details = self._fetch_article_page(raw["url"])
                article = {
                    "title": (details or {}).get("title") or raw["title"],
                    "summary": (details or {}).get("summary", "") or raw.get("summary", ""),
                    "url": raw["url"],
                    "source": self.source_name,
                    "published_at": (details or {}).get("published_at") or raw.get("published_at"),
                    "scraped_at": nepali_now(),
                }
                enriched.append(self.normalize(article))
                if i < total - 1:
                    time.sleep(self.ARTICLE_DELAY)
            except Exception as e:
                logger.debug(f"  {self.source_name}: Failed to enrich article {raw['url']} — {e}")
                enriched.append(self.normalize(raw))
        return enriched

    def _fetch_article_page(self, url: str) -> dict | None:
        """Fetch an individual article page and extract title, summary, and date."""
        try:
            endpoint = url.removeprefix(self.url)
            soup = self.fetch_html(endpoint=endpoint)
        except Exception:
            try:
                resp = self.session.get(url, timeout=self.timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                soup = BeautifulSoup(resp.text, "lxml")
            except Exception as e:
                logger.debug(f"  {self.source_name}: Could not fetch article page {url} — {e}")
                return None

        result = {}

        title_tag = soup.select_one(self.ARTICLE_TITLE_SELECTOR)
        if title_tag:
            result["title"] = title_tag.get_text(strip=True)

        body = soup.select_one(self.ARTICLE_BODY_SELECTOR)
        if body:
            paragraphs = body.find_all(self.SUMMARY_PARAGRAPH_SELECTOR)
            summary_parts = []
            for p in paragraphs:
                text = p.get_text(strip=True)
                if text:
                    summary_parts.append(text)
                if len(" ".join(summary_parts)) >= self.SUMMARY_MAX_CHARS:
                    break
            if summary_parts:
                result["summary"] = " ".join(summary_parts)[: self.SUMMARY_MAX_CHARS]
            else:
                body_text = body.get_text(strip=True)
                if body_text:
                    result["summary"] = body_text[: self.SUMMARY_MAX_CHARS]

        if not result.get("summary"):
            meta = soup.find("meta", attrs={"name": "description"})
            if meta and meta.get("content"):
                result["summary"] = meta["content"].strip()[: self.SUMMARY_MAX_CHARS]

        if self.ARTICLE_DATE_SELECTOR:
            date_tag = soup.select_one(self.ARTICLE_DATE_SELECTOR)
            if date_tag:
                raw_date = date_tag.get_text(strip=True)
                if raw_date:
                    parsed = self._parse_date(raw_date)
                    if parsed:
                        result["published_at"] = parsed

        return result

    def _parse_date(self, date_str: str) -> str | None:
        """Try to parse a date string into ISO 8601 with Nepal timezone."""
        try:
            for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%d %B %Y", "%B %d, %Y", "%d %b %Y"]:
                try:
                    dt = datetime.strptime(date_str.strip(), fmt)
                    return dt.replace(tzinfo=NEPAL_TZ).isoformat(timespec="seconds")
                except ValueError:
                    continue
        except Exception:
            pass
        return None
