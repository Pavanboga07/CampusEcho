"""
models/user.py — Admin and Student user models.
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SAEnum
from sqlalchemy.sql import func
from backend.database import Base
import enum


class UserRole(str, enum.Enum):
    admin = "admin"
    student = "student"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)

    # Student-specific fields
    roll_number = Column(String(50), unique=True, nullable=True, index=True)
    year = Column(String(10), nullable=True)        # FY, SY, TY, BTech
    division = Column(String(10), nullable=True)    # A, B, C

    # Telegram
    telegram_chat_id = Column(String(50), nullable=True, unique=True)
    telegram_registered = Column(Boolean, default=False)

    # Auth (admin only)
    hashed_password = Column(String(255), nullable=True)
    role = Column(SAEnum(UserRole), default=UserRole.student, nullable=False)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<User {self.name} ({self.role})>"
