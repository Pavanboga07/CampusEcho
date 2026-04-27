"""
models/event.py — Academic event model (exams, assignments, notices).
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, Enum as SAEnum, Boolean
from sqlalchemy.sql import func
from backend.database import Base
import enum


class EventType(str, enum.Enum):
    exam = "exam"
    assignment = "assignment"
    notice = "notice"
    holiday = "holiday"
    workshop = "workshop"
    other = "other"


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    event_type = Column(SAEnum(EventType), nullable=False)

    event_date = Column(DateTime(timezone=True), nullable=False)
    event_end_date = Column(DateTime(timezone=True), nullable=True)   # for multi-day events
    venue = Column(String(200), nullable=True)

    # Targeting
    year = Column(Integer, nullable=True)       # None = all years, else 1/2/3/4
    division = Column(String(10), nullable=True) # None = all divisions

    is_active = Column(Boolean, default=True)
    created_by = Column(Integer, nullable=True)   # admin user id
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<Event '{self.title}' [{self.event_type}] on {self.event_date}>"
