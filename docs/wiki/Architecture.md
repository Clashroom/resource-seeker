# Architecture

Resource Seeker uses a **hybrid deterministic + LLM-as-a-judge pipeline** rather than an unconstrained agent loop. Deterministic Python code handles HTTP reachability, paywall/listicle filtering, schema validation, and weighted math, while the configured LLM handles curriculum planning and deep concept-coverage evaluation.

## Pipeline Stages

1. **Concept Planning (`app/agent/concept_builder.py`)**
   - Reads the skill's `canonical_name`, `aliases`, `category`, and `description` from SQLite (`skills` table).
   - Generates a **Core Concepts Checklist** (7–10 must-know concepts) and targeted search queries.
2. **Multi-Platform Discovery (`app/platforms/`)**
   - Fans out concurrently across all enabled native adapters (`youtube`, `github`, `devto`, `hackernews`, `reddit`, `official_docs`, `coursera_edx_fcc`) plus general web search (`web_search`) with standard HTTPS content extraction (`https_fallback.py`).
   - Deduplicates candidates by URL.
3. **Strict Eligibility Gate (`app/agent/eligibility.py`)**
   - Runs fast deterministic gates first (`Reachability`, `Strictly Free`, `Not SEO Listicle`, `Substance & Depth`, `Freshness`) so zero LLM tokens are wasted on dead or paywalled links.
   - Runs the **Concept Coverage Gate** via the active LLM against the extracted transcript/README/article text.
4. **Retry Loop (`app/agent/pipeline.py`)**
   - If fewer than `min_resources_per_skill` (default `2`) pass eligibility, the agent automatically expands queries using skill `aliases` and runs a second discovery pass.
5. **Weighted Ranking & Diversity Selection (`app/agent/ranker.py`)**
   - Scores all eligible candidates using `RankingWeights`.
   - Selects **2 to 4** top resources while preferring format diversity (e.g., Docs + Video + Course/Repo), crowning Rank #1 as `is_top_pick`.
   - Stores both selected and rejected candidates in SQLite so operators can audit why any URL failed.

## Directory Layout

```text
resource-seeker/
├── app/
│   ├── agent/          # Concept builder, eligibility gate, ranker, pipeline
│   ├── llm/            # Unified async client (OpenAI, Gemini, Anthropic, Ollama, Compat)
│   ├── platforms/      # Native platform adapters + HTTPS fallback
│   ├── static/         # Material 3 Web UI (zero-build HTML/CSS/JS)
│   ├── db.py           # SQLite WAL persistence
│   ├── main.py         # FastAPI REST API + static/wiki server
│   └── models.py       # Pydantic v2 schemas (K1, K2, Eligibility, Settings)
├── data/               # SQLite database (resource_seeker.db)
└── docs/wiki/          # Technical documentation wiki
```

## See also

* [Eligibility and Concept Coverage](Eligibility_and_Concept_Coverage.md)
* [Platform Adapters](Platform_Adapters.md)
