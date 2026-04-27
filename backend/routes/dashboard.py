"""
routes/dashboard.py — Statistics and analytics for admin dashboard.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timedelta, timezone

from backend.database import get_db
from backend.models.user import User, UserRole
from backend.models.event import Event
from backend.models.message_log import MessageLog, MessageStatus
from backend.models.enquiry import Enquiry, Priority
from backend.models.rule import Rule
from backend.routes.auth import get_current_admin
from backend.services.ai_service import ai_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
async def get_stats(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    now = datetime.now(timezone.utc)

    total_students = (await db.execute(
        select(func.count(User.id)).where(User.role == UserRole.student)
    )).scalar()

    tg_registered = (await db.execute(
        select(func.count(User.id)).where(
            User.role == UserRole.student, User.telegram_registered == True,
        )
    )).scalar()

    upcoming_events = (await db.execute(
        select(func.count(Event.id)).where(
            Event.is_active == True,
            Event.event_date >= now,
            Event.event_date <= now + timedelta(days=7),
        )
    )).scalar()

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    messages_today = (await db.execute(
        select(func.count(MessageLog.id)).where(
            MessageLog.status == MessageStatus.sent,
            MessageLog.sent_at >= today_start,
        )
    )).scalar()

    total_sent = (await db.execute(
        select(func.count(MessageLog.id)).where(MessageLog.status == MessageStatus.sent)
    )).scalar()

    total_failed = (await db.execute(
        select(func.count(MessageLog.id)).where(MessageLog.status == MessageStatus.failed)
    )).scalar()

    active_rules = (await db.execute(
        select(func.count(Rule.id)).where(Rule.is_active == True)
    )).scalar()

    urgent_enquiries = (await db.execute(
        select(func.count(Enquiry.id)).where(
            Enquiry.priority == Priority.high, Enquiry.is_resolved == False,
        )
    )).scalar()

    # Upcoming events for dashboard widget
    upcoming_result = await db.execute(
        select(Event).where(
            Event.is_active == True,
            Event.event_date >= now,
            Event.event_date <= now + timedelta(days=14),
        ).order_by(Event.event_date).limit(5)
    )
    upcoming = upcoming_result.scalars().all()

    # Recent messages for dashboard widget
    recent_result = await db.execute(
        select(MessageLog).order_by(MessageLog.sent_at.desc()).limit(5)
    )
    recent = recent_result.scalars().all()

    return {
        # KPI keys (frontend expects these)
        "total_students": total_students,
        "messages_sent_today": messages_today,
        "active_events": upcoming_events,
        "open_enquiries": urgent_enquiries,
        # Extra detail
        "telegram_registered": tg_registered,
        "total_messages_sent": total_sent,
        "total_messages_failed": total_failed,
        "active_rules": active_rules,
        "ai_provider": ai_service.active_provider,
        # Widgets
        "upcoming_events": [
            {"id": e.id, "title": e.title, "event_type": e.event_type.value if hasattr(e.event_type, 'value') else e.event_type, "event_date": e.event_date}
            for e in upcoming
        ],
        "recent_messages": [
            {"id": m.id, "subject": m.subject, "status": m.status.value if hasattr(m.status, 'value') else m.status, "sent_at": m.sent_at}
            for m in recent
        ],
    }


@router.get("/recent-logs")
async def get_recent_logs(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(
        select(MessageLog, User.name, User.email)
        .join(User, MessageLog.recipient_id == User.id)
        .order_by(MessageLog.created_at.desc())
        .limit(limit)
    )
    rows = result.all()
    return [
        {
            "id": log.id,
            "student_name": name,
            "student_email": email,
            "channel": log.channel,
            "subject": log.subject,
            "status": log.status,
            "sent_at": log.sent_at,
        }
        for log, name, email in rows
    ]


@router.get("/upcoming-events")
async def get_upcoming_events(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Event).where(
            Event.is_active == True,
            Event.event_date >= now,
            Event.event_date <= now + timedelta(days=14),
        ).order_by(Event.event_date)
    )
    events = result.scalars().all()
    return [
        {"id": e.id, "title": e.title, "event_type": e.event_type,
         "event_date": e.event_date, "venue": e.venue, "year": e.year}
        for e in events
    ]


@router.get("/enquiries")
async def get_enquiries(
    resolved: bool = False,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(
        select(Enquiry).where(Enquiry.is_resolved == resolved)
        .order_by(Enquiry.created_at.desc()).limit(50)
    )
    enquiries = result.scalars().all()
    return [
        {
            "id": e.id,
            "question": e.question,
            "ai_response": e.ai_response,
            "priority": e.priority.value if hasattr(e.priority, 'value') else e.priority,
            "is_resolved": e.is_resolved,
            "created_at": e.created_at,
        }
        for e in enquiries
    ]


@router.get("/message-log")
async def get_message_log(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(
        select(MessageLog).order_by(MessageLog.sent_at.desc()).limit(limit)
    )
    logs = result.scalars().all()
    return [
        {
            "id": m.id,
            "student_name": m.recipient_email,
            "channel": m.channel.value if hasattr(m.channel, 'value') else m.channel,
            "subject": m.subject,
            "status": m.status.value if hasattr(m.status, 'value') else m.status,
            "sent_at": m.sent_at,
        }
        for m in logs
    ]


@router.post("/test-send")
async def test_send(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Send a test Telegram message to ALL students who have linked Telegram.
    Use this to verify the bot is working end-to-end.
    """
    from backend.services.telegram_service import send_telegram

    result = await db.execute(
        select(User).where(
            User.role == UserRole.student,
            User.telegram_chat_id.isnot(None),
        )
    )
    students = result.scalars().all()

    if not students:
        return {"status": "no_students", "message": "No students have linked their Telegram yet."}

    sent = 0
    failed = 0
    errors = []

    for s in students:
        msg = (
            f"*[TEST MESSAGE]*\n\n"
            f"Hello *{s.name}*!\n\n"
            f"This is a test from *NKOCOE AIDS* Communication System.\n"
            f"Your Telegram is successfully linked.\n\n"
            f"_You will receive exam reminders, assignment deadlines, and notices here._"
        )
        ok, err = await send_telegram(s.telegram_chat_id, msg)
        if ok:
            sent += 1
        else:
            failed += 1
            errors.append(f"{s.name}: {err}")

    return {
        "status": "done",
        "students_found": len(students),
        "sent": sent,
        "failed": failed,
        "errors": errors,
    }


