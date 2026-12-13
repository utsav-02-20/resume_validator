import io
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple
from pypdf import PdfReader

from app.models import ParsedResume


SKILL_SYNONYMS: Dict[str, str] = {
    "java": "Java",
    "core java": "Java",
    "spring": "Spring",
    "spring boot": "Spring Boot",
    "springboot": "Spring Boot",
    "hibernate": "Hibernate",
    "jpa": "JPA",
    "sql": "SQL",
    "mysql": "MySQL",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "redis": "Redis",
    "python": "Python",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "angular": "Angular",
    "vue": "Vue.js",
    "html": "HTML",
    "css": "CSS",
    "tailwind": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
    "node": "Node.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "express": "Express.js",
    "express.js": "Express.js",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "rest api": "REST API",
    "restful api": "REST API",
    "graphql": "GraphQL",
    "microservices": "Microservices",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "aws": "AWS",
    "amazon web services": "AWS",
    "azure": "Azure",
    "gcp": "GCP",
    "git": "Git",
    "github": "GitHub",
    "ci/cd": "CI/CD",
    "jenkins": "Jenkins",
    "linux": "Linux",
    "spark": "Spark",
    "apache spark": "Spark",
    "pyspark": "PySpark",
    "kafka": "Kafka",
    "hadoop": "Hadoop",
    "etl": "ETL",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scikit-learn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "spacy": "spaCy",
    "bert": "BERT",
    "nlp": "NLP",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "data structures": "Data Structures",
    "dsa": "DSA",
    "algorithms": "Algorithms",
    "oop": "OOP",
    "oops": "OOP",
    "system design": "System Design",
    "power bi": "Power BI",
    "tableau": "Tableau",
    "excel": "Excel",
    "junit": "JUnit",
}

CANONICAL_SKILLS = sorted(set(SKILL_SYNONYMS.values()))

ACTION_VERBS = {
    "architected", "automated", "built", "created", "debugged", "deployed",
    "designed", "developed", "engineered", "enhanced", "established", "executed",
    "implemented", "improved", "increased", "integrated", "launched", "led",
    "migrated", "modeled", "optimized", "orchestrated", "reduced", "refactored",
    "resolved", "scaled", "shipped", "spearheaded", "streamlined", "tested",
    "trained", "transformed",
}

SECTION_PATTERNS = {
    "education": re.compile(r"^(education|academic|academics|qualification)s?\b", re.I),
    "skills": re.compile(r"^(technical\s+skills|skills|core\s+competencies|tech\s+stack)\b", re.I),
    "experience": re.compile(r"^(experience|work\s+experience|internships?|employment)\b", re.I),
    "projects": re.compile(r"^(projects?|academic\s+projects?|personal\s+projects?)\b", re.I),
    "certifications": re.compile(r"^(certifications?|certificates?|licenses?|achievements?)\b", re.I),
    "summary": re.compile(r"^(summary|profile|objective|about\s+me)\b", re.I),
}


def canonicalize_skill(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw.strip().lower())
    if cleaned in SKILL_SYNONYMS:
        return SKILL_SYNONYMS[cleaned]
    return raw.strip()


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()
        if text:
            return text
        raise ValueError("Could not extract text from PDF (scanned image PDFs need OCR).")

    if lower.endswith(".docx"):
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs = []
        for para in root.iter():
            if para.tag.endswith("}p"):
                runs = [node.text for node in para.iter() if node.tag.endswith("}t") and node.text]
                if runs:
                    paragraphs.append("".join(runs))
        return "\n".join(paragraphs).strip()

    return content.decode("utf-8", errors="ignore").strip()


