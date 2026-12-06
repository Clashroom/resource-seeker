from __future__ import annotations

import hashlib
import math
from datetime import datetime
from typing import Any

from app.models import (
    ConceptCoverage,
    EligibilityReport,
    RankingBreakdown,
    RankingWeights,
    ResourceOut,
)
from app.platforms.base import CandidateResource

AUTHORITY_PROVIDERS = (
    "official",
    "mozilla",
    "freecodecamp",
    "mit",
    "stanford",
    "harvard",
    "khan academy",
    "google",
    "microsoft",
    "python",
    "react",
    "docker",
    "kubernetes",
    "postgresql",
)


def _authority_score(candidate: CandidateResource) -> float:
    if candidate.is_official_docs:
        return 98.0
    prov = (candidate.provider + " " + candidate.url).lower()
    if any(k in prov for k in AUTHORITY_PROVIDERS):
        return 88.0
    if candidate.platform in ("github", "youtube", "hackernews"):
        return 74.0
    if candidate.platform == "devto":
        return 68.0
    return 62.0


def _engagement_score(candidate: CandidateResource) -> float:
    eng = candidate.engagement or {}
    if "stars" in eng:
        return min(100.0, 40.0 + math.log10(max(1, eng["stars"])) * 15.0)
    if "views" in eng:
        views = max(1, eng["views"])
        likes = eng.get("likes", 0)
        ratio_bonus = min(20.0, (likes / views) * 400.0) if likes else 5.0
        return min(100.0, 35.0 + math.log10(views) * 10.0 + ratio_bonus)
    if "points" in eng:
        return min(100.0, 45.0 + math.log10(max(1, eng["points"])) * 20.0)
    if "reactions" in eng:
        return min(100.0, 40.0 + math.log10(max(1, eng["reactions"])) * 20.0)
    if "upvotes" in eng:
        return min(100.0, 40.0 + math.log10(max(1, eng["upvotes"])) * 18.0)
    return 60.0 if candidate.is_official_docs else 50.0


def _freshness_score(candidate: CandidateResource) -> float:
    if candidate.published_year is None:
        return 75.0
    age = max(0, datetime.now().year - candidate.published_year)
    return max(20.0, 100.0 - age * 12.0)


def score_candidate(
    candidate: CandidateResource,
    coverage: ConceptCoverage,
    eval_meta: dict[str, Any],
    weights: RankingWeights,
) -> RankingBreakdown:
    auth = _authority_score(candidate)
    eng = _engagement_score(candidate)
    concept_depth = coverage.coverage_ratio * 100.0
    pedagogy = min(100.0, max(0.0, float(eval_meta.get("pedagogy_score", 60.0))))
    fresh = _freshness_score(candidate)

    w_sum = max(0.001, weights.authority + weights.concept_depth + weights.pedagogy + weights.engagement + weights.freshness)
    total = (
        auth * weights.authority
        + concept_depth * weights.concept_depth
        + pedagogy * weights.pedagogy
        + eng * weights.engagement
        + fresh * weights.freshness
    ) / w_sum

    return RankingBreakdown(
        authority_score=round(auth, 1),
        engagement_score=round(eng, 1),
        concept_depth_score=round(concept_depth, 1),
        pedagogy_score=round(pedagogy, 1),
        freshness_score=round(fresh, 1),
        total_score=round(total, 1),
    )


def build_resource_record(
    skill_id: str,
    candidate: CandidateResource,
    report: EligibilityReport,
    coverage: ConceptCoverage,
    breakdown: RankingBreakdown,
    eval_meta: dict[str, Any],
) -> ResourceOut:
    digest = hashlib.sha1(f"{skill_id}:{candidate.url}".encode("utf-8")).hexdigest()[:8]
    rid = f"res_{skill_id[:10]}_{digest}"
    today = datetime.now().strftime("%Y-%m")
    cost = "free (login required)" if candidate.login_required else "free"
    return ResourceOut(
        resource_id=rid,
        skill_id=skill_id,
        title=candidate.title[:180],
        url=candidate.url,
        provider=candidate.provider[:100],
        platform=candidate.platform,
        type=candidate.resource_type if candidate.resource_type in ("video", "docs", "course", "practice", "article", "repo") else "article",
        level=eval_meta.get("level", "beginner"),
        cost=cost,
        est_hours=max(0.2, float(eval_meta.get("est_hours", 1.5))),
        language=eval_meta.get("language", "English"),
        last_verified=today,
        notes=eval_meta.get("notes", ""),
        score=breakdown.total_score if report.passed else 0.0,
        rank=0,
        is_top_pick=False,
        eligibility_passed=report.passed,
        eligibility_report=report,
        concept_coverage=coverage,
        ranking_breakdown=breakdown,
        human_verified=False,
        status="candidate" if report.passed else "rejected",
    )


def select_top_resources(
    records: list[ResourceOut],
    min_count: int = 2,
    max_count: int = 4,
) -> list[ResourceOut]:
    """Select top 2-4 eligible resources with format diversity, while keeping failed ones for auditability."""
    eligible = [r for r in records if r.eligibility_passed]
    ineligible = [r for r in records if not r.eligibility_passed]

    eligible.sort(key=lambda r: r.score, reverse=True)

    selected: list[ResourceOut] = []
    seen_types: set[str] = set()
    remaining: list[ResourceOut] = []

    # Pass 1: pick highest-scoring resource of each distinct format/type for diversity
    for r in eligible:
        if len(selected) >= max_count:
            break
        if r.type not in seen_types:
            selected.append(r)
            seen_types.add(r.type)
        else:
            remaining.append(r)

    # Pass 2: fill up to max_count with next highest-scoring eligible resources
    for r in remaining:
        if len(selected) >= max_count:
            break
        selected.append(r)

    selected.sort(key=lambda r: r.score, reverse=True)
    for idx, r in enumerate(selected, start=1):
        r.rank = idx
        r.is_top_pick = idx == 1

    # Keep top 2-4 selected + ineligible records (for UI audit trail)
    return selected + ineligible
