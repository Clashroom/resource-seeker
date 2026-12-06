from __future__ import annotations

from datetime import datetime
from typing import Any

from app.llm.client import UnifiedLLMClient
from app.models import (
    ConceptCoverage,
    EligibilityCheckItem,
    EligibilityReport,
    EligibilitySettings,
    SkillOut,
)
from app.platforms.base import CandidateResource


async def evaluate_eligibility(
    candidate: CandidateResource,
    skill: SkillOut,
    core_concepts: list[str],
    settings: EligibilitySettings,
    llm: UnifiedLLMClient,
) -> tuple[EligibilityReport, ConceptCoverage, dict[str, Any]]:
    """Run hard deterministic gates + strict LLM concept coverage verification."""
    checks: list[EligibilityCheckItem] = []
    failures: list[str] = []

    # 1. Reachability
    reach_ok = candidate.is_reachable and candidate.http_status < 400
    checks.append(
        EligibilityCheckItem(
            name="Reachability",
            passed=reach_ok,
            detail=f"HTTP {candidate.http_status}" if candidate.http_status else "Connection failed",
        )
    )
    if not reach_ok:
        failures.append("Resource URL is unreachable or returned an HTTP error.")

    # 2. Strictly Free
    free_ok = not candidate.is_paywalled
    if candidate.login_required and not settings.allow_login_required:
        free_ok = False
    checks.append(
        EligibilityCheckItem(
            name="Strictly Free",
            passed=free_ok,
            detail="Paywall detected"
            if candidate.is_paywalled
            else ("Login required (disallowed)" if (candidate.login_required and not settings.allow_login_required) else "Free access"),
        )
    )
    if not free_ok:
        failures.append("Paywall or disallowed login wall detected.")

    # 3. Not Thin Listicle / Spam
    not_spam = not candidate.is_spam_or_listicle
    checks.append(
        EligibilityCheckItem(
            name="Not SEO Listicle",
            passed=not_spam,
            detail="Clean educational resource" if not_spam else "Detected listicle/aggregator title",
        )
    )
    if not not_spam:
        failures.append("Title resembles a thin SEO listicle rather than a primary learning resource.")

    # 4. Substance & Depth
    if candidate.resource_type == "video":
        depth_ok = candidate.duration_minutes >= settings.min_video_minutes
        depth_detail = f"{candidate.duration_minutes:.1f} min (min {settings.min_video_minutes} min)"
    else:
        min_words = max(200, settings.min_article_words // 2) if candidate.is_official_docs else settings.min_article_words
        depth_ok = candidate.word_count >= min_words
        depth_detail = f"{candidate.word_count} words (min {min_words})"
    checks.append(EligibilityCheckItem(name="Substance & Depth", passed=depth_ok, detail=depth_detail))
    if not depth_ok:
        failures.append(f"Insufficient content depth ({depth_detail}).")

    # 5. Freshness
    current_year = datetime.now().year
    if candidate.published_year is not None:
        age = current_year - candidate.published_year
        fresh_ok = age <= settings.max_age_years
        fresh_detail = f"Published/Updated {candidate.published_year} ({age}y old, max {settings.max_age_years}y)"
    else:
        fresh_ok = True
        fresh_detail = "Year unknown (passed)"
    checks.append(EligibilityCheckItem(name="Freshness", passed=fresh_ok, detail=fresh_detail))
    if not fresh_ok:
        failures.append(f"Resource is outdated ({fresh_detail}).")

    # Stop early before spending LLM tokens if deterministic gates failed
    if failures:
        return (
            EligibilityReport(passed=False, checks=checks, failure_reasons=failures, login_required=candidate.login_required),
            ConceptCoverage(total_concepts=len(core_concepts), missing_concepts=core_concepts, coverage_ratio=0.0),
            {"pedagogy_score": 0.0, "level": "beginner", "est_hours": 1.0, "notes": "; ".join(failures)},
        )

    # 6. Strict Concept Coverage Gate via LLM
    sys_prompt = (
        "You are a strict technical curriculum evaluator. Analyze the provided learning resource content "
        "against the required core concepts for the skill. Only mark a concept as covered if the resource "
        "meaningfully explains or teaches it (not just a passing buzzword mention). "
        "Return strict JSON with keys: "
        '"covered_concepts" (list of strings from the checklist), '
        '"missing_concepts" (list of strings from the checklist), '
        '"pedagogy_score" (float 0-100 for clarity, structure, examples), '
        '"level" ("beginner"|"intermediate"|"advanced"), '
        '"est_hours" (float), '
        '"language" (string), '
        '"depth_notes" (1-2 sentence assessment), '
        '"notes" (concise summary of why it is good/bad and prerequisites).'
    )
    excerpt = candidate.content_text[:10000]
    user_prompt = (
        f"Skill: {skill.canonical_name}\n"
        f"Core Concepts Checklist ({len(core_concepts)}): {core_concepts}\n\n"
        f"Resource Title: {candidate.title}\n"
        f"Platform: {candidate.platform} | Provider: {candidate.provider} | Type: {candidate.resource_type}\n"
        f"URL: {candidate.url}\n\n"
        f"Extracted Content / Transcript / README:\n{excerpt}"
    )

    try:
        eval_data = await llm.generate_json(sys_prompt, user_prompt)
    except Exception as exc:
        failures.append(f"LLM evaluation failed: {exc}")
        checks.append(EligibilityCheckItem(name="Concept Coverage", passed=False, detail="Evaluation error"))
        return (
            EligibilityReport(passed=False, checks=checks, failure_reasons=failures, login_required=candidate.login_required),
            ConceptCoverage(total_concepts=len(core_concepts), missing_concepts=core_concepts, coverage_ratio=0.0),
            {"pedagogy_score": 0.0, "level": "beginner", "est_hours": 1.0, "notes": str(exc)},
        )

    covered = [str(c) for c in eval_data.get("covered_concepts", [])]
    missing = [str(c) for c in eval_data.get("missing_concepts", [])]
    total_c = max(1, len(core_concepts))
    ratio = min(1.0, len(covered) / total_c)

    cov_ok = ratio >= settings.min_concept_coverage
    cov_detail = f"{len(covered)}/{len(core_concepts)} concepts ({ratio*100:.0f}%, min {settings.min_concept_coverage*100:.0f}%)"
    checks.append(EligibilityCheckItem(name="Concept Coverage", passed=cov_ok, detail=cov_detail))
    if not cov_ok:
        failures.append(f"Concept coverage too low: {cov_detail}.")

    lang = str(eval_data.get("language") or candidate.language or "English")
    lang_ok = settings.target_language.lower() in lang.lower()
    checks.append(EligibilityCheckItem(name="Language", passed=lang_ok, detail=lang))
    if not lang_ok:
        failures.append(f"Language mismatch: {lang} (expected {settings.target_language}).")

    passed = len(failures) == 0
    coverage = ConceptCoverage(
        total_concepts=len(core_concepts),
        covered_concepts=covered,
        missing_concepts=missing,
        coverage_ratio=round(ratio, 3),
        depth_notes=str(eval_data.get("depth_notes", "")),
    )
    meta = {
        "pedagogy_score": float(eval_data.get("pedagogy_score", 60.0)),
        "level": eval_data.get("level", "beginner") if eval_data.get("level") in ("beginner", "intermediate", "advanced") else "beginner",
        "est_hours": float(eval_data.get("est_hours") or (round(candidate.duration_minutes / 60.0, 1) if candidate.duration_minutes else 1.5)),
        "language": lang,
        "notes": str(eval_data.get("notes", "")),
    }
    return (
        EligibilityReport(passed=passed, checks=checks, failure_reasons=failures, login_required=candidate.login_required),
        coverage,
        meta,
    )
