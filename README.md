# PlaceMe AI Resume Analyzer (`ai-service`)

Standalone FastAPI + NLP service integrated with PlaceMe's `backend/` and `frontend/`.

It connects directly to PlaceMe's MySQL `jobs` table (with fallback to `GET /api/jobs` on the Spring Boot backend) to fetch live job details and compare them against uploaded resumes.

---

## Features Included

- **Resume Parsing:** Extracts Name, Email, Phone, CGPA, Education, Skills, Experience, Projects, and Certifications from PDF, DOCX, or TXT.
- **DB Job Fetcher:** Queries PlaceMe's MySQL `jobs` table (`id`, `title`, `company`, `description`, `skills`, `min_cgpa`, `ctc_lakhs`, `posted_at`) via `pymysql`, or falls back to `GET /api/jobs` on the Spring Boot backend.
- **ATS Score Generator (0–100):** Scores Keywords, Section Completeness, Action Verbs & Impact, Formatting, and Length.
- **DB Job Comparison:** Fetches `Job` (`title`, `company`, `description`, `skills`, `min_cgpa`, `ctc_lakhs`) from PlaceMe's MySQL `jobs` table and calculates match %, matching skills, missing skills, absent keywords, and CGPA eligibility.
- **AI Advisor:** Skill gap analysis, bullet-point rewriter, role-based project recommendations, resume summary generator, interview question generator, and career path fit (`Web Development`, `Data Science`, `DevOps`, `AI/ML`). Supports optional `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `GROQ_API_KEY` with a built-in deterministic NLP fallback.
- **Analytics Dashboard:** Radar chart (`Skills`, `Experience`, `Projects`, `Education`, `Certifications`) and Industry Readiness (`Beginner`, `Intermediate`, `Job Ready`).
- **Multi-Resume Comparison & Ranker:** Upload multiple resumes against any DB job to rank candidates.
- **Placement Readiness Analyzer:** Company-specific readiness % + 4-week roadmap for Amazon, Microsoft, TCS, Infosys, ZS Associates, and Deloitte.

---

## Running Locally

```powershell
cd ai-service
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

Open:
- Dashboard UI: `http://localhost:8001`
- Swagger API Docs: `http://localhost:8001/docs`

## Running with Docker Compose (without editing root `docker-compose.yml`)

From the `PlaceMe/` root directory:

```bash
docker compose -f docker-compose.yml -f ai-service/docker-compose.ai.yml up --build
```
