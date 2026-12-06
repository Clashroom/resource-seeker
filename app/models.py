from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


SkillType = Literal["technical", "soft"]
ResourceType = Literal["video", "docs", "course", "practice", "article", "repo"]
ResourceLevel = Literal["beginner", "intermediate", "advanced"]
ProviderType = Literal["openai", "gemini", "anthropic", "ollama", "openai_compatible"]


class SkillIn(BaseModel):
    skill_id: str | None = None
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)
    type: SkillType = "technical"
    category: str = "general"
    description: str = ""
    related_roles: list[str] = Field(default_factory=list)
    core_concepts: list[str] = Field(default_factory=list)


class SkillOut(SkillIn):
    skill_id: str
    status: str = "pending"
    resource_count: int = 0
    approved_count: int = 0
    top_pick_title: str | None = None
    created_at: str = ""


class EligibilityCheckItem(BaseModel):
    name: str
    passed: bool
    detail: str
    severity: Literal["hard", "soft"] = "hard"


class ConceptCoverage(BaseModel):
    total_concepts: int = 0
    covered_concepts: list[str] = Field(default_factory=list)
    missing_concepts: list[str] = Field(default_factory=list)
    coverage_ratio: float = 0.0
    depth_notes: str = ""


class EligibilityReport(BaseModel):
    passed: bool
    checks: list[EligibilityCheckItem] = Field(default_factory=list)
    failure_reasons: list[str] = Field(default_factory=list)
    login_required: bool = False


class RankingBreakdown(BaseModel):
    authority_score: float = 0.0
    engagement_score: float = 0.0
    concept_depth_score: float = 0.0
    pedagogy_score: float = 0.0
    freshness_score: float = 0.0
    total_score: float = 0.0


class ResourceOut(BaseModel):
    resource_id: str
    skill_id: str
    title: str
    url: str
    provider: str
    platform: str
    type: ResourceType = "article"
    level: ResourceLevel = "beginner"
    cost: str = "free"
    est_hours: float = 1.0
    language: str = "English"
    last_verified: str = ""
    notes: str = ""
    score: float = 0.0
    rank: int = 0
    is_top_pick: bool = False
    eligibility_passed: bool = False
    eligibility_report: EligibilityReport = Field(default_factory=lambda: EligibilityReport(passed=False))
    concept_coverage: ConceptCoverage = Field(default_factory=ConceptCoverage)
    ranking_breakdown: RankingBreakdown = Field(default_factory=RankingBreakdown)
    human_verified: bool = False
    status: Literal["candidate", "approved", "rejected"] = "candidate"
    created_at: str = ""


class LLMProviderIn(BaseModel):
    name: str
    provider_type: ProviderType
    base_url: str = ""
    api_key: str = ""
    model: str
    temperature: float = 0.2
    max_tokens: int = 2048
    is_active: bool = True
    is_default: bool = False


class LLMProviderOut(BaseModel):
    id: int
    name: str
    provider_type: ProviderType
    base_url: str
    api_key_masked: str
    model: str
    temperature: float
    max_tokens: int
    is_active: bool
    is_default: bool
    last_tested_at: str | None = None
    last_test_status: str | None = None


class EligibilitySettings(BaseModel):
    min_concept_coverage: float = Field(default=0.60, ge=0.0, le=1.0)
    min_article_words: int = Field(default=450, ge=50)
    min_video_minutes: int = Field(default=8, ge=1)
    max_age_years: int = Field(default=5, ge=1, le=20)
    allow_login_required: bool = True
    target_language: str = "English"
    min_resources_per_skill: int = Field(default=2, ge=1, le=4)
    max_resources_per_skill: int = Field(default=4, ge=2, le=6)


class RankingWeights(BaseModel):
    authority: float = 0.25
    concept_depth: float = 0.35
    pedagogy: float = 0.20
    engagement: float = 0.10
    freshness: float = 0.10


class PlatformToggles(BaseModel):
    youtube: bool = True
    github: bool = True
    devto: bool = True
    hackernews: bool = True
    reddit: bool = True
    official_docs: bool = True
    coursera_edx_fcc: bool = True
    web_search: bool = True


class SearchAPIKeys(BaseModel):
    youtube_api_key: str = ""
    github_token: str = ""
    tavily_api_key: str = ""
    serper_api_key: str = ""
    brave_api_key: str = ""


class AppSettings(BaseModel):
    eligibility: EligibilitySettings = Field(default_factory=EligibilitySettings)
    ranking_weights: RankingWeights = Field(default_factory=RankingWeights)
    platforms: PlatformToggles = Field(default_factory=PlatformToggles)
    search_keys: SearchAPIKeys = Field(default_factory=SearchAPIKeys)


class CrawlRequest(BaseModel):
    skill_ids: list[str]
    force_refresh_concepts: bool = False


class BulkSkillsIn(BaseModel):
    skills_text: str = ""
    skills: list[SkillIn] = Field(default_factory=list)


class ResourceStatusUpdate(BaseModel):
    status: Literal["candidate", "approved", "rejected"]
    human_verified: bool | None = None
    notes: str | None = None
