# Platform Adapters

Resource Seeker queries multiple specialized adapters in parallel, falling back to standard HTTPS extraction (`httpx` + `trafilatura` + `BeautifulSoup`) for general web pages.

## Native Adapters

| Platform | Module | API Key Needed? | What It Extracts |
| :--- | :--- | :--- | :--- |
| **YouTube** | `app/platforms/youtube.py` | Optional (YouTube Data API v3) | Video metadata, ISO duration, views/likes, channel, and **full English transcript** via `youtube-transcript-api` |
| **GitHub** | `app/platforms/github.py` | Optional (GitHub PAT) | Repositories sorted by stars, license, last push year, topics, and full **`README.md`** |
| **Dev.to** | `app/platforms/devto.py` | No | Top tagged articles, reactions, comments, and full **`body_markdown`** |
| **Hacker News** | `app/platforms/hackernews.py` | No | High-point (`points > 30`) stories via Algolia HN API, enriched via HTTPS |
| **Reddit** | `app/platforms/reddit.py` | No | Top-voted external learning links from Reddit search JSON, enriched via HTTPS |
| **Official Docs** | `app/platforms/web_search.py` | No (DDG default) | Targeted queries for official documentation (`react.dev`, `docs.docker.com`, `developer.mozilla.org`, etc.) |
| **MOOCs & Practice** | `app/platforms/web_search.py` | No (DDG default) | Targeted queries across `freecodecamp.org`, `khanacademy.org`, `ocw.mit.edu`, `exercism.org` |
| **HTTPS Fallback** | `app/platforms/https_fallback.py` | No | Any HTTP/HTTPS URL or PDF: clean body text, word count, paywall/login detection, publication year |

> **Tip:** All 8 sources work out of the box with **zero API keys** using DuckDuckGo (`ddgs`) and public endpoints. Adding a YouTube Data API v3 key or Tavily/Serper/Brave key improves rate limits and search precision.
