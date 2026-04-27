"""
services/rule_engine.py — IF-THEN rule processor.
Evaluates all active rules against current events and triggers messages.
"""

from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.rule import Rule, TriggerType, ActionType
from backend.models.event import Event
from backend.models.user import User
from backend.models.message_log import MessageLog, MessageChannel, MessageStatus
from backend.services.email_service import send_email
from backend.services.telegram_service import send_telegram, format_reminder
from backend.services.ai_service import ai_service


async def run_rule_engine(db: AsyncSession) -> dict:
    """
    Main entry point — called by the scheduler every hour.
    Returns summary: {"rules_checked": int, "messages_sent": int, "errors": int}
    """
    now = datetime.now(timezone.utc)
    stats = {"rules_checked": 0, "messages_sent": 0, "errors": 0}

    # Load all active rules
    rules_result = await db.execute(select(Rule).where(Rule.is_active == True))
    rules = rules_result.scalars().all()

    # Load upcoming events (next 7 days)
    events_result = await db.execute(
        select(Event).where(
            Event.is_active == True,
            Event.event_date >= now,
            Event.event_date <= now + timedelta(days=7),
        )
    )
    events = events_result.scalars().all()

    for rule in rules:
        stats["rules_checked"] += 1
        matching_events = _match_rule_to_events(rule, events, now)

        for event in matching_events:
            # Get target students
            students = await _get_target_students(db, event)

            for student in students:
                sent, err = await _dispatch_message(db, rule, event, student, now)
                if sent:
                    stats["messages_sent"] += sent
                if err:
                    stats["errors"] += err

    await db.commit()
    print(f"[RULE ENGINE] {stats}")
    return stats


def _match_rule_to_events(rule: Rule, events: list[Event], now: datetime) -> list[Event]:
    """Return events that satisfy this rule's trigger condition."""
    matched = []
    for event in events:
        # Apply event type filter
        if rule.event_type_filter != "all" and event.event_type != rule.event_type_filter:
            continue

        delta_days = (event.event_date.replace(tzinfo=timezone.utc) - now).days

        if rule.trigger_type == TriggerType.days_before:
            if delta_days == rule.trigger_value:
                matched.append(event)

        elif rule.trigger_type == TriggerType.day_of:
            if delta_days == 0:
                matched.append(event)

        elif rule.trigger_type == TriggerType.days_after:
            if delta_days == -rule.trigger_value:
                matched.append(event)

    return matched


async def _get_target_students(db: AsyncSession, event: Event) -> list[User]:
    """Get students matching the event's year/division targeting."""
    query = select(User).where(User.role == "student", User.is_active == True)

    if event.year:
        query = query.where(User.year == event.year)
    if event.division:
        query = query.where(User.division == event.division)

    result = await db.execute(query)
    return result.scalars().all()


async def _dispatch_message(
    db: AsyncSession,
    rule: Rule,
    event: Event,
    student: User,
    now: datetime,
) -> tuple[int, int]:
    """Send email and/or Telegram for this rule+event+student combination."""
    sent = 0
    errors = 0

    # Check: already sent this rule+event+student combo today? (dedup)
    existing = await db.execute(
        select(MessageLog).where(
            MessageLog.recipient_id == student.id,
            MessageLog.rule_id == rule.id,
            MessageLog.event_id == event.id,
            MessageLog.status == MessageStatus.sent,
        )
    )
    if existing.scalars().first():
        return 0, 0  # Already sent, skip

    # Build message body
    event_date_str = event.event_date.strftime("%d %B %Y, %I:%M %p")

    if rule.message_template:
        body = rule.message_template.format(
            student_name=student.name,
            event_title=event.title,
            event_date=event_date_str,
            event_type=event.event_type,
            venue=event.venue or "TBA",
            college=__import__("backend.config", fromlist=["get_settings"]).get_settings().COLLEGE_SHORT_NAME,
        )
    else:
        # AI generates the message
        body = await ai_service.generate_message(
            event_title=event.title,
            event_type=event.event_type,
            event_date=event_date_str,
            student_name=student.name,
        )

    # ── Email ─────────────────────────────────────────────────
    if rule.action in (ActionType.send_email, ActionType.send_both):
        if student.email:
            subject = (rule.email_subject_template or event.title).format(
                event_title=event.title,
                event_type=event.event_type,
            )
            ok, err = await send_email(student.email, subject, f"<p>{body}</p>", student.name)
            log = MessageLog(
                recipient_id=student.id,
                channel=MessageChannel.email,
                subject=subject,
                body=body,
                status=MessageStatus.sent if ok else MessageStatus.failed,
                error_message=err or None,
                event_id=event.id,
                rule_id=rule.id,
                sent_at=now if ok else None,
            )
            db.add(log)
            sent += 1 if ok else 0
            errors += 0 if ok else 1

    # ── Telegram ──────────────────────────────────────────────
    if rule.action in (ActionType.send_telegram, ActionType.send_both):
        if student.telegram_chat_id:
            tg_msg = format_reminder(
                student_name=student.name,
                event_title=event.title,
                event_type=event.event_type,
                event_date=event_date_str,
                venue=event.venue or "",
                extra=body,
            )
            ok, err = await send_telegram(student.telegram_chat_id, tg_msg)
            log = MessageLog(
                recipient_id=student.id,
                channel=MessageChannel.telegram,
                body=tg_msg,
                status=MessageStatus.sent if ok else MessageStatus.failed,
                error_message=err or None,
                event_id=event.id,
                rule_id=rule.id,
                sent_at=now if ok else None,
            )
            db.add(log)
            sent += 1 if ok else 0
            errors += 0 if ok else 1

    return sent, errors
