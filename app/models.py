from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class JobDetail(BaseModel):
    id: int
    title: str
    company: str
    description: str = ""
    skills: List[str] = Field(default_factory=list)
    skills_raw: str = ""
    min_cgpa: Optional[float] = None
    ctc_lakhs: Optional[int] = None
    posted_at: Optional[str] = None
    source: str = "mysql"  # mysql | backend_api | custom


class ParsedResume(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    cgpa: Optional[float] = None
    education: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    experience: List[str] = Field(default_factory=list)
    projects: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    action_verbs: List[str] = Field(default_factory=list)
    quantified_bullets: int = 0
    word_count: int = 0
    sections_detected: List[str] = Field(default_factory=list)


class ATSCriteriaScore(BaseModel):
    name: str
    score: int
    max_score: int
    feedback: str


class ATSScoreBreakdown(BaseModel):
    total_score: int
    criteria: List[ATSCriteriaScore]
    tips: List[str] = Field(default_factory=list)


class JobMatchResult(BaseModel):
    job: JobDetail
    match_percentage: float
    skill_match_percentage: float
    semantic_similarity: float
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    absent_keywords: List[str] = Field(default_factory=list)
    cgpa_eligible: Optional[bool] = None
    cgpa_note: str = ""


class BulletImprovement(BaseModel):
    original: str
    improved: str
    reason: str


class SkillGapItem(BaseModel):
    skill: str
    priority: str
    recommendation: str


class ProjectRecommendation(BaseModel):
    title: str
    role: str
    tech_stack: List[str]
    impact_summary: str


class CareerPathSuggestion(BaseModel):
    path: str
    fit_score: int
    matching_skills: List[str]
    next_skills_to_learn: List[str]


class RadarMetrics(BaseModel):
    skills: int
    experience: int
    projects: int
    education: int
    certifications: int


class ResumeAnalysisResponse(BaseModel):
    filename: str
    parsed_resume: ParsedResume
    ats_score: ATSScoreBreakdown
    job_match: Optional[JobMatchResult] = None
    skill_gaps: List[SkillGapItem] = Field(default_factory=list)
    bullet_improvements: List[BulletImprovement] = Field(default_factory=list)
    project_recommendations: List[ProjectRecommendation] = Field(default_factory=list)
    generated_summary: str = ""
    radar_metrics: RadarMetrics
    readiness_tier: str  # Beginner | Intermediate | Job Ready
    interview_questions: List[str] = Field(default_factory=list)
    career_paths: List[CareerPathSuggestion] = Field(default_factory=list)
    ai_provider: str = "deterministic-nlp"


class RankedCandidate(BaseModel):
    rank: int
    filename: str
    candidate_name: str
    email: str
    ats_score: int
    match_percentage: float
    overall_rank_score: float
    cgpa: Optional[float] = None
    cgpa_eligible: Optional[bool] = None
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    readiness_tier: str


class MultiResumeRankResponse(BaseModel):
    job: JobDetail
    total_resumes: int
    rankings: List[RankedCandidate]
    comparison_highlights: Dict[str, str] = Field(default_factory=dict)


class RoadmapWeek(BaseModel):
    week: str
    focus: str
    tasks: List[str]


class PlacementReadinessResponse(BaseModel):
    company: str
    matched_db_jobs: List[JobDetail] = Field(default_factory=list)
    parsed_resume: ParsedResume
    ats_score: int
    estimated_readiness_percentage: float
    readiness_tier: str
    matching_skills: List[str] = Field(default_factory=list)
    skill_gap: List[SkillGapItem] = Field(default_factory=list)
    missing_projects: List[ProjectRecommendation] = Field(default_factory=list)
    interview_roadmap: List[RoadmapWeek] = Field(default_factory=list)
    radar_metrics: RadarMetrics
