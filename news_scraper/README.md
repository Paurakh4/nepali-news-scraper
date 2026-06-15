# Nepali News Scraper

Lightweight news scraping service that collects headlines from major Nepali news websites and outputs a standardized JSON file.

## Sources

| Source | URL | Articles (per run) | Status |
|--------|-----|-------------------|--------|
| OnlineKhabar | onlinekhabar.com | ~44 | ✅ |
| Setopati | setopati.com | ~10 | ✅ |
| Ratopati | ratopati.com | ~2 | ✅ |
| Kantipur | ekantipur.com | ~169 | ✅ |
| Annapurna Post | annapurnapost.com | ~1 | ⚠️ Cloudflare protection |

> **Note:** Annapurna Post uses Cloudflare anti-bot protection, which blocks standard `requests`-based scraping. For better coverage, consider using `cloudscraper` or Playwright. See [Troubleshooting](#troubleshooting).

## Setup

```bash
cd news_scraper
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python scraper.py
```

Output written to `data/latest_news.json`.

### Custom config

```bash
python scraper.py --config my_config.yaml
```

## Output Format

```json
{
  "scraped_at": "2026-06-14T08:05:00+05:45",
  "total_articles": 120,
  "articles": [
    {
      "title": "Government announces new policy",
      "url": "https://example.com/news/123",
      "source": "OnlineKhabar",
      "published_at": "2026-06-14T08:00:00+05:45",
      "scraped_at": "2026-06-14T08:05:00+05:45"
    }
  ]
}
```

## Adding a New Source

1. Create `scrapers/newsource.py` with a class extending `BaseScraper`.
2. Add an entry to `config.yaml`:

```yaml
- name: NewSource
  module: scrapers.newsource
  class: NewSourceScraper
  url: "https://www.newsource.com"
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

Then in `scrapers/annapurna.py`, replace `self.session.get(...)` usage by updating `fetch_html` in the base class or override it in `AnnapurnaScraper`.

Alternatively, use Playwright for JS-rendered pages:

```bash
pip install playwright
playwright install chromium
```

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
├── scrapers/
│   ├── __init__.py
│   ├── base.py             # Abstract base class
│   ├── onlinekhabar.py
│   ├── setopati.py
│   ├── ratopati.py
│   ├── kantipur.py
│   └── annapurna.py
├── data/
│   └── latest_news.json    # Output
└── logs/
    └── scraper.log         # Execution log
```

## Requirements

- Python 3.10+
- 1 vCPU, 512 MB RAM, <100 MB storage
