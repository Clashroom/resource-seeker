from __future__ import annotations

import re
import httpx

from app.platforms.base import CandidateResource


async def search_devto(skill_name: str, max_results: int = 4) -> list[CandidateResource]:
    tag = re.sub(r"[^a-z0-9]", "", skill_name.lower())
    candidates: list[CandidateResource] = []
    async with httpx.AsyncClient(timeout=18.0) as client:
        resp = await client.get(
            "https://dev.to/api/articles",
            params={"tag": tag, "top": 365, "per_page": max_results * 2},
        )
        if resp.status_code >= 400:
            return []
        articles = resp.json()
        # Sort by reactions and reading time so substantial guides come first
        articles.sort(
            key=lambda a: (a.get("positive_reactions_count", 0) * 2 + a.get("reading_time_minutes", 0) * 10),
            reverse=True,
        )
        for art in articles[:max_results]:
            art_id = art.get("id")
            body = art.get("description", "")
            try:
                detail = await client.get(f"https://dev.to/api/articles/{art_id}")
                if detail.status_code == 200:
                    body = detail.json().get("body_markdown") or body
            except Exception:
                pass
            pub = art.get("published_at") or ""
            pub_year = int(pub[:4]) if len(pub) >= 4 and pub[:4].isdigit() else None
            candidates.append(
                CandidateResource(
                    title=art.get("title", "Dev.to Guide"),
                    url=art.get("url", ""),
                    provider=f"Dev.to ({art.get('user', {}).get('name', 'author')})",
                    platform="devto",
                    resource_type="article",
                    content_text=body[:18000],
                    word_count=len(body.split()),
                    published_year=pub_year,
                    engagement={
                        "reactions": art.get("positive_reactions_count", 0),
                        "comments": art.get("comments_count", 0),
                    },
                    is_reachable=True,
                    http_status=200,
                )
            )
    return candidates
