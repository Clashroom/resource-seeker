from __future__ import annotations

import asyncio
from typing import Any

import httpx
from ddgs import DDGS

from app.models import SearchAPIKeys
from app.platforms.base import CandidateResource
from app.platforms.https_fallback import fetch_and_enrich_https


async def _ddg_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    def _run() -> list[dict[str, Any]]:
        with DDGS() as ddgs:
            return list(ddgs.text(query, max_results=max_results))

    try:
        rows = await asyncio.to_thread(_run)
        return [{"title": r.get("title", ""), "url": r.get("href") or r.get("url") or ""} for r in rows]
    except Exception:
        return []


async def _tavily_search(query: str, api_key: str, max_results: int = 5) -> list[dict[str, str]]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.tavily.com/search",
            json={"api_key": api_key, "query": query, "max_results": max_results},
        )
        resp.raise_for_status()
        return [{"title": r.get("title", ""), "url": r.get("url", "")} for r in resp.json().get("results", [])]


async def _serper_search(query: str, api_key: str, max_results: int = 5) -> list[dict[str, str]]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": query, "num": max_results},
        )
        resp.raise_for_status()
        return [{"title": r.get("title", ""), "url": r.get("link", "")} for r in resp.json().get("organic", [])]


async def _brave_search(query: str, api_key: str, max_results: int = 5) -> list[dict[str, str]]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            headers={"X-Subscription-Token": api_key, "Accept": "application/json"},
            params={"q": query, "count": max_results},
        )
        resp.raise_for_status()
        results = resp.json().get("web", {}).get("results", [])
        return [{"title": r.get("title", ""), "url": r.get("url", "")} for r in results]


async def run_web_query(query: str, keys: SearchAPIKeys, max_results: int = 5) -> list[dict[str, str]]:
    if keys.tavily_api_key.strip():
        try:
            return await _tavily_search(query, keys.tavily_api_key.strip(), max_results)
        except Exception:
            pass
    if keys.serper_api_key.strip():
        try:
            return await _serper_search(query, keys.serper_api_key.strip(), max_results)
        except Exception:
            pass
    if keys.brave_api_key.strip():
        try:
            return await _brave_search(query, keys.brave_api_key.strip(), max_results)
        except Exception:
            pass
    return await _ddg_search(query, max_results)


async def search_web_and_platforms(
    skill_name: str,
    queries: list[str],
    keys: SearchAPIKeys,
    *,
    include_official_docs: bool = True,
    include_moocs: bool = True,
    include_general_web: bool = True,
) -> list[CandidateResource]:
    search_tasks: list[tuple[str, str, Any]] = []

    if include_official_docs:
        search_tasks.append(
            ("official_docs", "docs", run_web_query(f'"{skill_name}" official documentation getting started guide', keys, 4))
        )
    if include_moocs:
        search_tasks.append(
            (
                "mooc_fcc",
                "course",
                run_web_query(
                    f'(site:freecodecamp.org OR site:khanacademy.org OR site:ocw.mit.edu OR site:developer.mozilla.org OR site:exercism.org) "{skill_name}"',
                    keys,
                    4,
                ),
            )
        )
    if include_general_web:
        for q in queries[:2]:
            search_tasks.append(("web", "article", run_web_query(q, keys, 4)))

    raw_batches = await asyncio.gather(*(t[2] for t in search_tasks), return_exceptions=True)

    fetch_tasks = []
    seen_urls: set[str] = set()
    for (plat, rtype, _), batch in zip(search_tasks, raw_batches):
        if isinstance(batch, Exception):
            continue
        for item in batch:
            url = (item.get("url") or "").strip()
            if not url or url in seen_urls or "youtube.com" in url or "github.com" in url:
                continue
            seen_urls.add(url)
            fetch_tasks.append(
                fetch_and_enrich_https(
                    url,
                    title_hint=item.get("title", ""),
                    platform=plat,
                    resource_type_hint=rtype,
                )
            )

    if not fetch_tasks:
        return []
    return list(await asyncio.gather(*fetch_tasks))
