"""
models/enquiry.py — Incoming student queries handled by AI.
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.sql import func
from backend.database import Base
import enum


class EnquiryChannel(str, enum.Enum):
    telegram = "telegram"
    email = "email"


class Priority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"        # complaints, urgent issues → flagged for admin


class Enquiry(Base):
    __tablename__ = "enquiries"

    id = Column(Integer, primary_key=True, index=True)

    # Who asked
    student_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    sender_name = Column(String(150), nullable=True)    # if student not registered
    channel = Column(SAEnum(EnquiryChannel), nullable=False)

    # Query
    original_query = Column(Text, nullable=False)
    ai_response = Column(Text, nullable=True)           # AI-generated reply

    # Classification
    priority = Column(SAEnum(Priority), default=Priority.medium)
    is_resolved = Column(Boolean, default=False)

    # Admin can override/edit AI response
    admin_note = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self):
        return f"<Enquiry [{self.priority}] from student:{self.student_id}>"
