# Resource Seeker Wiki

**Resource Seeker** is a multi-platform autonomous agent and Material 3 curation console designed to discover, strictly vet, rank, and human-verify **2 to 4 free, high-quality learning resources per skill**—built to populate the **ResumeRx K2 Resources Library**.

> **Note:** Unlike generic link scrapers, Resource Seeker enforces a **Concept Coverage Gate**: every candidate resource's actual content (transcript, `README.md`, or extracted article text) is evaluated against a skill's Core Concepts Checklist before it can qualify.

![Resource Seeker Dashboard](images/dashboard.png)

## Contents

| Page | Description |
| :--- | :--- |
| [Architecture](Architecture.md) | 5-stage hybrid agent pipeline, SQLite persistence, and FastAPI/M3 stack |
| [Installation and Configuration](Installation_and_Configuration.md) | Virtual environment setup, launching the server, and UI settings |
| [LLM Providers](LLM_Providers.md) | Connecting OpenAI, Google Gemini, Anthropic Claude, Ollama, and OpenAI-compatible endpoints |
| [Platform Adapters](Platform_Adapters.md) | Native adapters (YouTube, GitHub, Dev.to, Hacker News, Reddit, Official Docs, MOOCs) and HTTPS fallback |
| [Eligibility and Concept Coverage](Eligibility_and_Concept_Coverage.md) | Bare-minimum hard gates, paywall/listicle rejection, and concept-coverage thresholds |
| [Ranking Metrics](Ranking_Metrics.md) | Weighted scoring formula, diversity selection, and `#1 Top Pick` selection |
| [ResumeRx K1/K2 Integration](ResumeRx_K1_K2_Integration.md) | Importing K1 taxonomies, human verification workflow, and exporting K2 JSON/CSV |
| [Troubleshooting](Troubleshooting.md) | Common errors, rate limits, Ollama connectivity, and low-yield skill recovery |
