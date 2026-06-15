#!/usr/bin/env bash
# Convenience wrapper for cron usage
set -e

cd "$(dirname "$0")"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

python3 scraper.py
