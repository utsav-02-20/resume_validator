from typing import List, Tuple

from app.models import JobDetail, MultiResumeRankResponse, RankedCandidate
from app.services.advisor import compute_radar_and_tier
from app.services.ats_scorer import compute_ats_score
from app.services.matcher import compare_resume_with_job
from app.services.parser import extract_text_from_bytes, parse_resume_text


def rank_resumes_for_job(
    job: JobDetail,
    files: List[Tuple[str, bytes]],
) -> MultiResumeRankResponse:
    scored: List[RankedCandidate] = []

    for filename, content in files:
        raw_text = extract_text_from_bytes(filename, content)
        parsed = parse_resume_text(raw_text)
        ats = compute_ats_score(parsed, raw_text, job)
        match = compare_resume_with_job(parsed, raw_text, job)
        _, tier = compute_radar_and_tier(parsed, ats)

        rank_score = 0.65 * match.match_percentage + 0.35 * ats.total_score
        if match.cgpa_eligible is False:
            rank_score = max(0.0, rank_score - 12.0)

        scored.append(
            RankedCandidate(
                rank=0,
                filename=filename,
                candidate_name=parsed.name,
                email=parsed.email,
                ats_score=ats.total_score,
                match_percentage=match.match_percentage,
                overall_rank_score=round(rank_score, 1),
                cgpa=parsed.cgpa,
                cgpa_eligible=match.cgpa_eligible,
                matching_skills=match.matching_skills,
                missing_skills=match.missing_skills,
                readiness_tier=tier,
            )
        )

    scored.sort(key=lambda c: c.overall_rank_score, reverse=True)
    for idx, candidate in enumerate(scored, start=1):
        candidate.rank = idx

    avg_match = round(sum(c.match_percentage for c in scored) / max(1, len(scored)), 1)
    top_ats = max(scored, key=lambda c: c.ats_score) if scored else None
    eligible_count = sum(1 for c in scored if c.cgpa_eligible is not False)

    highlights = {
        "top_candidate": f"{scored[0].candidate_name} ({scored[0].overall_rank_score}%)" if scored else "-",
        "highest_ats": f"{top_ats.candidate_name} ({top_ats.ats_score}/100)" if top_ats else "-",
        "average_match": f"{avg_match}%",
        "cgpa_eligible_count": f"{eligible_count} / {len(scored)}",
    }

    return MultiResumeRankResponse(
        job=job,
        total_resumes=len(scored),
        rankings=scored,
        comparison_highlights=highlights,
    )
