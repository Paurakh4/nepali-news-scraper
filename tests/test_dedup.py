"""Tests for deduplication logic in scraper.py."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scraper import deduplicate_cross_source


class TestCrossSourceDedup:
    def test_removes_duplicate_urls_across_sources(self):
        articles = [
            {"title": "A", "url": "https://example.com/1", "source": "Source1"},
            {"title": "B", "url": "https://example.com/1/", "source": "Source2"},
        ]
        result = deduplicate_cross_source(articles)
        assert len(result) == 1

    def test_removes_duplicate_titles_across_sources(self):
        articles = [
            {"title": "Same Title", "url": "https://example.com/1", "source": "Source1"},
            {"title": "Same Title!", "url": "https://example.com/2", "source": "Source2"},
        ]
        result = deduplicate_cross_source(articles)
        assert len(result) == 1

    def test_keeps_different_articles(self):
        articles = [
            {"title": "Title A", "url": "https://example.com/1", "source": "Source1"},
            {"title": "Title B", "url": "https://example.com/2", "source": "Source2"},
        ]
        result = deduplicate_cross_source(articles)
        assert len(result) == 2

    def test_empty_list(self):
        assert deduplicate_cross_source([]) == []

    def test_preserves_order(self):
        articles = [
            {"title": "First", "url": "https://example.com/1", "source": "S1"},
            {"title": "Second", "url": "https://example.com/2", "source": "S2"},
            {"title": "First", "url": "https://example.com/3", "source": "S3"},
        ]
        result = deduplicate_cross_source(articles)
        assert len(result) == 2
        assert result[0]["title"] == "First"
        assert result[1]["title"] == "Second"
