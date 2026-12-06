from __future__ import annotations

import base64
import httpx

from app.platforms.base import CandidateResource


async def search_github(skill_name: str, token: str = "", max_results: int = 4) -> list[CandidateResource]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ResumeRx-ResourceSeeker/1.0",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"

    query = f"{skill_name} tutorial OR course OR guide OR roadmap OR awesome in:name,description,topics"
    async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
        resp = await client.get(
            "https://api.github.com/search/repositories",
            params={"q": query, "sort": "stars", "order": "desc", "per_page": max_results},
        )
        if resp.status_code >= 400:
            return []
        items = resp.json().get("items", [])

        candidates: list[CandidateResource] = []
        for repo in items:
            full_name = repo.get("full_name", "")
            readme_text = ""
            try:
                rm = await client.get(f"https://api.github.com/repos/{full_name}/readme")
                if rm.status_code == 200:
                    b64 = rm.json().get("content", "")
                    readme_text = base64.b64decode(b64).decode("utf-8", errors="ignore")
            except Exception:
                pass

            pushed = repo.get("pushed_at") or ""
            pub_year = int(pushed[:4]) if len(pushed) >= 4 and pushed[:4].isdigit() else None
            desc = repo.get("description") or ""
            combined = f"Repository: {full_name}\nDescription: {desc}\nTopics: {', '.join(repo.get('topics', []))}\n\nREADME:\n{readme_text}"

            candidates.append(
                CandidateResource(
                    title=f"{full_name}: {desc[:80]}" if desc else full_name,
                    url=repo.get("html_url", ""),
                    provider=f"GitHub ({repo.get('owner', {}).get('login', 'community')})",
                    platform="github",
                    resource_type="repo",
                    content_text=combined[:18000],
                    word_count=len(combined.split()),
                    published_year=pub_year,
                    engagement={
                        "stars": repo.get("stargazers_count", 0),
                        "forks": repo.get("forks_count", 0),
                    },
                    is_reachable=True,
                    http_status=200,
                    raw_metadata={"license": (repo.get("license") or {}).get("spdx_id", "")},
                )
            )
        return candidates
