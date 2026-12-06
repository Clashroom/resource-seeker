# Resource Seeker

An autonomous multi-platform learning-resource discovery agent with a **Material 3 Web UI**, **strict Concept Coverage eligibility gates**, **multi-provider LLM support** (cloud APIs & local models), and **ResumeRx K1/K2** integration.

![Resource Seeker Dashboard](https://raw.githubusercontent.com/wiki/Clashroom/resource-seeker/images/dashboard.png)

## Why Resource Seeker?

* **Strict Concept Coverage Gate:** Generates a Core Concepts Checklist for each skill and verifies that every candidate resource's *actual content* (YouTube transcript, GitHub `README.md`, or extracted article text) meaningfully teaches the required concepts.
* **Bare-Minimum Hard Filters:** Rejects unreachable URLs, paywalls, disallowed login walls, thin SEO listicles, short/shallow content, and outdated tutorials before ranking.
* **Multi-Platform Native Adapters + HTTPS Fallback:** Searches **YouTube**, **GitHub**, **Dev.to**, **Hacker News**, **Reddit**, **Official Docs**, **freeCodeCamp / MOOCs**, and general web search (`DuckDuckGo` zero-key default, plus optional `Tavily`, `Serper`, `Brave`).
* **Top 2–4 Diversity Selection:** Ranks surviving resources across Authority, Concept Depth, Pedagogy, Engagement, and Freshness, selecting 2–4 diverse formats and crowning the `#1 Top Pick`.
* **Flexible LLM Connections:** Connect **OpenAI**, **Google Gemini**, **Anthropic Claude**, **Ollama (local)** with auto-discovery, or any **OpenAI-compatible** endpoint (OpenRouter, Groq, LM Studio, vLLM) directly from the UI.
* **GitHub Wiki Documentation:** Full technical documentation is hosted on the [Resource Seeker Wiki](https://github.com/Clashroom/resource-seeker/wiki), with a direct **Wiki** button in the Web UI top bar.

---

## Screenshots

| Skills & K1 Taxonomy | LLM Providers (Cloud & Local) |
| :---: | :---: |
| ![Skills & Feed](https://raw.githubusercontent.com/wiki/Clashroom/resource-seeker/images/skills.png) | ![LLM Providers](https://raw.githubusercontent.com/wiki/Clashroom/resource-seeker/images/llms.png) |

| Eligibility & Platform Settings | Resources Explorer |
| :---: | :---: |
| ![Settings](https://raw.githubusercontent.com/wiki/Clashroom/resource-seeker/images/settings.png) | ![Resources Explorer](https://raw.githubusercontent.com/wiki/Clashroom/resource-seeker/images/resources.png) |

---

## Quick Start

For full setup instructions, configuration options, and troubleshooting, see the **[Wiki: Installation and Configuration](https://github.com/Clashroom/resource-seeker/wiki/Installation-and-Configuration)**.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000`, connect an LLM in the **LLMs** tab, and start seeking resources.

---

## Documentation Wiki

* [Wiki Home](https://github.com/Clashroom/resource-seeker/wiki)
* [Architecture](https://github.com/Clashroom/resource-seeker/wiki/Architecture)
* [Installation and Configuration](https://github.com/Clashroom/resource-seeker/wiki/Installation-and-Configuration)
* [LLM Providers](https://github.com/Clashroom/resource-seeker/wiki/LLM-Providers)
* [Platform Adapters](https://github.com/Clashroom/resource-seeker/wiki/Platform-Adapters)
* [Eligibility and Concept Coverage](https://github.com/Clashroom/resource-seeker/wiki/Eligibility-and-Concept-Coverage)
* [Ranking Metrics](https://github.com/Clashroom/resource-seeker/wiki/Ranking-Metrics)
* [ResumeRx K1/K2 Integration](https://github.com/Clashroom/resource-seeker/wiki/ResumeRx-K1-K2-Integration)
* [Troubleshooting](https://github.com/Clashroom/resource-seeker/wiki/Troubleshooting)
