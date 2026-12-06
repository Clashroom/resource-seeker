from __future__ import annotations

import csv
import io
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import markdown
from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app.agent.pipeline import run_skill_crawl
from app.db import (
    delete_llm_provider,
    delete_resource,
    delete_skill,
    get_dashboard_stats,
    get_llm_provider_raw,
    get_settings,
    init_db,
    list_crawl_jobs,
    list_llm_providers,
    list_resources,
    list_skills,
    record_llm_test,
    save_llm_provider,
    save_settings,
    update_resource_status,
    upsert_skill,
)
from app.llm.client import UnifiedLLMClient, discover_ollama_models
from app.models import (
    AppSettings,
    BulkSkillsIn,
    CrawlRequest,
    LLMProviderIn,
    ResourceStatusUpdate,
    SkillIn,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
WIKI_DIR = Path(__file__).resolve().parent.parent / "docs" / "wiki"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Resource Seeker", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
WIKI_IMAGES_DIR = WIKI_DIR / "images"
WIKI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/wiki-images", StaticFiles(directory=WIKI_IMAGES_DIR), name="wiki-images")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/stats")
async def stats():
    return get_dashboard_stats()


# --- Skills ---

@app.get("/api/skills")
async def api_list_skills():
    return list_skills()


@app.post("/api/skills")
async def api_upsert_skill(skill: SkillIn):
    return upsert_skill(skill)


@app.post("/api/skills/bulk")
async def api_bulk_skills(payload: BulkSkillsIn):
    added = []
    for s in payload.skills:
        added.append(upsert_skill(s))
    if payload.skills_text.strip():
        raw_items = [x.strip() for x in payload.skills_text.replace("\n", ",").split(",") if x.strip()]
        for name in raw_items:
            added.append(upsert_skill(SkillIn(canonical_name=name)))
    return {"count": len(added), "skills": added}


@app.post("/api/skills/import-k1")
async def api_import_k1(file: UploadFile = File(...)):
    content = (await file.read()).decode("utf-8", errors="ignore")
    added = []
    if file.filename and file.filename.lower().endswith(".json"):
        data = json.loads(content)
        items = data if isinstance(data, list) else data.get("skills", [])
        for item in items:
            added.append(upsert_skill(SkillIn(**item)))
    else:
        reader = csv.DictReader(io.StringIO(content))
        for row in reader:
            aliases = [a.strip() for a in (row.get("aliases") or "").split("|") if a.strip()]
            if not aliases and row.get("aliases"):
                aliases = [a.strip() for a in row["aliases"].split(",") if a.strip()]
            roles = [r.strip() for r in (row.get("related_roles") or "").split(",") if r.strip()]
            added.append(
                upsert_skill(
                    SkillIn(
                        skill_id=row.get("skill_id") or None,
                        canonical_name=row.get("canonical_name") or row.get("name") or "",
                        aliases=aliases,
                        type="soft" if row.get("type") == "soft" else "technical",
                        category=row.get("category") or "general",
                        description=row.get("description") or "",
                        related_roles=roles,
                    )
                )
            )
    return {"count": len(added)}


@app.post("/api/skills/seed-sample")
async def api_seed_sample():
    samples = [
        SkillIn(
            skill_id="docker",
            canonical_name="Docker",
            aliases=["Docker Engine", "Containers"],
            type="technical",
            category="devops",
            description="Containerization platform for packaging, shipping, and running applications.",
            related_roles=["backend", "devops", "full-stack"],
        ),
        SkillIn(
            skill_id="sql",
            canonical_name="SQL",
            aliases=["Structured Query Language", "PostgreSQL SQL"],
            type="technical",
            category="database",
            description="Standard language for querying and managing relational databases.",
            related_roles=["backend", "data", "full-stack"],
        ),
        SkillIn(
            skill_id="react",
            canonical_name="React",
            aliases=["ReactJS", "React.js"],
            type="technical",
            category="frontend framework",
            description="JavaScript library for building component-based user interfaces.",
            related_roles=["frontend", "full-stack"],
        ),
    ]
    created = [upsert_skill(s) for s in samples]
    return {"count": len(created), "skills": created}


@app.delete("/api/skills/{skill_id}")
async def api_delete_skill(skill_id: str):
    delete_skill(skill_id)
    return {"deleted": skill_id}


# --- Crawling & Jobs ---

@app.post("/api/crawl")
async def api_start_crawl(req: CrawlRequest):
    if not get_llm_provider_raw():
        raise HTTPException(status_code=400, detail="No active LLM provider configured. Add and activate an LLM in LLM Providers first.")
    job_ids = []
    for sid in req.skill_ids:
        try:
            jid = await run_skill_crawl(sid, force_refresh_concepts=req.force_refresh_concepts)
            job_ids.append(jid)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"job_ids": job_ids}


