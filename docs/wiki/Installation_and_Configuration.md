# Installation and Configuration

## Prerequisites

* **Python 3.11+** (verified with `python --version`)
* No Node.js or frontend build toolchain is required; the Material 3 Web UI is served directly by FastAPI.

## Setup

Create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Running the Server

Start the FastAPI server with Uvicorn:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000` in your browser.

> **Tip:** All configuration—LLM providers, API keys, platform toggles, eligibility thresholds, and ranking weights—is stored in `data/resource_seeker.db` and can be managed live from the **LLMs** and **Settings** tabs in the Web UI.

## First-Run Checklist

1. Open **LLMs** and add at least one provider (e.g., Gemini, OpenAI, Claude, or local Ollama). Click **Test Connection**.
2. (Optional) Open **Settings** to add a YouTube Data API v3 key, GitHub Token, or Tavily/Serper/Brave key.
3. Open **Dashboard** or **Skills**, add a skill (or click **Load Sample K1 Skills**), and click **Seek**.

![Built-in Wiki Viewer](images/wiki.png)
