"""Tests for config loading and validation."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scraper import load_config


class TestLoadConfig:
    def test_loads_valid_config(self):
        config_path = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
        config = load_config(config_path)
        assert "sources" in config
        assert len(config["sources"]) > 0
        assert "settings" in config

    def test_config_has_all_sources(self):
        config_path = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
        config = load_config(config_path)
        source_names = [s["name"] for s in config["sources"]]
        assert "Setopati" in source_names
        assert "OnlineKhabar" in source_names
        assert "Kantipur" in source_names
        assert "Ratopati" in source_names
        assert "Annapurna Post" in source_names

    def test_config_sources_have_required_fields(self):
        config_path = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
        config = load_config(config_path)
        for source in config["sources"]:
            assert "module" in source
            assert "class" in source
            assert "url" in source
            assert "name" in source

    def test_config_settings(self):
        config_path = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
        config = load_config(config_path)
        settings = config["settings"]
        assert "timeout" in settings
        assert "output_file" in settings
        assert "max_workers" in settings
