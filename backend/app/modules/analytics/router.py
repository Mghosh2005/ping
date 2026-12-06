from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.crm import CalendarEvent, FollowupTask, OutreachContact
from app.models.discovery import Match, SavedProfessional, Swipe
from app.models.outreach import EmailEvent, OutreachDraft
from app.models.professional import Professional
from app.models.user import User

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def analytics_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    discovered_count = db.query(Swipe).filter(Swipe.user_id == user.id).count()
    liked_count = db.query(Swipe).filter(Swipe.user_id == user.id, Swipe.action == "like").count()
    saved_count = db.query(SavedProfessional).filter(SavedProfessional.user_id == user.id).count()
    matches_count = db.query(Match).filter(Match.user_id == user.id, Match.is_archived == False).count()  # noqa: E712

    drafted_count = db.query(OutreachDraft).filter(OutreachDraft.user_id == user.id).count()
    sent_count = db.query(OutreachDraft).filter(OutreachDraft.user_id == user.id, OutreachDraft.status == "sent").count()
    scheduled_count = db.query(OutreachDraft).filter(OutreachDraft.user_id == user.id, OutreachDraft.status == "scheduled").count()

    recorded_replies = db.query(OutreachContact).filter(
        OutreachContact.user_id == user.id,
        OutreachContact.reply_recorded == True,  # noqa: E712
    ).count()
    positive_replies = db.query(OutreachContact).filter(
        OutreachContact.user_id == user.id,
        OutreachContact.reply_recorded == True,  # noqa: E712
        OutreachContact.reply_sentiment == "positive",
    ).count()

    provider_confirmed_sends = db.query(EmailEvent).filter(
        EmailEvent.user_id == user.id,
        EmailEvent.source == "provider_confirmed",
        EmailEvent.event_type == "sent",
    ).count()
    manual_reply_events = db.query(EmailEvent).filter(
        EmailEvent.user_id == user.id,
        EmailEvent.source == "manual_user_record",
    ).count()

    meetings_booked = db.query(CalendarEvent).filter(
        CalendarEvent.user_id == user.id,
        CalendarEvent.status != "Cancelled",
    ).count()
    meetings_completed = db.query(CalendarEvent).filter(
        CalendarEvent.user_id == user.id,
        CalendarEvent.status == "Completed",
    ).count()
    pending_followups = db.query(FollowupTask).filter(
        FollowupTask.user_id == user.id,
        FollowupTask.status.in_(["pending", "drafted"]),
    ).count()

    reply_rate = round((recorded_replies / sent_count) * 100.0, 1) if sent_count > 0 else 0.0

    return {
        "kpis": {
            "discovered_professionals": discovered_count,
            "liked_professionals": liked_count,
            "saved_professionals": saved_count,
            "matches": matches_count,
            "drafted_emails": drafted_count,
            "scheduled_emails": scheduled_count,
            "sent_emails": sent_count,
            "recorded_replies": recorded_replies,
            "positive_replies": positive_replies,
            "meetings_booked": meetings_booked,
            "meetings_completed": meetings_completed,
            "pending_followups": pending_followups,
            "reply_rate_percent": reply_rate,
        },
        "event_provenance": {
            "provider_confirmed_sends": provider_confirmed_sends,
            "manual_user_recorded_replies": manual_reply_events,
            "note": "Provider-confirmed sends reflect verified Gmail/Outlook API message IDs; replies are tracked separately as manually recorded or provider-verified.",
        },
    }


@router.get("/trends")
def analytics_trends(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    # Build 6-week buckets based on real created/sent records
    week_buckets = {}
    for w in range(5, -1, -1):
        start_day = (now - timedelta(days=w * 7)).date()
        label = start_day.strftime("%b %d")
        week_buckets[w] = {"week": label, "drafts": 0, "sent": 0, "replies": 0, "meetings": 0}

    drafts = db.query(OutreachDraft).filter(OutreachDraft.user_id == user.id).all()
    for d in drafts:
        created = d.created_at if d.created_at.tzinfo else d.created_at.replace(tzinfo=timezone.utc)
        weeks_ago = min(5, max(0, (now - created).days // 7))
        week_buckets[weeks_ago]["drafts"] += 1
        if d.status == "sent" and d.sent_at:
            sent_dt = d.sent_at if d.sent_at.tzinfo else d.sent_at.replace(tzinfo=timezone.utc)
            sw = min(5, max(0, (now - sent_dt).days // 7))
            week_buckets[sw]["sent"] += 1

    contacts = db.query(OutreachContact, Professional).join(
        Professional, OutreachContact.professional_id == Professional.id
    ).filter(OutreachContact.user_id == user.id).all()

    stage_counts = Counter()
    industry_counts = Counter()
    for c, p in contacts:
        stage_counts[c.stage] += 1
        if p.industry:
            industry_counts[p.industry] += 1
        if c.reply_recorded and c.reply_recorded_at:
            rdt = c.reply_recorded_at if c.reply_recorded_at.tzinfo else c.reply_recorded_at.replace(tzinfo=timezone.utc)
            rw = min(5, max(0, (now - rdt).days // 7))
            week_buckets[rw]["replies"] += 1

    events = db.query(CalendarEvent).filter(CalendarEvent.user_id == user.id, CalendarEvent.status != "Cancelled").all()
    for ev in events:
        sdt = ev.start_time if ev.start_time.tzinfo else ev.start_time.replace(tzinfo=timezone.utc)
        mw = min(5, max(0, abs((now - sdt).days) // 7))
        if mw in week_buckets:
            week_buckets[mw]["meetings"] += 1

    status_counts = Counter(d.status for d in drafts)
    weekly_series = [week_buckets[w] for w in range(5, -1, -1)]

    pipeline_conversion = [
        {"stage": stage, "count": stage_counts.get(stage, 0)}
        for stage in [
            "Discovered", "Saved", "Drafted", "Scheduled", "Contacted",
            "Replied", "Interested", "Meeting Booked", "Meeting Completed",
        ]
    ]

    return {
        "weekly_outreach": weekly_series,
        "pipeline_conversion": pipeline_conversion,
        "industry_breakdown": [{"industry": k, "count": v} for k, v in industry_counts.most_common(8)],
        "outreach_status": [{"status": k, "count": v} for k, v in status_counts.items()],
        "reply_rate_series": [
            {
                "week": item["week"],
                "reply_rate": round((item["replies"] / item["sent"]) * 100.0, 1) if item["sent"] > 0 else 0.0,
            }
            for item in weekly_series
        ],
    }
