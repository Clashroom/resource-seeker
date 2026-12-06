from __future__ import annotations

import re
from urllib.parse import urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.platforms.base import CandidateResource

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

PAYWALL_PATTERNS = [
    r"member-only story",
    r"this story is for medium members",
    r"subscribe to continue reading",
    r"start your free trial",
    r"credit card required",
    r"unlock full access",
    r"upgrade to pro to access",
    r"enroll for free.*7-day",
    r"paid certificate only",
    r"buy this course",
]

LOGIN_PATTERNS = [
    r"sign in to continue",
    r"log in to view",
    r"create a free account to access",
    r"must be logged in",
]

LISTICLE_TITLE_PATTERNS = [
    r"^\d+\s+best\b",
    r"^top\s+\d+\b",
    r"\b\d+\s+free\s+courses\b",
    r"\bbest\s+resources\s+to\s+learn\b",
    r"\bcheat\s*sheet\s+list\b",
]

OFFICIAL_DOC_DOMAINS = (
    "docs.python.org",
    "developer.mozilla.org",
    "react.dev",
    "docs.docker.com",
    "kubernetes.io",
    "postgresql.org",
    "dev.mysql.com",
    "typescriptlang.org",
    "nodejs.org",
    "go.dev",
    "doc.rust-lang.org",
    "fastapi.tiangolo.com",
    "docs.djangoproject.com",
    "git-scm.com",
    "learn.microsoft.com",
    "cloud.google.com",
    "docs.aws.amazon.com",
)


def detect_official_docs(url: str, title: str) -> bool:
    host = urlparse(url).netloc.lower()
    if any(host == d or host.endswith("." + d) for d in OFFICIAL_DOC_DOMAINS):
        return True
    if host.startswith("docs.") or "/docs/" in url.lower() or "documentation" in title.lower():
        return True
    return False


def _extract_year(text: str) -> int | None:
    matches = re.findall(r"\b(201[5-9]|202[0-9])\b", text or "")
    if not matches:
        return None
    return max(int(y) for y in matches)


async def fetch_and_enrich_https(
    url: str,
    *,
    title_hint: str = "",
    platform: str = "web",
    provider_hint: str = "",
    resource_type_hint: str = "article",
    engagement: dict | None = None,
) -> CandidateResource:
    host = urlparse(url).netloc.replace("www.", "")
    provider = provider_hint or host

    try:
        async with httpx.AsyncClient(timeout=18.0, follow_redirects=True, headers=HEADERS) as client:
            resp = await client.get(url)
    except Exception as exc:
        return CandidateResource(
            title=title_hint or url,
            url=url,
            provider=provider,
            platform=platform,
            resource_type=resource_type_hint,
            is_reachable=False,
            http_status=0,
            raw_metadata={"error": str(exc)},
        )

    if resp.status_code >= 400:
        return CandidateResource(
            title=title_hint or url,
            url=str(resp.url),
            provider=provider,
            platform=platform,
            resource_type=resource_type_hint,
            is_reachable=False,
            http_status=resp.status_code,
        )

    content_type = resp.headers.get("content-type", "").lower()
    if "pdf" in content_type or url.lower().endswith(".pdf"):
        return CandidateResource(
            title=title_hint or url.split("/")[-1],
            url=str(resp.url),
            provider=provider,
            platform=platform,
            resource_type="docs",
            content_text=f"PDF Document: {title_hint or url}",
            word_count=600,
            is_reachable=True,
            http_status=resp.status_code,
        )

    html = resp.text
    soup = BeautifulSoup(html, "html.parser")
    page_title = title_hint
    if soup.title and soup.title.string:
        page_title = soup.title.string.strip() or title_hint

    extracted = trafilatura.extract(html, include_comments=False, include_tables=True) or ""
    if not extracted:
        extracted = soup.get_text(" ", strip=True)

    lower_html = html[:30000].lower()
    lower_text = extracted[:15000].lower()
    combined_check = lower_html + "\n" + lower_text

    is_paywalled = any(re.search(pat, combined_check) for pat in PAYWALL_PATTERNS)
    if "medium.com" in host and ("member-only" in lower_html or '"isLocked":true' in html):
        is_paywalled = True

    login_required = any(re.search(pat, lower_text) for pat in LOGIN_PATTERNS)
    is_listicle = any(re.search(pat, page_title.lower()) for pat in LISTICLE_TITLE_PATTERNS)
    is_official = detect_official_docs(str(resp.url), page_title)

    rtype = resource_type_hint
    if is_official:
        rtype = "docs"
    elif any(k in host for k in ("freecodecamp.org", "khanacademy.org", "coursera.org", "edx.org", "ocw.mit.edu")):
        rtype = "course"
    elif any(k in host for k in ("exercism.org", "leetcode.com", "sqlbolt.com", "flexboxfroggy.com", "kaggle.com")):
        rtype = "practice"

    meta_date = ""
    for meta_name in ("article:published_time", "date", "pubdate", "lastmod"):
        tag = soup.find("meta", attrs={"property": meta_name}) or soup.find("meta", attrs={"name": meta_name})
        if tag and tag.get("content"):
            meta_date = str(tag["content"])
            break

    pub_year = _extract_year(meta_date) or _extract_year(page_title)
    words = len(extracted.split())

    return CandidateResource(
        title=page_title or url,
        url=str(resp.url),
        provider=provider,
        platform=platform,
        resource_type=rtype,
        content_text=extracted[:18000],
        word_count=words,
        published_year=pub_year,
        engagement=engagement or {},
        is_reachable=True,
        http_status=resp.status_code,
        is_paywalled=is_paywalled,
        login_required=login_required,
        is_spam_or_listicle=is_listicle,
        is_official_docs=is_official,
    )
