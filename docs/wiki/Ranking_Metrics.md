# Ranking Metrics

Every resource that passes the Eligibility Gate is scored on a **0–100 scale** (`app/agent/ranker.py`).

## Scoring Dimensions

| Dimension | Default Weight | How It Is Computed |
| :--- | :---: | :--- |
| **Concept Depth** | `0.35` | `coverage_ratio * 100` from the Core Concepts Checklist |
| **Authority** | `0.25` | Official docs (`98`), recognized educators like MDN/freeCodeCamp/MIT (`88`), GitHub/YouTube/HN (`74`), Dev.to (`68`), general web (`62`) |
| **Pedagogy** | `0.20` | LLM-evaluated clarity, structure, hands-on examples, and stated prerequisites (`0–100`) |
| **Engagement** | `0.10` | Log-scaled GitHub stars, YouTube views + like/view ratio, HN points, Dev.to reactions, or Reddit upvotes |
| **Freshness** | `0.10` | `100 - (age_years * 12)` clamped to `[20, 100]` (`75` if year unknown) |

## Top 2–4 Diversity Selection

To prevent returning 4 nearly identical blog posts:
1. Eligible resources are sorted by `total_score` descending.
2. **Pass 1** picks the highest-scoring resource of each distinct `type` (`docs`, `video`, `course`, `repo`, `article`, `practice`) up to `max_resources_per_skill` (`4`).
3. **Pass 2** fills any remaining slots up to `max_resources_per_skill` with the next highest-scoring resources.
4. Rank `#1` is crowned **`is_top_pick = true`**.

![Resources Explorer and Ranking Breakdown](images/resources.png)
