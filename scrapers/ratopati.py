"""
Ratopati scraper — selector-driven via GenericScraper.

Homepage structure:
  <div class="news-list">
    <div class="item">
      <a href="..."><h2>Headline</h2></a>
      <span class="date">...</span>
    </div>
  </div>
"""

from .base import GenericScraper


class RatopatiScraper(GenericScraper):
    """Scraper for Ratopati (ratopati.com)."""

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
