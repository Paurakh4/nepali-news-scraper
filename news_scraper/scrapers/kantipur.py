"""
Kantipur (ekantipur.com) scraper — selector-driven via GenericScraper.

Homepage structure:
  <article class="normal">
    <a href="..."><h2 class="title">Headline</h2></a>
    <div class="post-meta"><span class="date">...</span></div>
  </article>
"""

from .base import GenericScraper


class KantipurScraper(GenericScraper):
    """Scraper for Kantipur (ekantipur.com)."""

    ARTICLE_SELECTOR = (
        "article, "
        ".article-item, "
        ".news-item, "
        ".post-item, "
        ".category-article, "
        ".featured-article, "
        ".list-item"
    )
    LINK_SELECTOR = "a"
    TITLE_SELECTOR = "h2, h3, .title, .headline, .article-title a"
    DATE_SELECTOR = ".date, time, .published-date, .meta-date, .post-meta .date"