@app.get("/api/jobs")
async def api_list_jobs():
    return list_crawl_jobs()


# --- Resources & K2 Export ---

@app.get("/api/resources")
async def api_list_resources(
    skill_id: str | None = None,
    eligible_only: bool = False,
    status: str | None = None,
):
    return list_resources(skill_id=skill_id, eligible_only=eligible_only, status=status)


@app.patch("/api/resources/{resource_id}")
async def api_update_resource(resource_id: str, body: ResourceStatusUpdate):
    updated = update_resource_status(
        resource_id,
        status=body.status,
        human_verified=body.human_verified,
        notes=body.notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Resource not found")
    return updated


@app.delete("/api/resources/{resource_id}")
async def api_delete_resource(resource_id: str):
    delete_resource(resource_id)
    return {"deleted": resource_id}


@app.get("/api/export/k2")
async def api_export_k2(format: str = Query("json", pattern="^(json|csv)$"), approved_only: bool = False):
    resources = list_resources(eligible_only=True, status="approved" if approved_only else None)
    k2_rows = [
        {
            "resource_id": r.resource_id,
            "skill_id": r.skill_id,
            "title": r.title,
            "url": r.url,
            "provider": r.provider,
            "type": r.type,
            "level": r.level,
            "cost": r.cost,
            "est_hours": r.est_hours,
            "language": r.language,
            "last_verified": r.last_verified,
            "notes": r.notes,
        }
        for r in resources
    ]
    if format == "csv":
        buf = io.StringIO()
        fields = [
            "resource_id", "skill_id", "title", "url", "provider",
            "type", "level", "cost", "est_hours", "language", "last_verified", "notes",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        writer.writerows(k2_rows)
        return PlainTextResponse(
            buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=k2_resources.csv"},
        )
    return JSONResponse(
        content=k2_rows,
        headers={"Content-Disposition": "attachment; filename=k2_resources.json"},
    )


# --- LLM Providers ---

@app.get("/api/llm-providers")
async def api_list_llms():
    return list_llm_providers()


@app.post("/api/llm-providers")
async def api_create_llm(body: LLMProviderIn):
    return save_llm_provider(body)


@app.put("/api/llm-providers/{provider_id}")
async def api_update_llm(provider_id: int, body: LLMProviderIn):
    return save_llm_provider(body, provider_id=provider_id)


@app.delete("/api/llm-providers/{provider_id}")
async def api_delete_llm(provider_id: int):
    delete_llm_provider(provider_id)
    return {"deleted": provider_id}


@app.post("/api/llm-providers/{provider_id}/test")
async def api_test_llm(provider_id: int):
    raw = get_llm_provider_raw(provider_id)
    if not raw:
        raise HTTPException(status_code=404, detail="Provider not found")
    try:
        client = UnifiedLLMClient(raw)
        reply = await client.test_connection()
        record_llm_test(provider_id, f"OK: {reply}")
        return {"ok": True, "reply": reply}
    except Exception as exc:
        record_llm_test(provider_id, f"FAILED: {exc}")
        return {"ok": False, "error": str(exc)}


@app.get("/api/llm-providers/ollama/models")
async def api_ollama_models(base_url: str = "http://localhost:11434"):
    try:
        models = await discover_ollama_models(base_url)
        return {"ok": True, "models": models}
    except Exception as exc:
        return {"ok": False, "models": [], "error": str(exc)}


# --- Settings ---

@app.get("/api/settings")
async def api_get_settings():
    return get_settings()


@app.put("/api/settings")
async def api_save_settings(settings: AppSettings):
    return save_settings(settings)


# --- Built-in Wiki Viewer ---

@app.get("/api/wiki")
async def api_list_wiki():
    if not WIKI_DIR.exists():
        return {"pages": []}
    pages = sorted(p.stem for p in WIKI_DIR.glob("*.md"))
    return {"pages": pages}


@app.get("/api/wiki/{page}")
async def api_get_wiki_page(page: str):
    safe_name = Path(page).name
    target = WIKI_DIR / f"{safe_name}.md"
    if not target.exists():
        raise HTTPException(status_code=404, detail="Wiki page not found")
    md_text = target.read_text(encoding="utf-8")
    html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "toc"])
    html = html.replace('src="images/', 'src="/wiki-images/')
    return {"page": safe_name, "markdown": md_text, "html": html}
