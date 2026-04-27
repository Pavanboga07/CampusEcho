"""
models/rule.py — IF-THEN automation rule model.
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum as SAEnum
from sqlalchemy.sql import func
from backend.database import Base
import enum


class TriggerType(str, enum.Enum):
    days_before = "days_before"       # N days before event
    day_of = "day_of"                 # On the event day
    days_after = "days_after"         # N days after event (follow-up)
    no_telegram = "no_telegram"       # Student hasn't registered on Telegram
    manual = "manual"                 # Admin triggers manually


class ActionType(str, enum.Enum):
    send_email = "send_email"
    send_telegram = "send_telegram"
    send_both = "send_both"


class EventTypeFilter(str, enum.Enum):
    exam = "exam"
    assignment = "assignment"
    notice = "notice"
    holiday = "holiday"
    workshop = "workshop"
    all = "all"             # applies to all event types


class Rule(Base):
    __tablename__ = "rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)

    # TRIGGER
    trigger_type = Column(SAEnum(TriggerType), nullable=False)
    trigger_value = Column(Integer, default=1)   # e.g., 1 = "1 day before"
    event_type_filter = Column(SAEnum(EventTypeFilter), default=EventTypeFilter.all)

    # ACTION
    action = Column(SAEnum(ActionType), default=ActionType.send_both)

    # MESSAGE
    # Supports template variables: {student_name}, {event_title}, {event_date}, {venue}
    email_subject_template = Column(String(300), nullable=True)
    message_template = Column(Text, nullable=False)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<Rule '{self.name}' [{self.trigger_type}]>"
