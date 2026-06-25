"""
OnlineKhabar scraper — selector-driven via GenericScraper.

Homepage structure:
  <article class="ok-post">
    <a href="...">
      <h2>Headline</h2>
    </a>
    <div class="post-meta"><span class="date">...</span></div>
  </article>
"""

from .base import GenericScraper


class OnlineKhabarScraper(GenericScraper):
    """Scraper for OnlineKhabar (onlinekhabar.com)."""

    ARTICLE_SELECTOR = "article.ok-post, article.post, .list-group-item"
    LINK_SELECTOR = "a"
    TITLE_SELECTOR = "h2, h3, .title a"
    DATE_SELECTOR = ".post-meta .date, .date, time, .published-date"
