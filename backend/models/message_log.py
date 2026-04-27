"""
models/message_log.py — Log of every email/Telegram message sent by the system.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.sql import func
from backend.database import Base
import enum


class MessageChannel(str, enum.Enum):
    email = "email"
    telegram = "telegram"


class MessageStatus(str, enum.Enum):
    sent = "sent"
    failed = "failed"
    pending = "pending"


class MessageLog(Base):
    __tablename__ = "message_logs"

    id = Column(Integer, primary_key=True, index=True)

    recipient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    channel = Column(SAEnum(MessageChannel), nullable=False)

    subject = Column(String(300), nullable=True)    # Email only
    body = Column(Text, nullable=False)

    status = Column(SAEnum(MessageStatus), default=MessageStatus.pending)
    error_message = Column(Text, nullable=True)     # if failed, why

    # What triggered this message
    event_id = Column(Integer, ForeignKey("events.id"), nullable=True)
    rule_id = Column(Integer, ForeignKey("rules.id"), nullable=True)

    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<MessageLog [{self.channel}] to user:{self.recipient_id} — {self.status}>"