def _extract_cgpa(text: str) -> Optional[float]:
    patterns = [
        r"(?:cgpa|gpa)\s*[:\-]?\s*(\d(?:\.\d{1,2})?)\s*(?:/\s*10)?",
        r"(\d\.\d{1,2})\s*/\s*10\s*(?:cgpa|gpa)?",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = float(m.group(1))
            if 0.0 <= val <= 10.0:
                return val
    return None


def _split_sections(lines: List[str]) -> Tuple[Dict[str, List[str]], List[str]]:
    sections: Dict[str, List[str]] = {k: [] for k in SECTION_PATTERNS}
    detected: List[str] = []
    current: Optional[str] = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        matched_section = None
        if len(stripped) <= 45:
            cleaned_header = re.sub(r"[:\-|_]+$", "", stripped).strip()
            for sec_name, pat in SECTION_PATTERNS.items():
                if pat.match(cleaned_header):
                    matched_section = sec_name
                    break
        if matched_section:
            current = matched_section
            if matched_section not in detected:
                detected.append(matched_section)
            continue
        if current:
            sections[current].append(stripped)

    return sections, detected


def _extract_skills(text: str, skill_lines: List[str]) -> List[str]:
    found: List[str] = []
    seen_lower = set()

    def add_skill(canonical: str):
        key = canonical.lower()
        if key not in seen_lower:
            seen_lower.add(key)
            found.append(canonical)

    # Tokenize skill section explicitly first
    for line in skill_lines:
        clean_line = re.sub(r"^[A-Za-z &/]+:\s*", "", line)
        for token in re.split(r"[,|•;/]+", clean_line):
            tok = token.strip()
            if 1 <= len(tok) <= 32:
                mapped = SKILL_SYNONYMS.get(tok.lower())
                if mapped:
                    add_skill(mapped)

    # Scan full resume text against known taxonomy
    lower_text = text.lower()
    for alias, canonical in SKILL_SYNONYMS.items():
        if alias in {"c#", "c++"}:
            if alias in lower_text:
                add_skill(canonical)
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
        if re.search(pattern, lower_text):
            add_skill(canonical)

    return found


def _extract_name(lines: List[str], email: str) -> str:
    for line in lines[:6]:
        stripped = line.strip()
        if not stripped:
            continue
        if email and email.lower() in stripped.lower():
            continue
        if re.search(r"(@|http|linkedin|github|\+?\d[\d\s\-]{7,}|resume|curriculum)", stripped, re.I):
            continue
        if any(pat.match(stripped) for pat in SECTION_PATTERNS.values()):
            continue
        words = stripped.split()
        if 1 <= len(words) <= 5 and len(stripped) <= 50:
            return stripped
    return "Candidate"


def parse_resume_text(text: str) -> ParsedResume:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    email_match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)
    email = email_match.group(0) if email_match else ""

    phone_match = re.search(r"(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{3,5}\)?[\s\-]?)?\d{5}[\s\-]?\d{5}|\+?\d[\d\s\-]{8,14}\d", text)
    phone = phone_match.group(0).strip() if phone_match else ""

    name = _extract_name(lines, email)
    cgpa = _extract_cgpa(text)
    sections, detected = _split_sections(lines)
    skills = _extract_skills(text, sections["skills"])

    words = re.findall(r"\b\w+\b", text)
    lower_words = {w.lower() for w in words}
    verbs = sorted(ACTION_VERBS.intersection(lower_words))

    bullet_lines = [
        ln for ln in lines
        if ln.startswith(("-", "•", "*")) or any(ln.lower().startswith(v + " ") for v in ACTION_VERBS)
    ]
    quantified = sum(
        1 for ln in (bullet_lines or lines)
        if re.search(r"\b\d+(?:\.\d+)?\s*(?:%|\+|x|k|m|ms|s|users|requests|clients|lakhs?)?\b", ln, re.I)
        and ln not in sections["education"]
        and not re.search(r"\b20\d{2}\b", ln)
    )

    return ParsedResume(
        name=name,
        email=email,
        phone=phone,
        cgpa=cgpa,
        education=sections["education"][:6],
        skills=skills,
        experience=sections["experience"][:12],
        projects=sections["projects"][:12],
        certifications=sections["certifications"][:8],
        action_verbs=verbs,
        quantified_bullets=quantified,
        word_count=len(words),
        sections_detected=detected,
    )
