import random
from typing import List
import uuid

from sqlalchemy.orm import Session

from app.models.professional import (
    Professional,
    ProfessionalEmbedding,
    ProfessionalInterest,
    ProfessionalSkill,
    ProfessionalSource,
)
from app.modules.integrations.ai_provider import embedding_provider

FIRST_NAMES = [
    "Aarav", "Elena", "Marcus", "Priya", "Liam", "Sofia", "Noah", "Maya", "Ethan", "Chloe",
    "Rohan", "Hannah", "Lucas", "Zara", "Daniel", "Ananya", "Julian", "Nadia", "Samuel", "claire",
    "Kabir", "Tessa", "Owen", "Mei", "Adrian", "Fatima", "Caleb", "Sienna", "Dev", "Amara",
]
LAST_NAMES = [
    "Patel", "Rostova", "Vance", "Nair", "Chen", "Alvarez", "Kim", "Brooks", "Okafor", "Lindqvist",
    "Sharma", "Mercer", "Tanaka", "Hassan", "Foster", "Kowalski", "Rivera", "Bhat", "Park", "Bennett",
]
COMPANIES = [
    ("Stripe", "Fintech"), ("Anthropic", "Artificial Intelligence"), ("Linear", "Developer Tools"),
    ("Notion", "Productivity SaaS"), ("Databricks", "Data & AI"), ("Figma", "Design Software"),
    ("Vercel", "Cloud Infrastructure"), ("OpenAI", "Artificial Intelligence"), ("Ramp", "Fintech"),
    ("Scale AI", "Artificial Intelligence"), ("Plaid", "Fintech"), ("Retool", "Developer Tools"),
    ("Brex", "Fintech"), ("Supabase", "Developer Tools"), ("Modal", "Cloud Infrastructure"),
]
ROLES = [
    "Senior Software Engineer", "Staff ML Engineer", "Product Manager", "Founding Engineer",
    "AI Research Engineer", "Growth Product Manager", "Solutions Architect", "Engineering Manager",
    "Data Scientist", "Developer Advocate", "Design Engineer", "Venture Associate",
]
UNIVERSITIES = [
    "Stanford University", "UC Berkeley", "MIT", "Carnegie Mellon University",
    "University of Waterloo", "Georgia Tech", "University of Michigan", "Harvard University",
    "Columbia University", "IIT Bombay", "University of Washington", "UT Austin",
]
LOCATIONS = [
    "San Francisco, CA", "New York, NY", "Seattle, WA", "Austin, TX",
    "Boston, MA", "Toronto, ON", "London, UK", "Bengaluru, IN",
]
SKILLS_POOL = [
    "Python", "TypeScript", "React", "Next.js", "FastAPI", "PostgreSQL", "pgvector",
    "Machine Learning", "LLMs", "PyTorch", "Distributed Systems", "Product Management",
    "SQL", "Docker", "Kubernetes", "Go", "Rust", "Figma", "Data Science", "B2B SaaS",
]
INTERESTS_POOL = [
    "Artificial Intelligence", "Generative AI", "Fintech", "Developer Tools",
    "Startups", "Open Source", "Product Design", "Climate Tech", "Venture Capital",
    "Robotics", "Healthcare AI", "Distributed Systems",
]
EXTRACURRICULARS_POOL = [
    "Hackathons", "Robotics Club", "Varsity Tennis", "Debate Society",
    "Open Source Maintainer", "University Entrepreneurship Club", "Rowing", "Student Venture Fund",
]


def ensure_demo_directory_seeded(db: Session, count: int = 120) -> int:
    existing = db.query(Professional).count()
    if existing >= count:
        return 0

    source = db.query(ProfessionalSource).filter(ProfessionalSource.name == "PING Synthetic Demo Directory").first()
    if not source:
        source = ProfessionalSource(
            name="PING Synthetic Demo Directory",
            source_type="synthetic_demo",
            permitted_use="Synthetic demonstration dataset for PING discovery, matching, and testing",
            notes="All records in this source are clearly labeled synthetic profiles.",
        )
        db.add(source)
        db.flush()

    rng = random.Random(42)
    created = 0
    batch_size = 1000
    for start in range(existing, count, batch_size):
        end = min(count, start + batch_size)
        objects = []
        for idx in range(start, end):
            fn = FIRST_NAMES[idx % len(FIRST_NAMES)].capitalize()
            ln = LAST_NAMES[(idx * 7) % len(LAST_NAMES)]
            company, industry = COMPANIES[idx % len(COMPANIES)]
            role = ROLES[(idx * 3) % len(ROLES)]
            university = UNIVERSITIES[(idx * 5) % len(UNIVERSITIES)]
            location = LOCATIONS[(idx * 2) % len(LOCATIONS)]
            hometown = LOCATIONS[(idx * 3 + 1) % len(LOCATIONS)]
            exp_years = 1 + (idx % 12)
            skills = rng.sample(SKILLS_POOL, k=4)
            interests = rng.sample(INTERESTS_POOL, k=3)
            extracurriculars = rng.sample(EXTRACURRICULARS_POOL, k=2)

            prof_id = uuid.uuid4()
            slug = f"{fn.lower()}-{ln.lower()}-{idx}"
            prof = Professional(
                id=prof_id,
                source_id=source.id,
                full_name=f"{fn} {ln}",
                role=role,
                company=company,
                industry=industry,
                university=university,
                degree="B.S. Computer Science" if idx % 2 == 0 else "M.S. Data Science",
                graduation_year=2015 + (idx % 10),
                location=location,
                hometown=hometown,
                experience_years=exp_years,
                experience_summary=f"{exp_years} years building {industry.lower()} systems and products at {company}.",
                extracurriculars=extracurriculars,
                biography=(
                    f"[Synthetic Demo Profile] {fn} {ln} is a {role} at {company} based in {location}. "
                    f"Studied at {university} and enjoys mentoring early-career builders in {', '.join(interests[:2])}."
                ),
                public_profile_url=f"https://demo.ping.example/profiles/{slug}",
                authorized_email=f"{slug}@synthetic.ping.example",
                source_label="PING Synthetic Demo Directory",
                is_synthetic=True,
                verification_status="verified",
                is_active=True,
                likes_back_probability=0.55 if idx % 2 == 0 else 0.35,
            )
            objects.append(prof)
            for s in skills:
                objects.append(ProfessionalSkill(professional_id=prof_id, skill_name=s))
            for intr in interests:
                objects.append(ProfessionalInterest(professional_id=prof_id, interest_name=intr))

            emb_text = f"{prof.full_name} | {role} | {company} | {industry} | {university} | {location} | {' '.join(skills)} | {' '.join(interests)}"
            emb_vec = embedding_provider.embed_text(emb_text)
            objects.append(ProfessionalEmbedding(professional_id=prof_id, model_name=embedding_provider.model_name, embedding=emb_vec))
            created += 1

        db.bulk_save_objects(objects)
        db.commit()
    return created
