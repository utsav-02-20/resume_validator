import json
import re
from typing import Dict, List, Optional, Tuple
import httpx

from app.config import settings
from app.models import (
    ATSScoreBreakdown,
    BulletImprovement,
    CareerPathSuggestion,
    JobDetail,
    JobMatchResult,
    ParsedResume,
    ProjectRecommendation,
    RadarMetrics,
    SkillGapItem,
)

SKILL_LEARNING_TIPS: Dict[str, str] = {
    "AWS": "Practice EC2, S3, IAM, and deploy one full-stack project on AWS Free Tier.",
    "Docker": "Containerize your backend + database with a multi-stage Dockerfile and docker-compose.",
    "Kubernetes": "Learn Pods, Deployments, and Services using Minikube or kind.",
    "Spring Boot": "Build a REST API with Spring Data JPA, Spring Security JWT, and unit tests.",
    "Spring": "Master Spring Core DI, MVC controllers, and exception handling.",
    "Java": "Strengthen OOP, Collections, Streams, and concurrency fundamentals.",
    "React": "Build reusable hooks, state management, and performance-optimized SPAs.",
    "TypeScript": "Add strict interfaces, generics, and typed API clients to your React projects.",
    "SQL": "Practice joins, window functions, indexing, and query optimization on LeetCode/HackerRank.",
    "Spark": "Build a PySpark ETL pipeline processing partitioned Parquet datasets.",
    "Python": "Focus on clean idiomatic Python, data structures, and FastAPI/pandas ecosystems.",
    "System Design": "Study caching, load balancing, database sharding, and message queues.",
}

ROLE_PROJECTS: Dict[str, List[ProjectRecommendation]] = {
    "Frontend Developer": [
        ProjectRecommendation(
            title="Real-Time Collaborative Kanban & Analytics Board",
            role="Frontend Developer",
            tech_stack=["React", "TypeScript", "Tailwind CSS", "WebSockets"],
            impact_summary="Demonstrates state synchronization, optimistic UI updates, and accessibility.",
        ),
        ProjectRecommendation(
            title="E-Commerce Storefront with Performance Optimization",
            role="Frontend Developer",
            tech_stack=["React", "Next.js", "TypeScript", "REST API"],
            impact_summary="Highlights SSR/lazy-loading, Lighthouse >95 score, and cart/checkout flows.",
        ),
    ],
    "Backend Developer": [
        ProjectRecommendation(
            title="Distributed Rate-Limited URL & Job Queue Service",
            role="Backend Developer",
            tech_stack=["Java", "Spring Boot", "MySQL", "Redis", "Docker"],
            impact_summary="Showcases concurrency, JWT auth, caching, and containerized deployment.",
        ),
        ProjectRecommendation(
            title="Event-Driven Order & Notification Microservice",
            role="Backend Developer",
            tech_stack=["Java", "Spring Boot", "Kafka", "PostgreSQL"],
            impact_summary="Demonstrates async messaging, idempotency, and clean REST contracts.",
        ),
    ],
    "Data Analyst": [
        ProjectRecommendation(
            title="Placement & Hiring Funnel BI Dashboard",
            role="Data Analyst",
            tech_stack=["SQL", "Python", "Pandas", "Power BI"],
            impact_summary="Highlights cohort analysis, SQL window functions, and executive KPI storytelling.",
        ),
        ProjectRecommendation(
            title="Automated ETL & Anomaly Detection Pipeline",
            role="Data Analyst",
            tech_stack=["Python", "SQL", "Spark", "Airflow"],
            impact_summary="Shows end-to-end data cleaning, schema validation, and batch reporting.",
        ),
    ],
    "ML Engineer": [
        ProjectRecommendation(
            title="Semantic Resume-to-JD Matcher with BERT Embeddings",
            role="ML Engineer",
            tech_stack=["Python", "FastAPI", "BERT", "Scikit-learn", "Docker"],
            impact_summary="Demonstrates NLP pipelines, vector similarity, and production model serving.",
        ),
        ProjectRecommendation(
            title="Customer Churn Prediction & Explainability API",
            role="ML Engineer",
            tech_stack=["Python", "Scikit-learn", "XGBoost", "FastAPI"],
            impact_summary="Showcases feature engineering, cross-validation, and SHAP interpretability.",
        ),
    ],
}

