import re
from typing import List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models import JobDetail, JobMatchResult, ParsedResume
from app.services.parser import canonicalize_skill


STOPWORDS = {
    "and", "the", "for", "with", "that", "this", "from", "will", "have", "are",
    "you", "your", "our", "using", "into", "role", "work", "good", "strong",
    "knowledge", "experience", "ability", "required", "preferred", "plus",
}


def _skill_present_in_resume(job_skill: str, parsed: ParsedResume, raw_text: str) -> bool:
    canon_job = canonicalize_skill(job_skill).lower()
    raw_job = job_skill.strip().lower()
    resume_skills_lower = {s.lower() for s in parsed.skills}

    if canon_job in resume_skills_lower or raw_job in resume_skills_lower:
        return True

    # Handle composite relationships e.g. job asks "spring" and resume has "Spring Boot", or "sql" and "MySQL"
    if raw_job == "spring" and "spring boot" in resume_skills_lower:
        return True
    if raw_job == "sql" and any(db in resume_skills_lower for db in {"mysql", "postgresql", "sql"}):
        return True

    pattern = r"(?<![a-z0-9])" + re.escape(raw_job) + r"(?![a-z0-9])"
    return bool(re.search(pattern, raw_text.lower()))


def _compute_tfidf_similarity(resume_text: str, job: JobDetail) -> float:
    job_text = f"{job.title} {job.company} {job.description} {' '.join(job.skills)}".strip()
    if not resume_text.strip() or not job_text:
        return 0.0
    vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    try:
        mat = vec.fit_transform([resume_text, job_text])
        sim = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
        return round(min(100.0, sim * 165.0), 1)  # scaled for short PlaceMe JD descriptions
    except ValueError:
        return 0.0


def _extract_absent_keywords(job: JobDetail, raw_text: str, missing_skills: List[str]) -> List[str]:
    text_lower = raw_text.lower()
    absent: List[str] = list(missing_skills)
    seen = {s.lower() for s in absent}

    desc_tokens = re.findall(r"[A-Za-z][A-Za-z0-9+#.\-]{2,}", f"{job.title} {job.description}")
    for tok in desc_tokens:
        low = tok.lower()
        if low in STOPWORDS or low in seen:
            continue
        if not re.search(r"(?<![a-z0-9])" + re.escape(low) + r"(?![a-z0-9])", text_lower):
            seen.add(low)
            absent.append(tok)
    return absent[:12]


def compare_resume_with_job(parsed: ParsedResume, raw_text: str, job: JobDetail) -> JobMatchResult:
    matching_skills: List[str] = []
    missing_skills: List[str] = []

    for skill in job.skills:
        display = canonicalize_skill(skill)
        if _skill_present_in_resume(skill, parsed, raw_text):
            matching_skills.append(display)
        else:
            missing_skills.append(display)

    if job.skills:
        skill_pct = round(100.0 * len(matching_skills) / len(job.skills), 1)
    else:
        skill_pct = 0.0

    semantic_pct = _compute_tfidf_similarity(raw_text, job)

    if job.skills:
        overall_match = round(0.70 * skill_pct + 0.30 * semantic_pct, 1)
    else:
        overall_match = semantic_pct

    cgpa_eligible = None
    cgpa_note = "Job has no minimum CGPA cutoff."
    if job.min_cgpa is not None:
        if parsed.cgpa is None:
            cgpa_eligible = None
            cgpa_note = f"Job requires >= {job.min_cgpa} CGPA (CGPA not detected on resume)."
        elif parsed.cgpa >= job.min_cgpa:
            cgpa_eligible = True
            cgpa_note = f"Eligible: resume CGPA {parsed.cgpa} meets minimum {job.min_cgpa}."
        else:
            cgpa_eligible = False
            cgpa_note = f"Below cutoff: resume CGPA {parsed.cgpa} < required {job.min_cgpa}."

    absent_keywords = _extract_absent_keywords(job, raw_text, missing_skills)

    return JobMatchResult(
        job=job,
        match_percentage=min(100.0, overall_match),
        skill_match_percentage=skill_pct,
        semantic_similarity=semantic_pct,
        matching_skills=matching_skills,
        missing_skills=missing_skills,
        absent_keywords=absent_keywords,
        cgpa_eligible=cgpa_eligible,
        cgpa_note=cgpa_note,
    )
