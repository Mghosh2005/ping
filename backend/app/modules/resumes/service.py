import os
import re
import time
from typing import Any, Dict, List
import uuid

import fitz  # PyMuPDF
from sqlalchemy.orm import Session

from app.modules.integrations.ai_provider import llm_provider

KNOWN_SKILLS = [
    "Python", "TypeScript", "JavaScript", "React", "Next.js", "FastAPI", "Django",
    "Node.js", "SQL", "PostgreSQL", "pgvector", "Redis", "Celery", "Docker", "Kubernetes",
    "AWS", "GCP", "Azure", "Machine Learning", "Deep Learning", "NLP", "LLMs", "PyTorch",
    "TensorFlow", "Product Management", "Data Science", "Analytics", "Figma", "Go", "Rust",
    "Java", "C++", "GraphQL", "Tailwind CSS", "Financial Modeling", "Strategy", "B2B SaaS",
]

KNOWN_INTERESTS = [
    "Artificial Intelligence", "Generative AI", "Fintech", "Climate Tech", "Developer Tools",
    "Product Design", "Venture Capital", "Startups", "Robotics", "Healthcare AI",
    "Distributed Systems", "Open Source", "EdTech", "SaaS", "Growth", "Quantitative Finance",
]


def extract_pdf_text(file_path: str) -> str:
    doc = fitz.open(file_path)
    try:
        pages = [page.get_text("text") for page in doc]
        return "\n".join(pages).strip()
    finally:
        doc.close()


def parse_resume_with_ai(text: str, db: Session, user_id: uuid.UUID) -> Dict[str, Any]:
    started = time.perf_counter()
    system_prompt = (
        "You are a factual resume parser. Extract structured JSON from the resume text ONLY. "
        "Never invent or extrapolate unstated facts. Return a JSON object with keys: "
        "education (list of {institution, degree, graduation_year}), "
        "skills (list of strings), experience (list of {company, role, duration, summary}), "
        "internships (list of {company, role, duration, summary}), "
        "projects (list of {name, summary}), certifications (list of strings), "
        "achievements (list of strings), interests (list of strings)."
    )
    ai_result = llm_provider.chat_json(
        system_prompt=system_prompt,
        user_prompt=f"Resume text:\n{text[:12000]}",
        operation="resume_parse",
        db=db,
        user_id=user_id,
    )
    if ai_result and isinstance(ai_result, dict):
        return _normalize_parsed_payload(ai_result)

    parsed = _deterministic_resume_parse(text)
    llm_provider.log_local_ai_op(
        db=db,
        operation="resume_parse",
        user_id=user_id,
        input_len=len(text),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
    return parsed


def _normalize_parsed_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "education": raw.get("education") if isinstance(raw.get("education"), list) else [],
        "skills": [str(x) for x in (raw.get("skills") or [])][:40],
        "experience": raw.get("experience") if isinstance(raw.get("experience"), list) else [],
        "internships": raw.get("internships") if isinstance(raw.get("internships"), list) else [],
        "projects": raw.get("projects") if isinstance(raw.get("projects"), list) else [],
        "certifications": [str(x) for x in (raw.get("certifications") or [])][:20],
        "achievements": [str(x) for x in (raw.get("achievements") or [])][:20],
        "interests": [str(x) for x in (raw.get("interests") or [])][:20],
    }


def _deterministic_resume_parse(text: str) -> Dict[str, Any]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    lower_text = text.lower()

    skills = [s for s in KNOWN_SKILLS if re.search(r"\b" + re.escape(s.lower()) + r"\b", lower_text)]
    interests = [i for i in KNOWN_INTERESTS if i.lower() in lower_text]

    sections = _split_sections(lines)

    education: List[Dict[str, Any]] = []
    for line in sections.get("education", []):
        year_match = re.search(r"(19\d{2}|20[0-3]\d)", line)
        if any(k in line.lower() for k in ("university", "college", "institute", "school", "b.s", "b.tech", "m.s", "mba", "bachelor", "master")):
            education.append({
                "institution": line[:140],
                "degree": "",
                "graduation_year": int(year_match.group(1)) if year_match else None,
            })

    experience: List[Dict[str, Any]] = []
    for line in sections.get("experience", [])[:8]:
        if len(line) > 8:
            experience.append({"company": line[:100], "role": "", "duration": "", "summary": line[:240]})

    internships: List[Dict[str, Any]] = []
    for line in (sections.get("internships", []) + [l for l in lines if "intern" in l.lower()])[:6]:
        if len(line) > 8 and not any(i["summary"] == line[:240] for i in internships):
            internships.append({"company": line[:100], "role": "Intern", "duration": "", "summary": line[:240]})

    projects: List[Dict[str, Any]] = []
    for line in sections.get("projects", [])[:6]:
        if len(line) > 6:
            projects.append({"name": line[:80], "summary": line[:240]})

    certifications = [l[:160] for l in sections.get("certifications", [])[:8] if len(l) > 4]
    achievements = [l[:200] for l in sections.get("achievements", [])[:8] if len(l) > 4]

    # Also extract comma-separated skills from Skills section if present
    for line in sections.get("skills", []):
        for token in re.split(r"[,|•·/]+", line):
            t = token.strip()
            if 2 <= len(t) <= 35 and t not in skills and ":" not in t:
                skills.append(t)

    return {
        "education": education[:5],
        "skills": skills[:35],
        "experience": experience[:8],
        "internships": internships[:6],
        "projects": projects[:6],
        "certifications": certifications,
        "achievements": achievements,
        "interests": interests[:15],
    }


def _split_sections(lines: List[str]) -> Dict[str, List[str]]:
    headers = {
        "education": ("education", "academic"),
        "experience": ("experience", "work history", "employment"),
        "internships": ("internship", "internships"),
        "projects": ("projects", "key projects"),
        "skills": ("skills", "technical skills", "technologies"),
        "certifications": ("certifications", "licenses", "certificates"),
        "achievements": ("achievements", "awards", "honors"),
        "interests": ("interests", "activities", "extracurricular"),
    }
    result: Dict[str, List[str]] = {k: [] for k in headers}
    current = None
    for line in lines:
        clean = re.sub(r"[^a-z\s]", "", line.lower()).strip()
        matched_header = None
        if len(clean.split()) <= 4:
            for key, aliases in headers.items():
                if any(clean == alias or clean.startswith(alias) for alias in aliases):
                    matched_header = key
                    break
        if matched_header:
            current = matched_header
            continue
        if current:
            result[current].append(line)
    return result