@router.post("/trigger-rules")
async def trigger_rules_now(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Manually trigger the rule engine right now.
    Useful for testing without waiting for the hourly scheduler.
    """
    from backend.services.rule_engine import run_rule_engine
    stats = await run_rule_engine(db)
    return {"status": "done", "stats": stats}


# ─── Broadcast ────────────────────────────────────────────────────────────────

from pydantic import BaseModel as PydanticBaseModel

class BroadcastPayload(PydanticBaseModel):
    subject: str
    message: str
    channel: str = "both"       # "email" | "telegram" | "both"
    year_filter: str = ""       # "" = all years, else "FY"/"SY"/"TY"/"BTech"


@router.post("/broadcast")
async def broadcast_message(
    payload: BroadcastPayload,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Send a custom message to all (or filtered) students immediately.
    No scheduling — fires right now.
    """
    from backend.services.telegram_service import send_telegram
    from backend.services.email_service import send_email

    # Build student query
    query = select(User).where(User.role == UserRole.student, User.is_active == True)
    if payload.year_filter:
        query = query.where(User.year == payload.year_filter)
    result = await db.execute(query)
    students = result.scalars().all()

    if not students:
        return {"status": "no_students", "message": "No students found for the given filter."}

    tg_sent = tg_failed = email_sent = email_failed = 0
    errors = []

    for s in students:
        # Personalise message
        personal_msg = payload.message.replace("{student_name}", s.name or "Student")

        # Telegram
        if payload.channel in ("telegram", "both"):
            if s.telegram_chat_id:
                ok, err = await send_telegram(s.telegram_chat_id, personal_msg)
                if ok:
                    tg_sent += 1
                else:
                    tg_failed += 1
                    errors.append(f"[TG] {s.name}: {err}")
            else:
                tg_failed += 1
                errors.append(f"[TG] {s.name}: Telegram not linked")

        # Email
        if payload.channel in ("email", "both"):
            if s.email:
                body_html = personal_msg.replace("\n", "<br>")
                ok, err = await send_email(s.email, payload.subject, body_html, s.name or "Student")
                if ok:
                    email_sent += 1
                else:
                    email_failed += 1
                    errors.append(f"[Email] {s.name}: {err}")

    return {
        "status": "done",
        "students_targeted": len(students),
        "telegram": {"sent": tg_sent, "failed": tg_failed},
        "email": {"sent": email_sent, "failed": email_failed},
        "errors": errors[:10],   # cap to first 10 errors
    }
