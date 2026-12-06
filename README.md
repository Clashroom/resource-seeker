# Resource Seeker

An autonomous multi-platform learning-resource discovery agent with a **Material 3 Web UI**, **strict Concept Coverage eligibility gates**, **multi-provider LLM support** (cloud APIs & local models), and **ResumeRx K1/K2** integration.

![Resource Seeker Dashboard](docs/wiki/images/dashboard.png)

## Why Resource Seeker?

* **Strict Concept Coverage Gate:** Generates a Core Concepts Checklist for each skill and verifies that every candidate resource's *actual content* (YouTube transcript, GitHub `README.md`, or extracted article text) meaningfully teaches the required concepts.
* **Bare-Minimum Hard Filters:** Rejects unreachable URLs, paywalls, disallowed login walls, thin SEO listicles, short/shallow content, and outdated tutorials before ranking.
* **Multi-Platform Native Adapters + HTTPS Fallback:** Searches **YouTube**, **GitHub**, **Dev.to**, **Hacker News**, **Reddit**, **Official Docs**, **freeCodeCamp / MOOCs**, and general web search (`DuckDuckGo` zero-key default, plus optional `Tavily`, `Serper`, `Brave`).
* **Top 2–4 Diversity Selection:** Ranks surviving resources across Authority, Concept Depth, Pedagogy, Engagement, and Freshness, selecting 2–4 diverse formats and crowning the `#1 Top Pick`.
* **Flexible LLM Connections:** Connect **OpenAI**, **Google Gemini**, **Anthropic Claude**, **Ollama (local)** with auto-discovery, or any **OpenAI-compatible** endpoint (OpenRouter, Groq, LM Studio, vLLM) directly from the UI.
* **Built-in Wiki:** Full technical documentation is maintained in [`docs/wiki/`](docs/wiki/Home.md) and rendered live inside the Web UI.

---

## Screenshots

| Skills & K1 Taxonomy | LLM Providers (Cloud & Local) |
| :---: | :---: |
| ![Skills & Feed](docs/wiki/images/skills.png) | ![LLM Providers](docs/wiki/images/llms.png) |

| Eligibility & Platform Settings | Built-in Wiki |
| :---: | :---: |
| ![Settings](docs/wiki/images/settings.png) | ![Wiki Viewer](docs/wiki/images/wiki.png) |

---

## Quick Start

For full setup instructions, configuration options, and troubleshooting, see the **[Wiki: Installation and Configuration](docs/wiki/Installation_and_Configuration.md)**.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000`, connect an LLM in the **LLMs** tab, and start seeking resources.

---

## Documentation Wiki

* [Wiki Home](docs/wiki/Home.md)
* [Architecture](docs/wiki/Architecture.md)
* [Installation and Configuration](docs/wiki/Installation_and_Configuration.md)
* [LLM Providers](docs/wiki/LLM_Providers.md)
* [Platform Adapters](docs/wiki/Platform_Adapters.md)
* [Eligibility and Concept Coverage](docs/wiki/Eligibility_and_Concept_Coverage.md)
* [Ranking Metrics](docs/wiki/Ranking_Metrics.md)
* [ResumeRx K1/K2 Integration](docs/wiki/ResumeRx_K1_K2_Integration.md)
* [Troubleshooting](docs/wiki/Troubleshooting.md)
