from __future__ import annotations

from app.llm.client import UnifiedLLMClient
from app.models import SkillOut


async def build_skill_concepts_and_queries(
    skill: SkillOut,
    llm: UnifiedLLMClient,
) -> tuple[list[str], list[str]]:
    """Return (core_concepts, search_queries) for a skill."""
    if skill.core_concepts:
        concepts = skill.core_concepts
    else:
        sys_prompt = (
            "You are a senior curriculum designer. Given a skill, list the 7 to 10 core concepts "
            "a learner MUST grasp to be genuinely competent in that skill. "
            'Return strict JSON: {"core_concepts": ["concept 1", ...], "search_queries": ["query 1", "query 2"]}.'
        )
        user_prompt = (
            f"Skill: {skill.canonical_name}\n"
            f"Aliases: {', '.join(skill.aliases) or 'none'}\n"
            f"Type: {skill.type}\n"
            f"Category: {skill.category}\n"
            f"Description: {skill.description or 'N/A'}\n"
            "Generate 7-10 concise, specific core concepts and 2 high-signal search queries for finding free, comprehensive learning resources."
        )
        data = await llm.generate_json(sys_prompt, user_prompt)
        concepts = [str(c).strip() for c in data.get("core_concepts", []) if str(c).strip()][:10]
        queries = [str(q).strip() for q in data.get("search_queries", []) if str(q).strip()][:3]
        if concepts and queries:
            return concepts, queries

    # If core_concepts were already provided, still generate queries
    queries = [
        f'"{skill.canonical_name}" comprehensive free guide OR tutorial',
        f'"{skill.canonical_name}" handbook OR interactive course free',
    ]
    return concepts, queries
