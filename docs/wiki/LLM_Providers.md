# LLM Providers

Resource Seeker includes a unified async LLM client (`app/llm/client.py`) supporting both cloud APIs and local inference servers.

## Supported Provider Types

| `provider_type` | Target Service | Default Base URL | Auth Required |
| :--- | :--- | :--- | :--- |
| `openai` | OpenAI Official (`gpt-4o-mini`, `gpt-4o`, etc.) | `https://api.openai.com/v1` | API Key |
| `gemini` | Google Gemini (`gemini-2.5-flash`, `gemini-2.5-pro`) | `https://generativelanguage.googleapis.com/v1beta` | API Key |
| `anthropic` | Anthropic Claude (`claude-sonnet-4-20250514`, etc.) | `https://api.anthropic.com/v1` | API Key |
| `ollama` | Local Ollama (`llama3.1`, `qwen2.5`, `mistral`, etc.) | `http://localhost:11434` | None |
| `openai_compatible` | OpenRouter, Groq, Together, LM Studio, vLLM, LocalAI | Custom (e.g., `http://localhost:1234/v1`) | Optional |

## Connecting Local Models (Ollama)

1. Ensure Ollama is running locally (`ollama serve`).
2. In the **LLMs** tab, click **Discover Ollama Models**.
3. Click any discovered model chip to auto-fill the form, then click **Save Provider** and **Test Connection**.

![LLM Providers Configuration](images/llms.png)

> **Warning:** Small local models (< 7B parameters) may occasionally struggle with strict JSON output during concept evaluation. Prefer `qwen2.5:7b+`, `llama3.1:8b+`, or a cloud model for high-precision concept gating.
