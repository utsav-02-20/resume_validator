from typing import Dict, List

from app.models import (
    PlacementReadinessResponse,
    ProjectRecommendation,
    RoadmapWeek,
    SkillGapItem,
)
from app.services.advisor import SKILL_LEARNING_TIPS, compute_radar_and_tier
from app.services.ats_scorer import compute_ats_score
from app.services.job_fetcher import fetch_jobs_from_db
from app.services.parser import parse_resume_text


COMPANY_PROFILES: Dict[str, dict] = {
    "Amazon": {
        "required_skills": ["Java", "Python", "Data Structures", "Algorithms", "SQL", "AWS", "System Design", "OOP"],
        "dsa_focus": "Graphs, Trees, DP, Sliding Window, and Leadership Principles (STAR stories)",
        "projects": [
            ProjectRecommendation(
                title="Fault-Tolerant Distributed Cache or URL Shortener",
                role="SDE-1",
                tech_stack=["Java", "Spring Boot", "Redis", "AWS", "Docker"],
                impact_summary="Demonstrates scale, latency metrics, and Amazon Ownership/Bias for Action.",
            ),
            ProjectRecommendation(
                title="Serverless Image/Document Processing Pipeline",
                role="Cloud / SDE",
                tech_stack=["Python", "AWS", "Docker", "SQL"],
                impact_summary="Shows cloud-native event processing and automated testing.",
            ),
        ],
    },
    "Microsoft": {
        "required_skills": ["C++", "Java", "Python", "Data Structures", "Algorithms", "SQL", "System Design", "Azure"],
        "dsa_focus": "Arrays, Linked Lists, Trees, Recursion/Backtracking, and clean modular LLD",
        "projects": [
            ProjectRecommendation(
                title="Real-Time Collaborative Code/Notes Workspace",
                role="SDE",
                tech_stack=["TypeScript", "React", "Node.js", "WebSockets", "Azure"],
                impact_summary="Highlights clean architecture, low-latency sync, and automated test coverage.",
            ),
            ProjectRecommendation(
                title="AI-Powered Semantic Document Search Engine",
                role="Applied AI / SDE",
                tech_stack=["Python", "FastAPI", "BERT", "Docker"],
                impact_summary="Demonstrates practical NLP retrieval and production API design.",
            ),
        ],
    },
    "TCS": {
        "required_skills": ["Java", "Python", "SQL", "OOP", "HTML", "CSS", "Git"],
        "dsa_focus": "TCS NQT Aptitude, Strings, Arrays, Number Theory, and SQL Queries",
        "projects": [
            ProjectRecommendation(
                title="Campus Placement & Attendance Management Portal",
                role="Software Engineer",
                tech_stack=["Java", "Spring Boot", "MySQL", "React"],
                impact_summary="Demonstrates end-to-end CRUD, authentication, and relational DB modeling.",
            ),
        ],
    },
    "Infosys": {
        "required_skills": ["Java", "Spring", "SQL", "OOP", "REST API", "Git"],
        "dsa_focus": "Core Java, Spring Boot microservices, SQL joins, and medium DSA problems",
        "projects": [
            ProjectRecommendation(
                title="Microservices Banking / Inventory API",
                role="SDE-1 Backend",
                tech_stack=["Java", "Spring Boot", "MySQL", "Docker", "JUnit"],
                impact_summary="Directly aligns with Infosys SDE-1 Spring Boot microservices JD.",
            ),
        ],
    },
    "ZS Associates": {
        "required_skills": ["React", "TypeScript", "CSS", "JavaScript", "SQL", "REST API"],
        "dsa_focus": "Frontend state/DOM puzzles, SQL case studies, guesstimates, and UI architecture",
        "projects": [
            ProjectRecommendation(
                title="Healthcare Analytics Interactive Dashboard",
                role="Frontend Engineer",
                tech_stack=["React", "TypeScript", "CSS", "REST API"],
                impact_summary="Matches ZS Associates React + TypeScript UI engineering bar.",
            ),
        ],
    },
    "Deloitte": {
        "required_skills": ["Python", "SQL", "Spark", "ETL", "Pandas", "AWS"],
        "dsa_focus": "SQL window functions, PySpark transformations, data modeling, and case interviews",
        "projects": [
            ProjectRecommendation(
                title="PySpark Lakehouse ETL & Data Quality Engine",
                role="Data Engineer",
                tech_stack=["Python", "Spark", "SQL", "Docker"],
                impact_summary="Directly proves Python + SQL + Spark readiness for Deloitte Data Engineer.",
            ),
        ],
    },
}


