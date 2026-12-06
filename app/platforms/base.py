from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CandidateResource:
    title: str
    url: str
    provider: str
    platform: str
    resource_type: str = "article"  # video, docs, course, practice, article, repo
    level: str = "beginner"
    language: str = "English"
    content_text: str = ""
    word_count: int = 0
    duration_minutes: float = 0.0
    published_year: int | None = None
    engagement: dict[str, Any] = field(default_factory=dict)
    is_reachable: bool = True
    http_status: int = 200
    is_paywalled: bool = False
    login_required: bool = False
    is_spam_or_listicle: bool = False
    is_official_docs: bool = False
    raw_metadata: dict[str, Any] = field(default_factory=dict)