INTERVIEW_QUESTION_BANK: Dict[str, List[str]] = {
    "Java": [
        "Explain how HashMap works internally in Java 8+ (buckets, hash collisions, treeification).",
        "What is the difference between Comparable and Comparator, and when do you use Streams vs loops?",
    ],
    "Spring Boot": [
        "How does Spring Boot auto-configuration work under the hood?",
        "Explain how JWT stateless authentication is wired in Spring Security FilterChain.",
    ],
    "SQL": [
        "Explain the difference between INNER JOIN, LEFT JOIN, and window functions like ROW_NUMBER() vs RANK().",
        "How do B-Tree indexes speed up SELECT queries, and when can an index hurt write performance?",
    ],
    "React": [
        "How does React reconciliation work, and when should you use useMemo/useCallback?",
        "Explain the useEffect cleanup lifecycle and how you prevent stale closures or infinite re-renders.",
    ],
    "TypeScript": [
        "What is the difference between `interface` and `type` in TypeScript, and how do generics improve API safety?",
    ],
    "Python": [
        "Explain Python's GIL, list comprehensions vs generators, and decorators with a practical use case.",
    ],
    "Spark": [
        "What is the difference between narrow and wide transformations in Apache Spark, and how do you handle data skew?",
    ],
    "Docker": [
        "How do multi-stage Docker builds reduce image size, and how do containers communicate on a Docker bridge network?",
    ],
    "AWS": [
        "How would you design a highly available 3-tier web app on AWS using ALB, EC2/ECS, and RDS?",
    ],
    "Machine Learning": [
        "How do you handle class imbalance, overfitting, and choose between precision, recall, and ROC-AUC?",
    ],
}