def analyze_placement_readiness(company: str, raw_text: str) -> PlacementReadinessResponse:
    # Normalize company lookup (case-insensitive)
    canonical_company = next(
        (c for c in COMPANY_PROFILES if c.lower() == company.strip().lower()),
        company.strip() or "Infosys",
    )
    profile = COMPANY_PROFILES.get(
        canonical_company,
        {
            "required_skills": ["Java", "Python", "SQL", "Data Structures", "Git", "Docker"],
            "dsa_focus": "Arrays, Strings, Trees, SQL queries, and system design basics",
            "projects": COMPANY_PROFILES["Infosys"]["projects"],
        },
    )

    # Fetch live DB jobs and filter for target company
    try:
        all_jobs, _ = fetch_jobs_from_db()
    except RuntimeError:
        all_jobs = []
    company_jobs = [j for j in all_jobs if canonical_company.lower() in j.company.lower()]

    required_skills = list(profile["required_skills"])
    for job in company_jobs:
        for sk in job.skills:
            if sk.lower() not in {r.lower() for r in required_skills}:
                required_skills.append(sk)

    parsed = parse_resume_text(raw_text)
    ats = compute_ats_score(parsed, raw_text, company_jobs[0] if company_jobs else None)
    radar, _ = compute_radar_and_tier(parsed, ats)

    have_lower = {s.lower() for s in parsed.skills}
    raw_lower = raw_text.lower()
    matching: List[str] = []
    missing_gaps: List[SkillGapItem] = []

    for sk in required_skills:
        if sk.lower() in have_lower or sk.lower() in raw_lower or (sk.lower() == "spring" and "spring boot" in have_lower):
            matching.append(sk)
        else:
            missing_gaps.append(
                SkillGapItem(
                    skill=sk,
                    priority="High" if len(missing_gaps) < 3 else "Medium",
                    recommendation=SKILL_LEARNING_TIPS.get(
                        sk, f"Complete hands-on practice and 1 mini-project demonstrating {sk}."
                    ),
                )
            )

    skill_pct = 100.0 * len(matching) / max(1, len(required_skills))
    readiness_pct = round(min(100.0, 0.55 * skill_pct + 0.45 * ats.total_score), 1)
    tier = "Job Ready" if readiness_pct >= 75 else ("Intermediate" if readiness_pct >= 50 else "Beginner")

    top_gaps = ", ".join(g.skill for g in missing_gaps[:3]) or "mock system design & behavioral rounds"
    roadmap = [
        RoadmapWeek(
            week="Week 1",
            focus="ATS Resume Polish & Core Skill Closure",
            tasks=[
                f"Close priority skill gaps: {top_gaps}.",
                "Rewrite weak project bullets with quantified latency/user/accuracy metrics.",
            ],
        ),
        RoadmapWeek(
            week="Week 2",
            focus=f"{canonical_company} DSA & SQL Drilling",
            tasks=[
                f"Focus areas: {profile['dsa_focus']}.",
                "Solve 25 timed medium problems + 15 SQL join/window-function queries.",
            ],
        ),
        RoadmapWeek(
            week="Week 3",
            focus="Capstone Project & System Architecture",
            tasks=[
                f"Build or upgrade project: {profile['projects'][0].title}.",
                "Prepare 3-minute architecture walkthroughs + trade-off explanations.",
            ],
        ),
        RoadmapWeek(
            week="Week 4",
            focus="Mock Interviews & Company-Specific Rounds",
            tasks=[
                f"Complete 2 full mock technical + HR rounds tailored to {canonical_company}.",
                "Review CS fundamentals (OS, DBMS, CN, OOP) and STAR behavioral stories.",
            ],
        ),
    ]

    return PlacementReadinessResponse(
        company=canonical_company,
        matched_db_jobs=company_jobs,
        parsed_resume=parsed,
        ats_score=ats.total_score,
        estimated_readiness_percentage=readiness_pct,
        readiness_tier=tier,
        matching_skills=matching,
        skill_gap=missing_gaps,
        missing_projects=profile["projects"],
        interview_roadmap=roadmap,
        radar_metrics=radar,
    )
