from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
from ddgs import DDGS
from youtube_transcript_api import YouTubeTranscriptApi

from app.platforms.base import CandidateResource


def _extract_video_id(url: str) -> str | None:
    parsed = urlparse(url)
    if "youtu.be" in parsed.netloc:
        return parsed.path.strip("/").split("/")[0] or None
    if "youtube.com" in parsed.netloc:
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [None])[0]
        m = re.match(r"^/(?:embed|shorts|live)/([A-Za-z0-9_-]{6,})", parsed.path)
        if m:
            return m.group(1)
    return None


def _parse_iso_duration_minutes(iso_dur: str) -> float:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_dur or "")
    if not m:
        return 0.0
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return round(hours * 60 + minutes + seconds / 60.0, 1)


def _fetch_transcript_sync(video_id: str) -> str:
    try:
        api = YouTubeTranscriptApi()
        transcript = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
        text = " ".join(snippet.text for snippet in transcript)
        return text[:18000]
    except Exception:
        try:
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id, languages=["en", "en-US", "en-GB"])
            return " ".join(item.get("text", "") for item in transcript_list)[:18000]
        except Exception:
            return ""


async def search_youtube(skill_name: str, api_key: str = "", max_results: int = 5) -> list[CandidateResource]:
    if api_key.strip():
        try:
            return await _search_youtube_api(skill_name, api_key.strip(), max_results)
        except Exception:
            pass
    return await _search_youtube_fallback(skill_name, max_results)


async def _search_youtube_api(skill_name: str, api_key: str, max_results: int) -> list[CandidateResource]:
    query = f"{skill_name} full course OR tutorial"
    async with httpx.AsyncClient(timeout=20.0) as client:
        search_resp = await client.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet",
                "q": query,
                "type": "video",
                "videoDuration": "long",
                "relevanceLanguage": "en",
                "maxResults": max_results,
                "key": api_key,
            },
        )
        search_resp.raise_for_status()
        items = search_resp.json().get("items", [])
        video_ids = [it["id"]["videoId"] for it in items if it.get("id", {}).get("videoId")]
        if not video_ids:
            return []

        vid_resp = await client.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={
                "part": "snippet,contentDetails,statistics",
                "id": ",".join(video_ids),
                "key": api_key,
            },
        )
        vid_resp.raise_for_status()
        videos = vid_resp.json().get("items", [])

    candidates: list[CandidateResource] = []
    for v in videos:
        vid = v["id"]
        snip = v.get("snippet", {})
        stats = v.get("statistics", {})
        dur_min = _parse_iso_duration_minutes(v.get("contentDetails", {}).get("duration", ""))
        pub_year = int(snip["publishedAt"][:4]) if snip.get("publishedAt") else None
        transcript = await asyncio.to_thread(_fetch_transcript_sync, vid)
        desc = snip.get("description", "")
        combined = f"Title: {snip.get('title', '')}\nChannel: {snip.get('channelTitle', '')}\nDescription:\n{desc}\n\nTranscript:\n{transcript}"
        candidates.append(
            CandidateResource(
                title=snip.get("title", "YouTube Video"),
                url=f"https://www.youtube.com/watch?v={vid}",
                provider=snip.get("channelTitle", "YouTube"),
                platform="youtube",
                resource_type="video",
                content_text=combined[:18000],
                word_count=len(combined.split()),
                duration_minutes=dur_min,
                published_year=pub_year,
                engagement={
                    "views": int(stats.get("viewCount", 0)),
                    "likes": int(stats.get("likeCount", 0)),
                    "comments": int(stats.get("commentCount", 0)),
                },
                is_reachable=True,
                http_status=200,
                raw_metadata={"video_id": vid, "has_transcript": bool(transcript)},
            )
        )
    return candidates


async def _search_youtube_fallback(skill_name: str, max_results: int) -> list[CandidateResource]:
    def _ddg() -> list[dict[str, Any]]:
        with DDGS() as ddgs:
            return list(ddgs.text(f'site:youtube.com/watch "{skill_name}" full course OR tutorial', max_results=max_results * 2))

    try:
        results = await asyncio.to_thread(_ddg)
    except Exception:
        return []

    seen_ids: set[str] = set()
    candidates: list[CandidateResource] = []
    for r in results:
        url = r.get("href") or r.get("url") or ""
        vid = _extract_video_id(url)
        if not vid or vid in seen_ids:
            continue
        seen_ids.add(vid)
        transcript = await asyncio.to_thread(_fetch_transcript_sync, vid)
        title = r.get("title", "YouTube Video")
        snippet = r.get("body", "")

        # Estimate duration from transcript length if available (~145 words/min)
        est_minutes = round(len(transcript.split()) / 145.0, 1) if transcript else 15.0
        combined = f"Title: {title}\nSummary: {snippet}\n\nTranscript:\n{transcript}"

        # Try oEmbed for accurate channel name
        channel = "YouTube"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                oe = await client.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json")
                if oe.status_code == 200:
                    data = oe.json()
                    channel = data.get("author_name", "YouTube")
                    title = data.get("title", title)
        except Exception:
            pass

        candidates.append(
            CandidateResource(
                title=title,
                url=f"https://www.youtube.com/watch?v={vid}",
                provider=channel,
                platform="youtube",
                resource_type="video",
                content_text=combined[:18000],
                word_count=len(combined.split()),
                duration_minutes=est_minutes,
                is_reachable=True,
                http_status=200,
                raw_metadata={"video_id": vid, "has_transcript": bool(transcript), "fallback": True},
            )
        )
        if len(candidates) >= max_results:
            break
    return candidates
