from __future__ import annotations

import asyncio
import httpx

from app.platforms.base import CandidateResource
from app.platforms.https_fallback import fetch_and_enrich_https


async def search_reddit(skill_name: str, max_results: int = 3) -> list[CandidateResource]:
    headers = {"User-Agent": "ResumeRx-ResourceSeeker/1.0 (educational resource indexer)"}
    async with httpx.AsyncClient(timeout=18.0, headers=headers) as client:
        resp = await client.get(
            "https://www.reddit.com/search.json",
            params={
                "q": f'"{skill_name}" (free course OR guide OR tutorial OR documentation)',
                "sort": "top",
                "t": "all",
                "limit": max_results * 3,
            },
        )
        if resp.status_code >= 400:
            return []
        children = resp.json().get("data", {}).get("children", [])

    tasks = []
    seen: set[str] = set()
    for ch in children:
        data = ch.get("data", {})
        url = data.get("url", "")
        if not url or "reddit.com" in url or "redd.it" in url or url in seen:
            continue
        seen.add(url)
        tasks.append(
            fetch_and_enrich_https(
                url,
                title_hint=data.get("title", ""),
                platform="reddit",
                engagement={"upvotes": data.get("ups", 0), "comments": data.get("num_comments", 0)},
            )
        )
        if len(tasks) >= max_results:
            break

    if not tasks:
        return []
    return list(await asyncio.gather(*tasks))
