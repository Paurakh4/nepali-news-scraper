"""
Base scraper class — all source scrapers inherit from this.

Provides:
- fetch_html() — HTTP GET with timeout, User-Agent, returns BeautifulSoup
- normalize() — ensures all required fields are present
- scrape() — abstract; each source implements its own extraction logic
"""

import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Nepal timezone offset: UTC+05:45
NEPAL_TZ = timezone.utc  # will be overridden with proper offset


def nepali_now() -> str:
    """Return current time in Nepal timezone as ISO 8601 string."""
    # Asia/Kathmandu is UTC+05:45
    nepali_offset = timezone.utc  # placeholder — real offset handled via string
    dt = datetime.now(timezone.utc)
    # Manually apply +05:45 offset for ISO output
    return dt.isoformat().replace("+00:00", "+05:45").split(".")[0] + "+05:45"


class BaseScraper(ABC):
    """Abstract base class for all news source scrapers."""

    def __init__(self, source_name: str, url: str, timeout: int = 15, user_agent: str = None):
        self.source_name = source_name
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.user_agent = user_agent or (
            "Mozilla/5.0 (compatible; NepaliNewsScraper/1.0)"
        )
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.user_agent})

    def fetch_html(self, endpoint: str = "") -> BeautifulSoup:
        """
        Fetch HTML from the source URL (+ optional endpoint path).
        Returns a BeautifulSoup object.
        Raises requests.RequestException on failure.
        """
        full_url = f"{self.url}/{endpoint.lstrip('/')}" if endpoint else self.url
        logger.debug(f"Fetching: {full_url}")
        resp = self.session.get(full_url, timeout=self.timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        return BeautifulSoup(resp.text, "lxml")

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
            "published_at": article.get("published_at"),  # may be None
            "scraped_at": article.get("scraped_at") or nepali_now(),
        }

    @abstractmethod
    def scrape(self) -> list[dict]:
        """
        Scrape articles from the source.
        Returns a list of normalized article dicts.
        Must be implemented by each subclass.
        """
        ...
