"""Tests for individual scraper classes using fixture HTML."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scrapers.onlinekhabar import OnlineKhabarScraper
from scrapers.kantipur import KantipurScraper
from scrapers.ratopati import RatopatiScraper


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def load_fixture(name):
    with open(os.path.join(FIXTURES_DIR, name), "r", encoding="utf-8") as f:
        return f.read()


class TestOnlineKhabarScraper:
    def test_extract_article(self):
        from bs4 import BeautifulSoup

        html = load_fixture("sample_homepage.html")
        soup = BeautifulSoup(html, "lxml")
        scraper = OnlineKhabarScraper(source_name="OnlineKhabar", url="https://www.onlinekhabar.com")
        articles = scraper._extract_homepage_articles(soup)
        assert len(articles) >= 2
        assert articles[0]["title"] == "First Article Title"
        assert articles[0]["url"] == "https://www.onlinekhabar.com/news/1"


class TestKantipurScraper:
    def test_inherits_generic_scraper(self):
        from scrapers.base import GenericScraper

        assert issubclass(KantipurScraper, GenericScraper)

    def test_has_selectors(self):
        assert KantipurScraper.ARTICLE_SELECTOR
        assert KantipurScraper.LINK_SELECTOR
        assert KantipurScraper.TITLE_SELECTOR


class TestRatopatiScraper:
    def test_inherits_generic_scraper(self):
        from scrapers.base import GenericScraper

        assert issubclass(RatopatiScraper, GenericScraper)

    def test_has_selectors(self):
        assert RatopatiScraper.ARTICLE_SELECTOR
        assert RatopatiScraper.LINK_SELECTOR
        assert RatopatiScraper.TITLE_SELECTOR
