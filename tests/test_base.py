"""Tests for base.py — nepali_now, normalize_url, normalize_title, deduplicate, GenericScraper."""

import os
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scrapers.base import (
    NEPAL_TZ,
    BaseScraper,
    GenericScraper,
    nepali_now,
    normalize_title,
    normalize_url,
)


class TestNepaliNow:
    def test_returns_iso_format(self):
        result = nepali_now()
        assert "+05:45" in result

    def test_returns_valid_datetime(self):
        result = nepali_now()
        dt = datetime.fromisoformat(result)
        assert dt.tzinfo is not None

    def test_nepal_timezone_offset(self):
        assert NEPAL_TZ == timezone(timedelta(hours=5, minutes=45))


class TestNormalizeUrl:
    def test_strips_trailing_slash(self):
        assert normalize_url("https://example.com/") == "https://example.com/"

    def test_lowercases_scheme_and_host(self):
        assert normalize_url("HTTPS://Example.COM/path") == "https://example.com/path"

    def test_removes_fragment(self):
        assert normalize_url("https://example.com/page#section") == "https://example.com/page"

    def test_empty_string(self):
        assert normalize_url("") == ""

    def test_preserves_query(self):
        assert normalize_url("https://example.com/page?id=1") == "https://example.com/page?id=1"


class TestNormalizeTitle:
    def test_lowercases(self):
        assert normalize_title("Hello World") == "helloworld"

    def test_strips_punctuation(self):
        assert normalize_title("Hello, World!") == "helloworld"

    def test_empty_string(self):
        assert normalize_title("") == ""


class TestDeduplicate:
    def test_dedup_by_url(self):
        articles = [
            {"title": "A", "url": "https://example.com/1"},
            {"title": "B", "url": "https://example.com/1/"},
        ]
        result = BaseScraper.deduplicate(articles)
        assert len(result) == 1

    def test_dedup_by_title(self):
        articles = [
            {"title": "Same Title", "url": "https://example.com/1"},
            {"title": "Same Title!", "url": "https://example.com/2"},
        ]
        result = BaseScraper.deduplicate(articles)
        assert len(result) == 1

    def test_no_dedup_for_different_articles(self):
        articles = [
            {"title": "Title A", "url": "https://example.com/1"},
            {"title": "Title B", "url": "https://example.com/2"},
        ]
        result = BaseScraper.deduplicate(articles)
        assert len(result) == 2

    def test_empty_list(self):
        assert BaseScraper.deduplicate([]) == []


class TestGenericScraper:
    def test_extract_article_from_tag(self):
        from bs4 import BeautifulSoup

        html = '<article class="ok-post"><a href="/news/1"><h2>Test Title</h2></a></article>'
        soup = BeautifulSoup(html, "lxml")
        scraper = GenericScraper(source_name="Test", url="https://example.com")
        article = scraper._extract_article(soup.select_one("article"))
        assert article is not None
        assert article["title"] == "Test Title"
        assert article["url"] == "https://example.com/news/1"

    def test_resolve_url_absolute(self):
        scraper = GenericScraper(source_name="Test", url="https://example.com")
        assert scraper._resolve_url("https://other.com/page") == "https://other.com/page"

    def test_resolve_url_relative(self):
        scraper = GenericScraper(source_name="Test", url="https://example.com")
        assert scraper._resolve_url("/news/1") == "https://example.com/news/1"

    def test_normalize_fields(self):
        scraper = GenericScraper(source_name="Test", url="https://example.com")
        result = scraper.normalize({"title": "  Hello  ", "url": "  https://example.com  "})
        assert result["title"] == "Hello"
        assert result["url"] == "https://example.com"
        assert result["source"] == "Test"
        assert result["summary"] == ""
