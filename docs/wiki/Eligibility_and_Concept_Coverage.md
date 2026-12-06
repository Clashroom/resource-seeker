# Eligibility and Concept Coverage

Resource Seeker enforces a **two-tier eligibility gate** (`app/agent/eligibility.py`). A resource must pass **every** gate to qualify for ranking and K2 export.

## Tier 1: Deterministic Hard Gates

Executed in Python before any LLM evaluation:

1. **Reachability:** URL must return HTTP `< 400`.
2. **Strictly Free:** Rejects paywalls (`Member-only story`, `Subscribe to continue`, `7-day free trial`, `Buy this course`, Medium locked JSON flags). If `allow_login_required` is disabled in Settings, free-account walls are also rejected.
3. **Not SEO Listicle:** Rejects aggregator titles matching patterns like `10 Best ...`, `Top 15 ...`, `Best resources to learn ...`.
4. **Substance & Depth:**
   - Videos must meet `min_video_minutes` (default `8` min).
   - Articles/Repos/Courses must meet `min_article_words` (default `450` words; official docs landing pages allow half).
5. **Freshness:** If a publication/update year is detected, `current_year - published_year <= max_age_years` (default `5` years).

## Tier 2: Strict Concept Coverage Gate

The LLM inspects up to 10,000 characters of the resource's **extracted transcript, README, or article body** against the skill's **Core Concepts Checklist**:

* A concept is only marked **covered** if the resource *meaningfully explains or teaches it* (passing buzzword mentions are rejected).
* `coverage_ratio = len(covered_concepts) / len(core_concepts)`
* Must satisfy `coverage_ratio >= min_concept_coverage` (default `0.60`, configurable up to `1.00` in **Settings**).
* Verifies `Language` matches `target_language` (default `English`).

> **Note:** Rejected resources are still saved in SQLite with `eligibility_passed = false` and their exact `failure_reasons` so you can audit them in the **Resources** tab by unchecking **Eligible Only**.

![Eligibility Thresholds and Platform Settings](images/settings.png)
