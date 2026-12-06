from __future__ import annotations

import asyncio
import uuid

from app.agent.concept_builder import build_skill_concepts_and_queries
from app.agent.eligibility import evaluate_eligibility
from app.agent.ranker import build_resource_record, score_candidate, select_top_resources
from app.db import (
    create_crawl_job,
    get_settings,
    get_skill,
    replace_skill_resources,
    update_crawl_job,
    update_skill_concepts_and_status,
)
from app.llm.client import UnifiedLLMClient
from app.platforms.base import CandidateResource
from app.platforms.devto import search_devto
from app.platforms.github import search_github
from app.platforms.hackernews import search_hackernews
from app.platforms.reddit import search_reddit
from app.platforms.web_search import search_web_and_platforms
from app.platforms.youtube import search_youtube


async def run_skill_crawl(skill_id: str, force_refresh_concepts: bool = False) -> str:
    skill = get_skill(skill_id)
    if not skill:
        raise ValueError(f"Skill '{skill_id}' not found")

    job_id = f"job_{uuid.uuid4().hex[:10]}"
    create_crawl_job(job_id, skill_id, skill.canonical_name)
    asyncio.create_task(_execute_crawl(job_id, skill_id, force_refresh_concepts))
    return job_id


async def _execute_crawl(job_id: str, skill_id: str, force_refresh_concepts: bool) -> None:
    try:
        skill = get_skill(skill_id)
        if not skill:
            update_crawl_job(job_id, status="failed", error="Skill not found", finished=True)
            return

        if force_refresh_concepts:
            skill.core_concepts = []

        settings = get_settings()
        llm = UnifiedLLMClient.from_active()

        update_crawl_job(job_id, stage="concept_planning", progress=15, log_msg="Generating core concepts checklist & search queries...")
        update_skill_concepts_and_status(skill_id, status="crawling")

        core_concepts, queries = await build_skill_concepts_and_queries(skill, llm)
        update_skill_concepts_and_status(skill_id, core_concepts=core_concepts)
        update_crawl_job(
            job_id,
            stage="searching_platforms",
            progress=30,
            log_msg=f"Identified {len(core_concepts)} core concepts. Searching enabled platforms...",
        )

        candidates = await _gather_candidates(skill.canonical_name, queries, settings)
        update_crawl_job(
            job_id,
            stage="evaluating_eligibility",
            progress=55,
            log_msg=f"Fetched {len(candidates)} unique candidates. Running strict eligibility & concept coverage gates...",
        )

        records = await _evaluate_all(candidates, skill, core_concepts, settings, llm)
        eligible_count = sum(1 for r in records if r.eligibility_passed)

        # Retry with alias/broader queries if below minimum required resources
        if eligible_count < settings.eligibility.min_resources_per_skill:
            update_crawl_job(
                job_id,
                stage="retrying_search",
                progress=72,
                log_msg=f"Only {eligible_count} eligible resources found. Expanding search with aliases...",
            )
            extra_queries = [f"{skill.canonical_name} full course free", f"{skill.canonical_name} complete tutorial documentation"]
            if skill.aliases:
                extra_queries.append(f"{skill.aliases[0]} free guide tutorial")
            more_candidates = await _gather_candidates(skill.canonical_name, extra_queries, settings)
            seen_urls = {r.url for r in records}
            new_candidates = [c for c in more_candidates if c.url not in seen_urls]
            if new_candidates:
                records.extend(await _evaluate_all(new_candidates, skill, core_concepts, settings, llm))

        update_crawl_job(job_id, stage="ranking", progress=90, log_msg="Ranking eligible resources and selecting top 2–4 picks...")
        final_records = select_top_resources(
            records,
            min_count=settings.eligibility.min_resources_per_skill,
            max_count=settings.eligibility.max_resources_per_skill,
        )
        replace_skill_resources(skill_id, final_records)

        top_count = sum(1 for r in final_records if r.eligibility_passed)
        final_status = "completed" if top_count >= settings.eligibility.min_resources_per_skill else "low_yield"
        update_skill_concepts_and_status(skill_id, status=final_status)
        update_crawl_job(
            job_id,
            status="completed",
            stage="done",
            progress=100,
            log_msg=f"Done! Selected {top_count} eligible top resources (filtered out {len(final_records) - top_count}).",
            finished=True,
        )
    except Exception as exc:
        update_skill_concepts_and_status(skill_id, status="failed")
        update_crawl_job(job_id, status="failed", stage="error", error=str(exc), log_msg=f"Error: {exc}", finished=True)


async def _gather_candidates(skill_name: str, queries: list[str], settings) -> list[CandidateResource]:
    tasks = []
    p = settings.platforms
    k = settings.search_keys

    if p.youtube:
        tasks.append(search_youtube(skill_name, api_key=k.youtube_api_key, max_results=4))
    if p.github:
        tasks.append(search_github(skill_name, token=k.github_token, max_results=3))
    if p.devto:
        tasks.append(search_devto(skill_name, max_results=3))
    if p.hackernews:
        tasks.append(search_hackernews(skill_name, max_results=3))
    if p.reddit:
        tasks.append(search_reddit(skill_name, max_results=3))
    if p.official_docs or p.coursera_edx_fcc or p.web_search:
        tasks.append(
            search_web_and_platforms(
                skill_name,
                queries,
                k,
                include_official_docs=p.official_docs,
                include_moocs=p.coursera_edx_fcc,
                include_general_web=p.web_search,
            )
        )

    batches = await asyncio.gather(*tasks, return_exceptions=True)
    seen: set[str] = set()
    merged: list[CandidateResource] = []
    for batch in batches:
        if isinstance(batch, Exception):
            continue
        for c in batch:
            if c.url and c.url not in seen:
                seen.add(c.url)
                merged.append(c)
    return merged


async def _evaluate_all(candidates: list[CandidateResource], skill, core_concepts: list[str], settings, llm: UnifiedLLMClient):
    sem = asyncio.Semaphore(4)

    async def _eval_one(c: CandidateResource):
        async with sem:
            report, coverage, meta = await evaluate_eligibility(c, skill, core_concepts, settings.eligibility, llm)
            breakdown = score_candidate(c, coverage, meta, settings.ranking_weights)
            return build_resource_record(skill.skill_id, c, report, coverage, breakdown, meta)

    return list(await asyncio.gather(*(_eval_one(c) for c in candidates)))
