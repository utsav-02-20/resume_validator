from pathlib import Path
from typing import List, Optional, Tuple
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.models import (
    JobDetail,
    MultiResumeRankResponse,
    PlacementReadinessResponse,
    ResumeAnalysisResponse,
)
from app.services.advisor import generate_advisory
from app.services.ats_scorer import compute_ats_score
from app.services.job_fetcher import fetch_job_by_id, fetch_jobs_from_db
from app.services.matcher import compare_resume_with_job
from app.services.parser import extract_text_from_bytes, parse_resume_text
from app.services.ranker import rank_resumes_for_job
from app.services.readiness import COMPANY_PROFILES, analyze_placement_readiness

app = FastAPI(
    title="PlaceMe AI Resume Analyzer",
    description="AI Resume Parsing, ATS Scoring, DB Job Matching, Recruiter Ranking & Placement Readiness Service",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.get("/", include_in_schema=False)
def serve_dashboard():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Dashboard UI not found")
    return FileResponse(index_file)


@app.get("/health")
def health():
    try:
        jobs, source = fetch_jobs_from_db()
        return {"status": "ok", "jobs_count": len(jobs), "job_source": source}
    except RuntimeError as exc:
        return {"status": "degraded", "error": str(exc)}


@app.get("/api/ai/jobs")
def list_db_jobs():
    try:
        jobs, source = fetch_jobs_from_db()
        return {"source": source, "jobs": jobs}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/ai/jobs/{job_id}", response_model=JobDetail)
def get_db_job(job_id: int):
    try:
        job = fetch_job_by_id(job_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found in DB")
    return job


@app.get("/api/ai/companies")
def list_companies():
    companies = list(COMPANY_PROFILES.keys())
    try:
        jobs, _ = fetch_jobs_from_db()
        for j in jobs:
            if j.company and j.company not in companies:
                companies.append(j.company)
    except RuntimeError:
        pass
    return {"companies": companies}


async def _resolve_resume_input(
    file: Optional[UploadFile],
    resume_text: Optional[str],
) -> Tuple[str, str]:
    if file is not None and file.filename:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        try:
            text = extract_text_from_bytes(file.filename, content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return file.filename, text

    if resume_text and resume_text.strip():
        return "pasted-resume.txt", resume_text.strip()

    raise HTTPException(status_code=400, detail="Upload a resume file (PDF/DOCX/TXT) or provide resume_text")


@app.post("/api/ai/analyze", response_model=ResumeAnalysisResponse)
async def analyze_resume(
    file: Optional[UploadFile] = File(default=None),
    resume_text: Optional[str] = Form(default=None),
    job_id: Optional[int] = Form(default=None),
    custom_jd: Optional[str] = Form(default=None),
    target_role: Optional[str] = Form(default=None),
):
    filename, raw_text = await _resolve_resume_input(file, resume_text)
    parsed = parse_resume_text(raw_text)

    job: Optional[JobDetail] = None
    if job_id is not None:
        try:
            job = fetch_job_by_id(job_id)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found in PlaceMe DB")
    elif custom_jd and custom_jd.strip():
        job = JobDetail(
            id=0,
            title=target_role or "Custom Role",
            company="Custom JD",
            description=custom_jd.strip(),
            skills=[s.strip() for s in custom_jd.split(",") if 1 <= len(s.strip()) <= 25][:10],
            skills_raw="",
            source="custom",
        )

    ats = compute_ats_score(parsed, raw_text, job)
    job_match = compare_resume_with_job(parsed, raw_text, job) if job else None
    advisory = generate_advisory(parsed, raw_text, ats, job, job_match, target_role)

    return ResumeAnalysisResponse(
        filename=filename,
        parsed_resume=parsed,
        ats_score=ats,
        job_match=job_match,
        **advisory,
    )


@app.post("/api/ai/compare-batch", response_model=MultiResumeRankResponse)
async def compare_batch_resumes(
    job_id: int = Form(...),
    files: List[UploadFile] = File(...),
):
    try:
        job = fetch_job_by_id(job_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found in PlaceMe DB")
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one resume file")

    loaded: List[Tuple[str, bytes]] = []
    for f in files:
        content = await f.read()
        if content:
            loaded.append((f.filename or "resume.pdf", content))
    if not loaded:
        raise HTTPException(status_code=400, detail="All uploaded files were empty")

    try:
        return rank_resumes_for_job(job, loaded)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/ai/readiness", response_model=PlacementReadinessResponse)
async def placement_readiness(
    company: str = Form(...),
    file: Optional[UploadFile] = File(default=None),
    resume_text: Optional[str] = Form(default=None),
):
    _, raw_text = await _resolve_resume_input(file, resume_text)
    return analyze_placement_readiness(company, raw_text)
