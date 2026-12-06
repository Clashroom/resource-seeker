from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.models import (
    AppSettings,
    LLMProviderIn,
    LLMProviderOut,
    ResourceOut,
    SkillIn,
    SkillOut,
)

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "resource_seeker.db"
_LOCK = threading.Lock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify_skill_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug or "skill"


def _mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 8:
        return "*" * len(secret)
    return f"{secret[:4]}...{secret[-4:]}"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS skills (
                    skill_id TEXT PRIMARY KEY,
                    canonical_name TEXT NOT NULL,
                    aliases TEXT NOT NULL DEFAULT '[]',
                    type TEXT NOT NULL DEFAULT 'technical',
                    category TEXT NOT NULL DEFAULT 'general',
                    description TEXT NOT NULL DEFAULT '',
                    related_roles TEXT NOT NULL DEFAULT '[]',
                    core_concepts TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS resources (
                    resource_id TEXT PRIMARY KEY,
                    skill_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    provider TEXT NOT NULL DEFAULT '',
                    platform TEXT NOT NULL DEFAULT 'web',
                    type TEXT NOT NULL DEFAULT 'article',
                    level TEXT NOT NULL DEFAULT 'beginner',
                    cost TEXT NOT NULL DEFAULT 'free',
                    est_hours REAL NOT NULL DEFAULT 1.0,
                    language TEXT NOT NULL DEFAULT 'English',
                    last_verified TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    score REAL NOT NULL DEFAULT 0.0,
                    rank INTEGER NOT NULL DEFAULT 0,
                    is_top_pick INTEGER NOT NULL DEFAULT 0,
                    eligibility_passed INTEGER NOT NULL DEFAULT 0,
                    eligibility_report TEXT NOT NULL DEFAULT '{}',
                    concept_coverage TEXT NOT NULL DEFAULT '{}',
                    ranking_breakdown TEXT NOT NULL DEFAULT '{}',
                    human_verified INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'candidate',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (skill_id) REFERENCES skills(skill_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_resources_skill ON resources(skill_id);

                CREATE TABLE IF NOT EXISTS llm_providers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    provider_type TEXT NOT NULL,
                    base_url TEXT NOT NULL DEFAULT '',
                    api_key TEXT NOT NULL DEFAULT '',
                    model TEXT NOT NULL,
                    temperature REAL NOT NULL DEFAULT 0.2,
                    max_tokens INTEGER NOT NULL DEFAULT 2048,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    is_default INTEGER NOT NULL DEFAULT 0,
                    last_tested_at TEXT,
                    last_test_status TEXT
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS crawl_jobs (
                    job_id TEXT PRIMARY KEY,
                    skill_id TEXT NOT NULL,
                    skill_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    stage TEXT NOT NULL DEFAULT 'queued',
                    progress INTEGER NOT NULL DEFAULT 0,
                    logs TEXT NOT NULL DEFAULT '[]',
                    error TEXT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                );
                """
            )
            conn.commit()
        finally:
            conn.close()


# --- Settings ---

def get_settings() -> AppSettings:
    with _LOCK:
        conn = get_conn()
        try:
            row = conn.execute("SELECT value FROM app_settings WHERE key = 'main'").fetchone()
            if not row:
                default = AppSettings()
                conn.execute(
                    "INSERT INTO app_settings (key, value) VALUES ('main', ?)",
                    (default.model_dump_json(),),
                )
                conn.commit()
                return default
            return AppSettings.model_validate_json(row["value"])
        finally:
            conn.close()


def save_settings(settings: AppSettings) -> AppSettings:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "INSERT INTO app_settings (key, value) VALUES ('main', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (settings.model_dump_json(),),
            )
            conn.commit()
            return settings
        finally:
            conn.close()


# --- Skills ---

def upsert_skill(skill: SkillIn) -> SkillOut:
    sid = skill.skill_id.strip() if skill.skill_id else slugify_skill_id(skill.canonical_name)
    now = _utc_now()
    with _LOCK:
        conn = get_conn()
        try:
            existing = conn.execute("SELECT skill_id FROM skills WHERE skill_id = ?", (sid,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE skills
                    SET canonical_name = ?, aliases = ?, type = ?, category = ?,
                        description = ?, related_roles = ?,
                        core_concepts = CASE WHEN ? != '[]' THEN ? ELSE core_concepts END
                    WHERE skill_id = ?
                    """,
                    (
                        skill.canonical_name.strip(),
                        json.dumps(skill.aliases),
                        skill.type,
                        skill.category,
                        skill.description,
                        json.dumps(skill.related_roles),
                        json.dumps(skill.core_concepts),
                        json.dumps(skill.core_concepts),
                        sid,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO skills (skill_id, canonical_name, aliases, type, category, description, related_roles, core_concepts, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                    """,
                    (
                        sid,
                        skill.canonical_name.strip(),
                        json.dumps(skill.aliases),
                        skill.type,
                        skill.category,
                        skill.description,
                        json.dumps(skill.related_roles),
                        json.dumps(skill.core_concepts),
                        now,
                    ),
                )
            conn.commit()
        finally:
            conn.close()
    return get_skill(sid)  # type: ignore[return-value]


def get_skill(skill_id: str) -> SkillOut | None:
    with _LOCK:
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM skills WHERE skill_id = ?", (skill_id,)).fetchone()
            if not row:
                return None
            return _row_to_skill(conn, row)
        finally:
            conn.close()


def list_skills() -> list[SkillOut]:
    with _LOCK:
        conn = get_conn()
        try:
            rows = conn.execute("SELECT * FROM skills ORDER BY created_at DESC, canonical_name ASC").fetchall()
            return [_row_to_skill(conn, r) for r in rows]
        finally:
            conn.close()


def _row_to_skill(conn: sqlite3.Connection, row: sqlite3.Row) -> SkillOut:
    sid = row["skill_id"]
    counts = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved,
            MAX(CASE WHEN is_top_pick = 1 THEN title ELSE NULL END) AS top_pick
        FROM resources WHERE skill_id = ? AND eligibility_passed = 1
        """,
        (sid,),
    ).fetchone()
    return SkillOut(
        skill_id=sid,
        canonical_name=row["canonical_name"],
        aliases=json.loads(row["aliases"] or "[]"),
        type=row["type"],
        category=row["category"],
        description=row["description"],
        related_roles=json.loads(row["related_roles"] or "[]"),
        core_concepts=json.loads(row["core_concepts"] or "[]"),
        status=row["status"],
        resource_count=int(counts["total"] or 0) if counts else 0,
        approved_count=int(counts["approved"] or 0) if counts else 0,
        top_pick_title=counts["top_pick"] if counts else None,
        created_at=row["created_at"],
    )


def update_skill_concepts_and_status(skill_id: str, core_concepts: list[str] | None = None, status: str | None = None) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            if core_concepts is not None:
                conn.execute(
                    "UPDATE skills SET core_concepts = ? WHERE skill_id = ?",
                    (json.dumps(core_concepts), skill_id),
                )
            if status is not None:
                conn.execute("UPDATE skills SET status = ? WHERE skill_id = ?", (status, skill_id))
            conn.commit()
        finally:
            conn.close()


def delete_skill(skill_id: str) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("DELETE FROM resources WHERE skill_id = ?", (skill_id,))
            conn.execute("DELETE FROM skills WHERE skill_id = ?", (skill_id,))
            conn.commit()
        finally:
            conn.close()


# --- Resources ---

def replace_skill_resources(skill_id: str, resources: list[ResourceOut]) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("DELETE FROM resources WHERE skill_id = ? AND human_verified = 0", (skill_id,))
            for res in resources:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO resources (
                        resource_id, skill_id, title, url, provider, platform, type, level,
                        cost, est_hours, language, last_verified, notes, score, rank, is_top_pick,
                        eligibility_passed, eligibility_report, concept_coverage, ranking_breakdown,
                        human_verified, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        res.resource_id,
                        res.skill_id,
                        res.title,
                        res.url,
                        res.provider,
                        res.platform,
                        res.type,
                        res.level,
                        res.cost,
                        res.est_hours,
                        res.language,
                        res.last_verified,
                        res.notes,
                        res.score,
                        res.rank,
                        1 if res.is_top_pick else 0,
                        1 if res.eligibility_passed else 0,
                        res.eligibility_report.model_dump_json(),
                        res.concept_coverage.model_dump_json(),
                        res.ranking_breakdown.model_dump_json(),
                        1 if res.human_verified else 0,
                        res.status,
                        res.created_at or _utc_now(),
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def list_resources(
    skill_id: str | None = None,
    eligible_only: bool = False,
    status: str | None = None,
) -> list[ResourceOut]:
    query = "SELECT * FROM resources WHERE 1=1"
    params: list[Any] = []
    if skill_id:
        query += " AND skill_id = ?"
        params.append(skill_id)
    if eligible_only:
        query += " AND eligibility_passed = 1"
    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY eligibility_passed DESC, is_top_pick DESC, score DESC"

    with _LOCK:
        conn = get_conn()
        try:
            rows = conn.execute(query, params).fetchall()
            return [_row_to_resource(r) for r in rows]
        finally:
            conn.close()


def _row_to_resource(row: sqlite3.Row) -> ResourceOut:
    return ResourceOut(
        resource_id=row["resource_id"],
        skill_id=row["skill_id"],
        title=row["title"],
        url=row["url"],
        provider=row["provider"],
        platform=row["platform"],
        type=row["type"],
        level=row["level"],
        cost=row["cost"],
        est_hours=float(row["est_hours"]),
        language=row["language"],
        last_verified=row["last_verified"],
        notes=row["notes"],
        score=float(row["score"]),
        rank=int(row["rank"]),
        is_top_pick=bool(row["is_top_pick"]),
        eligibility_passed=bool(row["eligibility_passed"]),
        eligibility_report=json.loads(row["eligibility_report"] or "{}"),
        concept_coverage=json.loads(row["concept_coverage"] or "{}"),
        ranking_breakdown=json.loads(row["ranking_breakdown"] or "{}"),
        human_verified=bool(row["human_verified"]),
        status=row["status"],
        created_at=row["created_at"],
    )


def update_resource_status(resource_id: str, status: str, human_verified: bool | None = None, notes: str | None = None) -> ResourceOut | None:
    with _LOCK:
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM resources WHERE resource_id = ?", (resource_id,)).fetchone()
            if not row:
                return None
            hv = int(human_verified) if human_verified is not None else row["human_verified"]
            nt = notes if notes is not None else row["notes"]
            conn.execute(
                "UPDATE resources SET status = ?, human_verified = ?, notes = ? WHERE resource_id = ?",
                (status, hv, nt, resource_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM resources WHERE resource_id = ?", (resource_id,)).fetchone()
            return _row_to_resource(updated) if updated else None
        finally:
            conn.close()


def delete_resource(resource_id: str) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("DELETE FROM resources WHERE resource_id = ?", (resource_id,))
            conn.commit()
        finally:
            conn.close()


# --- LLM Providers ---

def list_llm_providers() -> list[LLMProviderOut]:
    with _LOCK:
        conn = get_conn()
        try:
            rows = conn.execute("SELECT * FROM llm_providers ORDER BY is_default DESC, id ASC").fetchall()
            return [
                LLMProviderOut(
                    id=r["id"],
                    name=r["name"],
                    provider_type=r["provider_type"],
                    base_url=r["base_url"],
                    api_key_masked=_mask_secret(r["api_key"]),
                    model=r["model"],
                    temperature=float(r["temperature"]),
                    max_tokens=int(r["max_tokens"]),
                    is_active=bool(r["is_active"]),
                    is_default=bool(r["is_default"]),
                    last_tested_at=r["last_tested_at"],
                    last_test_status=r["last_test_status"],
                )
                for r in rows
            ]
        finally:
            conn.close()


def get_llm_provider_raw(provider_id: int | None = None) -> dict[str, Any] | None:
    with _LOCK:
        conn = get_conn()
        try:
            if provider_id is not None:
                row = conn.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM llm_providers WHERE is_active = 1 ORDER BY is_default DESC, id ASC LIMIT 1"
                ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def save_llm_provider(data: LLMProviderIn, provider_id: int | None = None) -> LLMProviderOut:
    with _LOCK:
        conn = get_conn()
        try:
            if data.is_default:
                conn.execute("UPDATE llm_providers SET is_default = 0")
            if provider_id is not None:
                existing = conn.execute("SELECT api_key FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
                api_key = data.api_key if data.api_key else (existing["api_key"] if existing else "")
                conn.execute(
                    """
                    UPDATE llm_providers
                    SET name = ?, provider_type = ?, base_url = ?, api_key = ?, model = ?,
                        temperature = ?, max_tokens = ?, is_active = ?, is_default = ?
                    WHERE id = ?
                    """,
                    (
                        data.name,
                        data.provider_type,
                        data.base_url.strip(),
                        api_key.strip(),
                        data.model.strip(),
                        data.temperature,
                        data.max_tokens,
                        1 if data.is_active else 0,
                        1 if data.is_default else 0,
                        provider_id,
                    ),
                )
                pid = provider_id
            else:
                cur = conn.execute(
                    """
                    INSERT INTO llm_providers
                    (name, provider_type, base_url, api_key, model, temperature, max_tokens, is_active, is_default)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.name,
                        data.provider_type,
                        data.base_url.strip(),
                        data.api_key.strip(),
                        data.model.strip(),
                        data.temperature,
                        data.max_tokens,
                        1 if data.is_active else 0,
                        1 if data.is_default else 0,
                    ),
                )
                pid = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()
    for p in list_llm_providers():
        if p.id == pid:
            return p
    raise RuntimeError("Failed to load saved LLM provider")


def record_llm_test(provider_id: int, status_text: str) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE llm_providers SET last_tested_at = ?, last_test_status = ? WHERE id = ?",
                (_utc_now(), status_text, provider_id),
            )
            conn.commit()
        finally:
            conn.close()


def delete_llm_provider(provider_id: int) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute("DELETE FROM llm_providers WHERE id = ?", (provider_id,))
            conn.commit()
        finally:
            conn.close()


# --- Crawl Jobs ---

def create_crawl_job(job_id: str, skill_id: str, skill_name: str) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            conn.execute(
                """
                INSERT INTO crawl_jobs (job_id, skill_id, skill_name, status, stage, progress, logs, started_at)
                VALUES (?, ?, ?, 'running', 'initializing', 5, '[]', ?)
                """,
                (job_id, skill_id, skill_name, _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()


def update_crawl_job(
    job_id: str,
    *,
    status: str | None = None,
    stage: str | None = None,
    progress: int | None = None,
    log_msg: str | None = None,
    error: str | None = None,
    finished: bool = False,
) -> None:
    with _LOCK:
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM crawl_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not row:
                return
            logs = json.loads(row["logs"] or "[]")
            if log_msg:
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {log_msg}")
            conn.execute(
                """
                UPDATE crawl_jobs
                SET status = ?, stage = ?, progress = ?, logs = ?, error = ?, finished_at = ?
                WHERE job_id = ?
                """,
                (
                    status or row["status"],
                    stage or row["stage"],
                    progress if progress is not None else row["progress"],
                    json.dumps(logs[-100:]),
                    error if error is not None else row["error"],
                    _utc_now() if finished else row["finished_at"],
                    job_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def list_crawl_jobs(limit: int = 25) -> list[dict[str, Any]]:
    with _LOCK:
        conn = get_conn()
        try:
            rows = conn.execute("SELECT * FROM crawl_jobs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["logs"] = json.loads(d.get("logs") or "[]")
                result.append(d)
            return result
        finally:
            conn.close()


def get_dashboard_stats() -> dict[str, Any]:
    with _LOCK:
        conn = get_conn()
        try:
            total_skills = conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0]
            skills_with_resources = conn.execute(
                "SELECT COUNT(DISTINCT skill_id) FROM resources WHERE eligibility_passed = 1"
            ).fetchone()[0]
            total_eligible = conn.execute(
                "SELECT COUNT(*) FROM resources WHERE eligibility_passed = 1"
            ).fetchone()[0]
            approved_resources = conn.execute(
                "SELECT COUNT(*) FROM resources WHERE status = 'approved'"
            ).fetchone()[0]
            top_picks = conn.execute(
                "SELECT COUNT(*) FROM resources WHERE is_top_pick = 1 AND eligibility_passed = 1"
            ).fetchone()[0]
            rejected_or_ineligible = conn.execute(
                "SELECT COUNT(*) FROM resources WHERE eligibility_passed = 0 OR status = 'rejected'"
            ).fetchone()[0]
            platform_rows = conn.execute(
                "SELECT platform, COUNT(*) AS cnt FROM resources WHERE eligibility_passed = 1 GROUP BY platform ORDER BY cnt DESC"
            ).fetchall()
            return {
                "total_skills": total_skills,
                "skills_with_resources": skills_with_resources,
                "skills_missing_resources": max(0, total_skills - skills_with_resources),
                "total_eligible_resources": total_eligible,
                "approved_resources": approved_resources,
                "top_picks": top_picks,
                "filtered_out": rejected_or_ineligible,
                "by_platform": {r["platform"]: r["cnt"] for r in platform_rows},
            }
        finally:
            conn.close()
