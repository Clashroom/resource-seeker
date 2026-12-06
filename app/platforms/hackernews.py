from __future__ import annotations

import asyncio
import httpx

from app.platforms.base import CandidateResource
from app.platforms.https_fallback import fetch_and_enrich_https


async def search_hackernews(skill_name: str, max_results: int = 3) -> list[CandidateResource]:
    query = f"{skill_name} guide OR tutorial OR handbook OR course"
    async with httpx.AsyncClient(timeout=18.0) as client:
        resp = await client.get(
            "https://hn.algolia.com/api/v1/search",
            params={"query": query, "tags": "story", "numericFilters": "points>30", "hitsPerPage": max_results * 2},
        )
        if resp.status_code >= 400:
            return []
        hits = resp.json().get("hits", [])

    tasks = []
    for h in hits:
        url = h.get("url")
        if not url or "news.ycombinator.com" in url:
            continue
        tasks.append(
            fetch_and_enrich_https(
                url,
                title_hint=h.get("title", ""),
                platform="hackernews",
                engagement={"points": h.get("points", 0), "comments": h.get("num_comments", 0)},
            )
        )
        if len(tasks) >= max_results:
            break

    if not tasks:
        return []
    return list(await asyncio.gather(*tasks))
