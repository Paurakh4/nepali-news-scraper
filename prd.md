# PRD: Nepali News Scraper Service

## Overview

Build a lightweight Python-based news scraping service that collects the latest news headlines from selected Nepali news websites and stores them in a structured JSON file for downstream processing by another service.

The scraper will run on a Linux VPS and act as a data ingestion layer only. No database is required.

---

# Objectives

### Primary Goal

Collect recent news articles from multiple Nepali news sources and make them available in a standardized JSON format.

### Secondary Goals

* Keep implementation simple and maintainable.
* Minimize infrastructure requirements.
* Support easy addition of new news sources.
* Automatically remove stale data after 24 hours.

---

# Scope

## In Scope

* Fetch latest news from configured Nepali news websites.
* Extract:

  * Headline
  * Article URL
  * Source name
  * Publication time (if available)
  * Scraped timestamp
* Store data as JSON.
* Automatic cleanup of data older than 24 hours.
* Logging of scraping activity.
* Scheduled execution via cron.

## Out of Scope

* News analysis
* AI processing
* Database storage
* User interface
* Authentication
* Search functionality
* Historical archiving

---

# Functional Requirements

## FR-1: Source Configuration

The system shall support scraping multiple news sources.

Initial targets:

* OnlineKhabar
* Setopati
* Ratopati
* Kantipur
* Annapurna Post

Sources should be configurable through code or configuration file.

---

## FR-2: News Extraction

For each source, the scraper shall extract:

```json
{
  "title": "",
  "url": "",
  "source": "",
  "published_at": "",
  "scraped_at": ""
}
```

If publication time is unavailable, the field may be null.

---

## FR-3: Data Normalization

All scraped articles shall be converted into a common structure regardless of source.

Example:

```json
{
  "title": "Government announces new policy",
  "url": "https://example.com/news/123",
  "source": "OnlineKhabar",
  "published_at": "2026-06-14T08:00:00+05:45",
  "scraped_at": "2026-06-14T08:05:00+05:45"
}
```

---

## FR-4: JSON Storage

The scraper shall generate a JSON file.

Recommended structure:

```json
{
  "scraped_at": "2026-06-14T08:05:00+05:45",
  "total_articles": 120,
  "articles": []
}
```

Output location:

```text
/data/latest_news.json
```

Each execution overwrites the previous file.

---

## FR-5: Temporary Data Retention

Data should not persist beyond 24 hours.

Two acceptable approaches:

### Option A (Preferred)

Maintain only:

```text
latest_news.json
```

Each scrape overwrites the previous data.

No cleanup required.

### Option B

Store timestamped files:

```text
news_2026-06-14_0800.json
```

Delete files older than 24 hours during each execution.

---

## FR-6: Error Handling

Failure of one source shall not stop scraping of other sources.

Example:

```text
OnlineKhabar: Success
Setopati: Success
Ratopati: Failed
Kantipur: Success
```

System continues processing remaining sources.

---

## FR-7: Logging

Store execution logs.

Example:

```text
[2026-06-14 08:00:02]
Started scraping

OnlineKhabar: 25 articles
Setopati: 20 articles

Completed successfully
Total articles: 45
```

Log file:

```text
/logs/scraper.log
```

---

# Non-Functional Requirements

## Performance

* Complete scraping within 60 seconds.
* Timeout individual requests after 15 seconds.

---

## Reliability

* Continue processing when a source fails.
* Produce valid JSON even when some sources are unavailable.

---

## Maintainability

Each source should have its own scraper function:

```python
scrape_onlinekhabar()
scrape_setopati()
scrape_ratopati()
```

This allows easy maintenance when site structures change.

---

## Resource Usage

Expected VPS requirements:

* 1 vCPU
* 512 MB RAM
* <100 MB storage

---

# Directory Structure

```text
news_scraper/
│
├── scraper.py
├── scrapers/
│   ├── onlinekhabar.py
│   ├── setopati.py
│   ├── ratopati.py
│   └── kantipur.py
│
├── data/
│   └── latest_news.json
│
├── logs/
│   └── scraper.log
│
└── requirements.txt
```

---

# Execution Flow

```text
Cron Job
    │
    ▼
Run Scraper
    │
    ▼
Fetch Sources
    │
    ▼
Normalize Articles
    │
    ▼
Generate JSON
    │
    ▼
Save latest_news.json
    │
    ▼
Cleanup Old Files (optional)
    │
    ▼
Done
```

---

# Success Criteria

* Scraper successfully collects articles from configured sources.
* Output JSON is generated on every scheduled run.
* JSON is consumable by downstream services.
* No data remains older than 24 hours.
* Source failures do not stop the overall process.
