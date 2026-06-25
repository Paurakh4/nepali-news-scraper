# Nepali News Scraper

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Status](https://img.shields.io/badge/Status-Active-brightgreen.svg)

> **⚠️ Disclaimer:** This is an unofficial, community-driven project. It is **not affiliated with, endorsed by, or sponsored by** any of the scraped news publishers. See the [full disclaimer](#disclaimer) below.

Lightweight news scraping service that collects headlines from major Nepali news websites and outputs a standardized JSON file. Supports concurrent scraping, retry logic, cross-source deduplication, historical archiving, RSS feeds, and a built-in web UI.

## Sources

| Source | URL | Articles (per run) | Status |
|--------|-----|-------------------|--------|
| OnlineKhabar | onlinekhabar.com | ~44 | ✅ |
| Setopati | setopati.com | ~10 | ✅ |
| Ratopati | ratopati.com | ~2 | ✅ |
| Kantipur | ekantipur.com | ~169 | ✅ |
| Annapurna Post | annapurnapost.com | ~1 | ⚠️ Cloudflare protection |

> **Note:** Annapurna Post uses Cloudflare anti-bot protection, which blocks standard `requests`-based scraping. The scraper uses `cloudscraper` to bypass this. See [Troubleshooting](#troubleshooting).

## Setup

```bash
cd news_scraper
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python scraper.py                              # normal run
python scraper.py --source Setopati             # only specific source(s)
python scraper.py --verbose                     # debug logging
python scraper.py --no-history                  # skip history archive
python scraper.py --dry-run                     # scrape but don't write
python scraper.py --output custom.json          # custom output path
python scraper.py --config custom_config.yaml   # custom config
```

Output written to `data/latest_news.json`. Historical archives saved to `data/history/`.

### Running Tests

```bash
python -m pytest tests/ -v
```

## Features

- **Concurrent scraping** — Multiple sources scraped in parallel (configurable `max_workers`)
- **Retry with backoff** — Failed requests retried with exponential backoff
- **Cross-source deduplication** — Duplicate articles removed by URL and title
- **Historical archive** — Each run archived to `data/history/` with automatic pruning
- **RSS feed support** — Use `RSSScraper` for sources that provide RSS/Atom feeds
- **Summary extraction** — Setopati fetches article pages for detailed summaries
- **Web UI** — Built-in `index.html` with search, source filters, and dark mode

## Output Format

```json
{
  "scraped_at": "2026-06-14T08:05:00+05:45",
  "total_articles": 120,
  "sources": [
    {"name": "Setopati", "count": 10, "status": "ok"}
  ],
  "articles": [
    {
      "title": "Government announces new policy",
      "summary": "The government has announced...",
      "url": "https://example.com/news/123",
      "source": "OnlineKhabar",
      "published_at": "2026-06-14T08:00:00+05:45",
      "scraped_at": "2026-06-14T08:05:00+05:45"
    }
  ]
}
```

## Adding a New Source

### HTML scraping

1. Create `scrapers/newsource.py` with a class extending `GenericScraper`:

```python
from .base import GenericScraper

class NewSourceScraper(GenericScraper):
    ARTICLE_SELECTOR = "article.news-item"
    TITLE_SELECTOR = "h2, h3"
    DATE_SELECTOR = ".date, time"
```

2. Add an entry to `config.yaml`:

```yaml
- name: NewSource
  module: scrapers.newsource
  class: NewSourceScraper
  url: "https://www.newsource.com"
  enabled: true
```

### RSS feed

If the source provides an RSS feed, use `RSSScraper` instead:

```yaml
- name: NewSource
  module: scrapers.rss
  class: RSSScraper
  url: "https://www.newsource.com/rss"
  enabled: true
```

## Cron Setup

Run every 30 minutes:

```cron
*/30 * * * * cd /path/to/news_scraper && /usr/bin/python3 scraper.py >> /dev/null 2>&1
```

Or use the wrapper script:

```cron
*/30 * * * * /path/to/news_scraper/run.sh
```

## Troubleshooting

### Annapurna Post blocked by Cloudflare

If Annapurna Post returns 0 articles or a block page, install `cloudscraper`:

```bash
pip install cloudscraper
```

The scraper already uses `cloudscraper` automatically when available.

### Low article count for a source

Each source's CSS selectors may need periodic updates when the website changes its HTML structure. Use the following command to discover current selectors:

```bash
python3 -c "
import requests
from bs4 import BeautifulSoup
r = requests.get('https://example.com', timeout=15)
soup = BeautifulSoup(r.text, 'lxml')
for tag in soup.find_all(['article', 'h2', 'h3']):
    print(f'{tag.name}.{\".\".join(tag.get(\"class\", []))}: {tag.get_text(strip=True)[:60]}')
"
```

Then update the `ARTICLE_SELECTOR` and `TITLE_SELECTOR` in the corresponding scraper file.

## Structure

```
news_scraper/
├── scraper.py              # Main entry point
├── config.yaml             # Source configuration
├── requirements.txt        # Python dependencies
├── run.sh                  # Convenience wrapper
├── index.html              # Web UI
├── scrapers/
│   ├── __init__.py
│   ├── base.py             # BaseScraper + GenericScraper
│   ├── rss.py              # RSS/Atom feed scraper
│   ├── onlinekhabar.py     # Selector-only (GenericScraper)
│   ├── setopati.py         # Custom: article-level enrichment
│   ├── kantipur.py         # Selector-only (GenericScraper)
│   ├── ratopati.py         # Selector-only (GenericScraper)
│   └── annapurna.py        # Custom: cloudscraper bypass
├── tests/
│   ├── test_base.py        # Timezone, normalize, dedup, GenericScraper
│   ├── test_dedup.py       # Cross-source deduplication
│   ├── test_config.py      # Config loading and validation
│   ├── test_scrapers.py    # Scraper class tests
│   └── fixtures/           # Sample HTML for offline tests
├── data/
│   ├── latest_news.json    # Current output
│   └── history/            # Timestamped archives
└── logs/
    └── scraper.log         # Execution log
```

## Requirements

- Python 3.10+
- 1 vCPU, 512 MB RAM, <100 MB storage

## Disclaimer

> **This project is for educational and informational purposes only.**

This is an **unofficial, open-source, community-driven project**. It is not affiliated with, endorsed by, sponsored by, or officially connected to any of the news publishers whose websites are scraped. All trademarks, logos, and content belong to their respective owners.

- **No affiliation** — The scrapers in this project collect publicly available headlines from Nepali news websites. The project and its contributors have no relationship with the respective publishers.
- **Respect `robots.txt`** — Always check a website's `robots.txt` before scraping. If a site disallows scraping, do not scrape it.
- **Be polite** — The scraper includes configurable delays and retry backoff to avoid overloading target servers. Do not remove these safeguards.
- **No redistribution** — Scraped content belongs to the respective publishers. Do not republish or redistribute articles without permission from the original sources.
- **Use responsibly** — The authors and contributors are not responsible for any misuse of this tool. Users are solely responsible for ensuring compliance with the terms of service of each news website and applicable laws.
- **Rate limiting** — If you run this frequently, consider reaching out to the publishers for API access instead.
- **No warranty** — This software is provided "as is" without warranty of any kind, express or implied. See the [MIT License](LICENSE) for details.

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

> Note: The MIT License applies to the **source code** of this project only. It does **not** grant any rights to the scraped content, which remains the property of the respective publishers.