CAREER_PATHS: Dict[str, List[str]] = {
    "Web Development": ["React", "TypeScript", "JavaScript", "HTML", "CSS", "Node.js", "Spring Boot", "Java", "SQL", "REST API", "Docker"],
    "Data Science": ["Python", "SQL", "Pandas", "NumPy", "Scikit-learn", "Spark", "Power BI", "Tableau", "Machine Learning"],
    "DevOps": ["Docker", "Kubernetes", "AWS", "Azure", "GCP", "Linux", "CI/CD", "Jenkins", "Git", "Python"],
    "AI/ML": ["Python", "Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "NLP", "BERT", "spaCy", "Scikit-learn", "FastAPI"],
}


def infer_role(job: Optional[JobDetail], target_role: Optional[str]) -> str:
    if target_role and target_role in ROLE_PROJECTS:
        return target_role
    if job:
        text = f"{job.title} {job.description} {job.skills_raw}".lower()
        if any(k in text for k in ["frontend", "react", "angular", "ui"]):
            return "Frontend Developer"
        if any(k in text for k in ["ml", "machine learning", "ai", "nlp"]):
            return "ML Engineer"
        if any(k in text for k in ["data", "spark", "analyst", "etl", "bi"]):
            return "Data Analyst"
    return "Backend Developer"


def build_skill_gaps(job_match: Optional[JobMatchResult], parsed: ParsedResume) -> List[SkillGapItem]:
    if job_match and job_match.missing_skills:
        return [
            SkillGapItem(
                skill=sk,
                priority="High" if idx < 2 else "Medium",
                recommendation=SKILL_LEARNING_TIPS.get(
                    sk, f"Build a focused mini-project and solve interview problems using {sk}."
                ),
            )
            for idx, sk in enumerate(job_match.missing_skills)
        ]

    # General placement gap check if no JD missing skills
    recommended = ["DSA", "SQL", "Docker", "AWS", "Git"]
    have = {s.lower() for s in parsed.skills}
    gaps = [s for s in recommended if s.lower() not in have][:3]
    return [
        SkillGapItem(
            skill=sk,
            priority="Medium",
            recommendation=SKILL_LEARNING_TIPS.get(sk, f"Strengthen practical hands-on experience with {sk}."),
        )
        for sk in gaps
    ]


def build_bullet_improvements(parsed: ParsedResume, raw_text: str) -> List[BulletImprovement]:
    candidates = parsed.experience + parsed.projects
    if not candidates:
        candidates = [ln.strip() for ln in raw_text.splitlines() if len(ln.strip()) > 12]

    weak_patterns = [
        (re.compile(r"\b(worked on|helped with|made|did|created)\b.*\b(website|web\s*app|frontend|portal)\b", re.I),
         "Developed a responsive web application serving 1,000+ users, cutting page load latency by 35%.",
         "Replaced passive phrasing with an action verb and measurable user/performance impact."),
        (re.compile(r"\b(worked on|built|made|did)\b.*\b(api|backend|server|database|sql)\b", re.I),
         "Engineered RESTful backend APIs with indexed SQL queries, reducing p95 response time by 40%.",
         "Specified architectural ownership and quantified backend latency improvement."),
        (re.compile(r"\b(worked on|did|made)\b.*\b(ml|model|data|analysis|dashboard)\b", re.I),
         "Trained and evaluated an ML/analytics pipeline across 50k+ records, improving prediction accuracy by 14%.",
         "Added dataset scale and concrete evaluation metric."),
    ]

    improvements: List[BulletImprovement] = []
    for line in candidates:
        clean = line.lstrip("-•* ").strip()
        if len(clean) < 10 or len(clean) > 140:
            continue
        for pat, rewrite, reason in weak_patterns:
            if pat.search(clean) and not re.search(r"\d+%|\d+\+", clean):
                improvements.append(BulletImprovement(original=clean, improved=rewrite, reason=reason))
                break
        if len(improvements) >= 3:
            break

    if not improvements:
        for line in candidates:
            clean = line.lstrip("-•* ").strip()
            if 12 <= len(clean) <= 120 and not re.search(r"\d+%|\d+\+", clean):
                improvements.append(
                    BulletImprovement(
                        original=clean,
                        improved=f"Engineered and delivered {clean[0].lower() + clean[1:].rstrip('.')} achieving 30% faster execution for 500+ users.",
                        reason="Added strong action verb and quantified outcome for ATS & recruiter impact.",
                    )
                )
            if len(improvements) >= 2:
                break

    if not improvements:
        improvements.append(
            BulletImprovement(
                original="Worked on website",
                improved="Developed a responsive web application serving 1,000+ users.",
                reason="Example template: replace vague verbs with action verbs + concrete metrics.",
            )
        )
    return improvements


def build_summary(parsed: ParsedResume, role: str, job: Optional[JobDetail]) -> str:
    top_skills = ", ".join(parsed.skills[:5]) or "full-stack software development"
    target = f"{job.title} role at {job.company}" if job else f"{role} roles"
    exp_phrase = (
        f"{len(parsed.projects)} technical project(s)" if parsed.projects else "hands-on engineering projects"
    )
    cgpa_phrase = f" (CGPA {parsed.cgpa}/10)" if parsed.cgpa else ""
    return (
        f"Computer Science candidate{cgpa_phrase} skilled in {top_skills}, with {exp_phrase} "
        f"focused on building scalable, production-ready applications. Seeking to contribute strong "
        f"problem-solving and engineering fundamentals to {target}."
    )


def compute_radar_and_tier(parsed: ParsedResume, ats: ATSScoreBreakdown) -> Tuple[RadarMetrics, str]:
    skills_score = min(100, 25 + len(parsed.skills) * 7)
    exp_score = min(100, 20 + len(parsed.experience) * 18) if parsed.experience else 25
    proj_score = min(100, 25 + len(parsed.projects) * 16 + parsed.quantified_bullets * 8) if parsed.projects else 20
    edu_score = 85 if (parsed.education and parsed.cgpa and parsed.cgpa >= 7.5) else (70 if parsed.education else 30)
    cert_score = min(100, 20 + len(parsed.certifications) * 25) if parsed.certifications else 20

    radar = RadarMetrics(
        skills=skills_score,
        experience=exp_score,
        projects=proj_score,
        education=edu_score,
        certifications=cert_score,
    )

    composite = 0.55 * ats.total_score + 0.45 * (
        (skills_score + exp_score + proj_score + edu_score + cert_score) / 5.0
    )
    if composite >= 75:
        tier = "Job Ready"
    elif composite >= 50:
        tier = "Intermediate"
    else:
        tier = "Beginner"
    return radar, tier


def build_interview_questions(parsed: ParsedResume, job: Optional[JobDetail]) -> List[str]:
    pool: List[str] = []
    target_skills = list(parsed.skills)
    if job:
        for sk in job.skills:
            if sk not in target_skills:
                target_skills.append(sk)

    for sk in target_skills:
        for bank_key, qs in INTERVIEW_QUESTION_BANK.items():
            if bank_key.lower() == sk.lower():
                for q in qs:
                    if q not in pool:
                        pool.append(q)

    if parsed.projects:
        pool.append(
            f"Walk through the architecture, database schema, and hardest bottleneck you solved in your project: '{parsed.projects[0][:80]}'."
        )
    if not pool:
        pool.extend([
            "Explain time and space complexity trade-offs in your most recent project.",
            "How would you design a scalable REST API with authentication and pagination?",
        ])
    return pool[:6]


def build_career_paths(parsed: ParsedResume) -> List[CareerPathSuggestion]:
    have = {s.lower(): s for s in parsed.skills}
    suggestions: List[CareerPathSuggestion] = []
    for path, stack in CAREER_PATHS.items():
        matched = [s for s in stack if s.lower() in have]
        missing = [s for s in stack if s.lower() not in have][:4]
        fit = round(100 * len(matched) / len(stack))
        suggestions.append(
            CareerPathSuggestion(
                path=path,
                fit_score=fit,
                matching_skills=matched,
                next_skills_to_learn=missing,
            )
        )
    suggestions.sort(key=lambda x: x.fit_score, reverse=True)
    return suggestions


def _try_llm_enrichment(
    raw_text: str,
    job: Optional[JobDetail],
    role: str,
) -> Optional[dict]:
    """Optional Gemini / OpenAI / Groq JSON enrichment when API keys are configured."""
    prompt = (
        f"Analyze this student resume for target role '{role}'"
        + (f" and job '{job.title} at {job.company} (skills: {job.skills_raw}, desc: {job.description})'" if job else "")
        + ". Return STRICT JSON with keys: "
        "summary (string, 2-3 sentences), "
        "bullet_improvements (list of {original, improved, reason}, max 3), "
        "interview_questions (list of 5 concise technical questions). "
        f"Resume:\n{raw_text[:4500]}"
    )

    try:
        if settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            resp = httpx.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                data = json.loads(text)
                data["_provider"] = f"gemini:{settings.gemini_model}"
                return data

        if settings.openai_api_key:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": settings.openai_model,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"]
                data = json.loads(text)
                data["_provider"] = f"openai:{settings.openai_model}"
                return data

        if settings.groq_api_key:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                json={
                    "model": settings.groq_model,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"]
                data = json.loads(text)
                data["_provider"] = f"groq:{settings.groq_model}"
                return data
    except Exception:
        return None
    return None


def generate_advisory(
    parsed: ParsedResume,
    raw_text: str,
    ats: ATSScoreBreakdown,
    job: Optional[JobDetail] = None,
    job_match: Optional[JobMatchResult] = None,
    target_role: Optional[str] = None,
) -> dict:
    role = infer_role(job, target_role)
    skill_gaps = build_skill_gaps(job_match, parsed)
    bullet_improvements = build_bullet_improvements(parsed, raw_text)
    project_recs = ROLE_PROJECTS.get(role, ROLE_PROJECTS["Backend Developer"])
    generated_summary = build_summary(parsed, role, job)
    radar_metrics, readiness_tier = compute_radar_and_tier(parsed, ats)
    interview_questions = build_interview_questions(parsed, job)
    career_paths = build_career_paths(parsed)
    ai_provider = "deterministic-nlp"

    llm_data = _try_llm_enrichment(raw_text, job, role)
    if llm_data:
        ai_provider = llm_data.get("_provider", "llm")
        if isinstance(llm_data.get("summary"), str) and llm_data["summary"].strip():
            generated_summary = llm_data["summary"].strip()
        if isinstance(llm_data.get("bullet_improvements"), list) and llm_data["bullet_improvements"]:
            try:
                bullet_improvements = [BulletImprovement(**b) for b in llm_data["bullet_improvements"][:3]]
            except Exception:
                pass
        if isinstance(llm_data.get("interview_questions"), list) and llm_data["interview_questions"]:
            interview_questions = [str(q) for q in llm_data["interview_questions"][:6]]

    return {
        "skill_gaps": skill_gaps,
        "bullet_improvements": bullet_improvements,
        "project_recommendations": project_recs,
        "generated_summary": generated_summary,
        "radar_metrics": radar_metrics,
        "readiness_tier": readiness_tier,
        "interview_questions": interview_questions,
        "career_paths": career_paths,
        "ai_provider": ai_provider,
    }
