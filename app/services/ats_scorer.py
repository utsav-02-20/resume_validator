from typing import List, Optional
from app.models import ATSCriteriaScore, ATSScoreBreakdown, JobDetail, ParsedResume


def compute_ats_score(
    parsed: ParsedResume,
    raw_text: str,
    job: Optional[JobDetail] = None,
) -> ATSScoreBreakdown:
    tips: List[str] = []

    # 1. Keywords (max 30)
    skill_count = len(parsed.skills)
    base_kw = min(22, skill_count * 2)
    jd_bonus = 0
    if job and job.skills:
        resume_skills_lower = {s.lower() for s in parsed.skills}
        matched = sum(1 for s in job.skills if s.lower() in resume_skills_lower or s.lower() in raw_text.lower())
        jd_bonus = round(8 * (matched / max(1, len(job.skills))))
    else:
        jd_bonus = 8 if skill_count >= 8 else min(8, skill_count)
    kw_score = min(30, base_kw + jd_bonus)
    if kw_score < 22:
        tips.append("Add more role-specific technical skills and exact keywords from the job description.")

    # 2. Section completeness (max 25)
    sec_score = 0
    if parsed.email and parsed.phone:
        sec_score += 5
    elif parsed.email or parsed.phone:
        sec_score += 3
        tips.append("Include both a professional email address and phone number in your header.")
    else:
        tips.append("Missing email and phone contact details.")

    if parsed.education:
        sec_score += 5
    else:
        tips.append("Add a clearly labeled Education section with degree, college, and CGPA.")

    if parsed.skills:
        sec_score += 5
    else:
        tips.append("Add a dedicated Technical Skills section for ATS keyword parsing.")

    if parsed.experience or parsed.projects:
        sec_score += 7 if (parsed.experience and parsed.projects) else 5
    else:
        tips.append("Include Projects or Internship Experience with bullet points.")

    if parsed.certifications:
        sec_score += 3
    else:
        tips.append("Add relevant Certifications or coursework to boost completeness.")

    # 3. Action verbs & quantified impact (max 20)
    verb_pts = min(10, len(parsed.action_verbs) * 2)
    quant_pts = min(10, parsed.quantified_bullets * 3)
    verb_score = verb_pts + quant_pts
    if len(parsed.action_verbs) < 4:
        tips.append("Start bullet points with strong action verbs (Developed, Built, Optimized, Architected).")
    if parsed.quantified_bullets < 2:
        tips.append("Quantify impact with numbers (e.g., latency reduced by 35%, served 1,000+ users).")

    # 4. Formatting & parseability (max 15)
    fmt_score = 15
    if len(parsed.sections_detected) < 3:
        fmt_score -= 5
        tips.append("Use standard section headings: Education, Skills, Experience, Projects, Certifications.")
    non_ascii_ratio = sum(1 for ch in raw_text if ord(ch) > 127) / max(1, len(raw_text))
    if non_ascii_ratio > 0.08:
        fmt_score -= 4
        tips.append("Avoid fancy Unicode icons or tables that can confuse ATS parsers.")
    if not parsed.name or parsed.name == "Candidate":
        fmt_score -= 2
    fmt_score = max(0, fmt_score)

    # 5. Length (max 10)
    wc = parsed.word_count
    if 250 <= wc <= 750:
        len_score = 10
    elif 150 <= wc < 250 or 750 < wc <= 950:
        len_score = 7
        tips.append("Aim for 300–700 words so your resume fits cleanly on 1 concise page.")
    elif wc < 150:
        len_score = 4
        tips.append("Your resume is too brief; expand project descriptions and technical outcomes.")
    else:
        len_score = 5
        tips.append("Trim older or repetitive bullets to keep the resume concise (1 page for freshers).")

    criteria = [
        ATSCriteriaScore(
            name="Keywords",
            score=kw_score,
            max_score=30,
            feedback=f"{skill_count} technical skills detected",
        ),
        ATSCriteriaScore(
            name="Section Completeness",
            score=sec_score,
            max_score=25,
            feedback=f"Sections found: {', '.join(parsed.sections_detected) or 'basic text'}",
        ),
        ATSCriteriaScore(
            name="Action Verbs & Impact",
            score=verb_score,
            max_score=20,
            feedback=f"{len(parsed.action_verbs)} action verbs, {parsed.quantified_bullets} quantified bullets",
        ),
        ATSCriteriaScore(
            name="Formatting",
            score=fmt_score,
            max_score=15,
            feedback="Clean ATS-parseable structure" if fmt_score >= 12 else "Improve standard headings/formatting",
        ),
        ATSCriteriaScore(
            name="Length",
            score=len_score,
            max_score=10,
            feedback=f"{wc} words detected",
        ),
    ]

    total = sum(c.score for c in criteria)
    return ATSScoreBreakdown(total_score=total, criteria=criteria, tips=tips)
