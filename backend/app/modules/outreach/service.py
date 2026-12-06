import time
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy.orm import Session

from app.models.professional import Professional
from app.models.user import User
from app.modules.integrations.ai_provider import llm_provider
from app.modules.matching.service import compute_match_scores

ALLOWED_STYLES = {
    "friendly",
    "professional",
    "concise",
    "formal",
    "mentorship",
    "referral",
    "internship",
    "career_advice",
    "coffee_chat",
    "technical_discussion",
}


def generate_grounded_draft(
    db: Session,
    user: User,
    prof: Professional,
    style: str = "professional",
    cta: str = "15-minute coffee chat",
    custom_note: str = "",
) -> Dict[str, Any]:
    started = time.perf_counter()
    style_key = style.lower().strip()
    if style_key not in ALLOWED_STYLES:
        style_key = "professional"

    profile = user.profile
    prefs = user.career_preferences
    match_data = compute_match_scores(db, user, prof, persist=True)

    user_name = (profile.full_name if profile and profile.full_name else user.email.split("@")[0]).strip()
    user_headline = (profile.headline if profile else "") or (profile.designation if profile else "")
    user_uni = profile.university if profile else ""
    user_location = profile.current_location if profile else ""
    user_goals = (prefs.career_goals if prefs else "") or (profile.career_objectives if profile else "")
    user_skills = [s.skill_name for s in user.skills]
    user_interests = [i.interest_name for i in user.interests]

    supporting_data: List[str] = []
    for reason in match_data["reasons"]:
        supporting_data.append(reason)
    if prof.role and prof.company:
        supporting_data.append(f"Recipient role: {prof.role} at {prof.company}")
    if user_headline:
        supporting_data.append(f"Sender background: {user_headline}")

    missing_warnings: List[str] = []
    if not profile or not profile.full_name:
        missing_warnings.append("Your full name is not set in your profile.")
    if not user_headline and not user_uni:
        missing_warnings.append("Add your headline or university to strengthen personalization.")
    if not prof.authorized_email:
        missing_warnings.append("Recipient has no authorized contact email on file; please enter one before sending.")
    if not match_data["reasons"]:
        missing_warnings.append("Limited verified common ground found; message relies on role and company alignment.")

    facts_context = {
        "sender": {
            "name": user_name,
            "headline": user_headline,
            "university": user_uni,
            "location": user_location,
            "skills": user_skills[:8],
            "interests": user_interests[:6],
            "career_goals": user_goals,
        },
        "recipient": {
            "name": prof.full_name,
            "first_name": prof.full_name.split()[0],
            "role": prof.role,
            "company": prof.company,
            "industry": prof.industry,
            "university": prof.university,
            "location": prof.location,
            "skills": [s.skill_name for s in prof.skills][:8],
            "interests": [i.interest_name for i in prof.interests][:6],
        },
        "verified_common_ground": match_data["reasons"],
        "style": style_key,
        "call_to_action": cta,
        "custom_note": custom_note,
    }

    system_prompt = (
        "You write personalized cold networking emails for PING. "
        "CRITICAL RULE: Only reference facts explicitly present in the provided JSON facts. "
        "NEVER invent shared connections, past jobs, universities, achievements, or experiences. "
        "Return JSON with keys: subject, body, personalization_explanation."
    )
    ai_out = llm_provider.chat_json(
        system_prompt=system_prompt,
        user_prompt=f"Facts JSON:\n{facts_context}",
        operation="email_generate",
        db=db,
        user_id=user.id,
    )

    if ai_out and ai_out.get("subject") and ai_out.get("body"):
        subject = str(ai_out["subject"])[:280]
        body = str(ai_out["body"])
        explanation = str(ai_out.get("personalization_explanation") or "; ".join(supporting_data))
    else:
        subject, body, explanation = _build_deterministic_email(
            user_name=user_name,
            user_headline=user_headline,
            user_uni=user_uni,
            user_goals=user_goals,
            prof=prof,
            reasons=match_data["reasons"],
            style=style_key,
            cta=cta,
            custom_note=custom_note,
        )
        llm_provider.log_local_ai_op(
            db=db,
            operation="email_generate",
            user_id=user.id,
            input_len=len(str(facts_context)),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    return {
        "subject": subject,
        "body": body,
        "personalization_explanation": explanation,
        "supporting_data": supporting_data,
        "missing_info_warnings": missing_warnings,
    }


def _build_deterministic_email(
    user_name: str,
    user_headline: str,
    user_uni: str,
    user_goals: str,
    prof: Professional,
    reasons: List[str],
    style: str,
    cta: str,
    custom_note: str,
):
    first_name = prof.full_name.split()[0]
    common_line = ""
    if reasons:
        common_line = f"I noticed we share {reasons[0].lower()}, and I've been following your work as {prof.role} at {prof.company}."
    else:
        common_line = f"I've been following your work as {prof.role} at {prof.company} in {prof.industry}."

    intro_bits = []
    if user_headline:
        intro_bits.append(user_headline)
    if user_uni:
        intro_bits.append(f"from {user_uni}")
    intro_phrase = " ".join(intro_bits) if intro_bits else "an ambitious builder"

    style_subjects = {
        "friendly": f"Quick hello from a fellow builder — {prof.company}",
        "professional": f"Connecting regarding your work as {prof.role} at {prof.company}",
        "concise": f"{prof.company} / quick {cta}",
        "formal": f"Request for brief conversation regarding {prof.company}",
        "mentorship": f"Seeking your perspective on growing in {prof.industry}",
        "referral": f"Interest in {prof.company} — quick introduction",
        "internship": f"Exploring internship opportunities at {prof.company}",
        "career_advice": f"Brief career advice question — {prof.role} at {prof.company}",
        "coffee_chat": f"Virtual coffee chat? ({prof.company})",
        "technical_discussion": f"Question on {prof.industry} & engineering at {prof.company}",
    }
    subject = style_subjects.get(style, style_subjects["professional"])

    greeting = f"Dear {prof.full_name}," if style == "formal" else f"Hi {first_name},"
    closing = "Sincerely," if style == "formal" else "Best regards,"

    if style == "concise":
        body = (
            f"{greeting}\n\n"
            f"I'm {user_name} ({intro_phrase}). {common_line}\n\n"
            f"Would you be open to a {cta} sometime next week?\n\n"
            f"{closing}\n{user_name}"
        )
    else:
        goal_sentence = f"Right now I'm focused on {user_goals.rstrip('.')}." if user_goals else ""
        note_sentence = f"\n\n{custom_note.strip()}" if custom_note.strip() else ""
        cta_map = {
            "mentorship": f"I would deeply value your guidance and a {cta} if your schedule permits.",
            "referral": f"I'm exploring roles at {prof.company} and would appreciate a {cta} to learn about the team before applying.",
            "internship": f"I'm actively looking at internship opportunities in {prof.industry} and would love a {cta} to hear about your experience at {prof.company}.",
            "technical_discussion": f"I'd enjoy comparing notes on {prof.industry} systems—would you have 15 minutes for a {cta}?",
        }
        ask_sentence = cta_map.get(
            style,
            f"If you have a few minutes over the next two weeks, I'd love to connect for a {cta}.",
        )
        body = (
            f"{greeting}\n\n"
            f"I'm {user_name}, {intro_phrase}. {common_line} {goal_sentence}{note_sentence}\n\n"
            f"{ask_sentence} Either way, thanks for your time and wishing you a great week.\n\n"
            f"{closing}\n{user_name}"
        )

    explanation = (
        f"Generated in '{style}' tone using verified profile fields ({intro_phrase}) "
        f"and {len(reasons)} verified common-ground signals."
    )
    return subject, body, explanation


def transform_email_text(
    db: Session,
    user: User,
    subject: str,
    body: str,
    action: str,
    new_cta: Optional[str] = None,
    selected_text: Optional[str] = None,
    instruction: Optional[str] = None,
) -> Dict[str, str]:
    started = time.perf_counter()
    system_prompt = (
        "You edit an existing cold outreach email according to the user's instruction. "
        "Do NOT invent new facts, employers, schools, or connections. "
        "Return JSON with keys: subject, body."
    )
    user_prompt = (
        f"Action: {action}\nNew CTA: {new_cta or ''}\nSelected text: {selected_text or ''}\n"
        f"Instruction: {instruction or ''}\nSubject: {subject}\nBody:\n{body}"
    )
    ai_out = llm_provider.chat_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        operation="email_rewrite",
        db=db,
        user_id=user.id,
    )
    if ai_out and ai_out.get("body"):
        return {"subject": str(ai_out.get("subject") or subject), "body": str(ai_out["body"])}

    llm_provider.log_local_ai_op(db, "email_rewrite", user.id, len(body), int((time.perf_counter() - started) * 1000))
    updated_subject = subject
    updated_body = body

    if action == "shorten":
        lines = [ln for ln in body.splitlines() if ln.strip()]
        if len(lines) > 4:
            updated_body = "\n\n".join([lines[0], lines[1], lines[-2], lines[-1]])
    elif action == "expand":
        updated_body = body.replace(
            "\n\nBest regards,",
            "\n\nI'd be happy to share a brief note on what I've been building ahead of our chat so we can make the most of your time.\n\nBest regards,",
        )
    elif action == "more_formal":
        updated_body = body.replace("Hi ", "Dear ").replace("Best regards,", "Sincerely,").replace("Quick hello", "Introduction")
        updated_subject = subject.replace("Quick hello", "Introduction")
    elif action == "more_conversational":
        updated_body = body.replace("Dear ", "Hi ").replace("Sincerely,", "Warmly,")
    elif action == "change_cta" and new_cta:
        updated_body = body.replace("15-minute coffee chat", new_cta).replace("coffee chat", new_cta)
        if new_cta not in updated_body:
            updated_body += f"\n\nWould you be open to a {new_cta}?"
    elif action == "rewrite_selection" and selected_text and selected_text in body:
        replacement = instruction.strip() if instruction else selected_text.strip()
        updated_body = body.replace(selected_text, replacement, 1)

    return {"subject": updated_subject, "body": updated_body}
