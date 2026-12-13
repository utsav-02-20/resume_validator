from typing import List, Optional
import httpx
import pymysql

from app.config import settings
from app.models import JobDetail


def _split_skills(skills_raw: Optional[str]) -> List[str]:
    if not skills_raw:
        return []
    return [s.strip() for s in skills_raw.split(",") if s.strip()]


def _row_to_job(row: dict, source: str) -> JobDetail:
    skills_raw = row.get("skills") or ""
    posted_at = row.get("posted_at") or row.get("postedAt")
    return JobDetail(
        id=int(row["id"]),
        title=row["title"],
        company=row["company"],
        description=row.get("description") or "",
        skills=_split_skills(skills_raw),
        skills_raw=skills_raw,
        min_cgpa=float(row["min_cgpa"]) if row.get("min_cgpa") is not None else (
            float(row["minCgpa"]) if row.get("minCgpa") is not None else None
        ),
        ctc_lakhs=int(row["ctc_lakhs"]) if row.get("ctc_lakhs") is not None else (
            int(row["ctcLakhs"]) if row.get("ctcLakhs") is not None else None
        ),
        posted_at=str(posted_at) if posted_at is not None else None,
        source=source,
    )


def _connect_mysql():
    return pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_pass,
        database=settings.db_name,
        connect_timeout=2,
        read_timeout=3,
        cursorclass=pymysql.cursors.DictCursor,
    )


def fetch_jobs_from_db() -> tuple[List[JobDetail], str]:
    """Fetch all jobs from PlaceMe's MySQL `jobs` table, or via backend API if DB port is unavailable."""
    # 1. Primary: Direct MySQL `jobs` table query
    try:
        conn = _connect_mysql()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, title, company, description, skills, min_cgpa, ctc_lakhs, posted_at "
                    "FROM jobs ORDER BY id ASC"
                )
                rows = cur.fetchall()
                return [_row_to_job(r, "mysql") for r in rows], "mysql"
        finally:
            conn.close()
    except Exception:
        pass

    # 2. Secondary: PlaceMe Spring Boot REST API
    try:
        resp = httpx.get(f"{settings.backend_url}/api/jobs", timeout=2.0)
        if resp.status_code == 200:
            data = resp.json()
            return [_row_to_job(item, "backend_api") for item in data], "backend_api"
    except Exception:
        pass

    raise RuntimeError("Unable to load jobs from PlaceMe MySQL database or backend API.")


def fetch_job_by_id(job_id: int) -> Optional[JobDetail]:
    """Fetch a single job detail from PlaceMe MySQL `jobs` table by ID."""
    # 1. Primary: Direct MySQL lookup
    try:
        conn = _connect_mysql()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, title, company, description, skills, min_cgpa, ctc_lakhs, posted_at "
                    "FROM jobs WHERE id = %s",
                    (job_id,),
                )
                row = cur.fetchone()
                if row:
                    return _row_to_job(row, "mysql")
                return None
        finally:
            conn.close()
    except Exception:
        pass

    # 2. Secondary: Backend API list lookup
    jobs, _ = fetch_jobs_from_db()
    for job in jobs:
        if job.id == job_id:
            return job
    return None
