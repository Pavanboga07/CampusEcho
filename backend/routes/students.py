"""
routes/students.py — Student management: CRUD + CSV bulk import.
"""

import io
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, EmailStr
from typing import Optional

from backend.database import get_db
from backend.models.user import User, UserRole
from backend.routes.auth import get_current_admin

router = APIRouter(prefix="/students", tags=["Students"])


# ─── Schemas ─────────────────────────────────────────────────────────────────

class StudentCreate(BaseModel):
    full_name: Optional[str] = None
    name: Optional[str] = None
    email: EmailStr
    roll_number: str
    year: Optional[str] = None   # FY, SY, TY, BTech
    division: Optional[str] = None

    def get_name(self) -> str:
        return self.full_name or self.name or ""


class StudentOut(BaseModel):
    id: int
    full_name: Optional[str] = None
    name: Optional[str] = None
    email: str
    roll_number: Optional[str]
    year: Optional[str]
    division: Optional[str]
    telegram_chat_id: Optional[str] = None
    telegram_registered: bool

    class Config:
        from_attributes = True


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.get("/", response_model=list[StudentOut])
async def list_students(
    year: Optional[int] = None,
    division: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    query = select(User).where(User.role == UserRole.student)
    if year:
        query = query.where(User.year == year)
    if division:
        query = query.where(User.division == division)
    result = await db.execute(query.order_by(User.year, User.roll_number))
    return result.scalars().all()


@router.post("/", response_model=StudentOut, status_code=201)
async def add_student(
    data: StudentCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalars().first():
        raise HTTPException(400, "Email already exists")

    student = User(
        name=data.get_name(),
        email=data.email,
        roll_number=data.roll_number,
        year=data.year,
        division=data.division,
        role=UserRole.student,
    )
    db.add(student)
    await db.commit()
    await db.refresh(student)
    return student


@router.delete("/{student_id}")
async def delete_student(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(User).where(User.id == student_id))
    student = result.scalars().first()
    if not student:
        raise HTTPException(404, "Student not found")
    await db.delete(student)
    await db.commit()
    return {"message": "Student deleted"}


@router.post("/import-csv")
async def import_students_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Bulk import students from CSV.
    Required columns: name, email, roll_number, year
    Optional columns: division
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(400, "Only .csv files are accepted")

    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"Could not read CSV: {e}")

    required_cols = {"name", "email", "roll_number", "year"}
    if not required_cols.issubset(set(df.columns.str.lower())):
        raise HTTPException(400, f"CSV must have columns: {required_cols}")

    df.columns = df.columns.str.lower().str.strip()
    df = df.fillna("")

    added = 0
    skipped = 0
    errors = []

    for _, row in df.iterrows():
        try:
            email = str(row["email"]).strip()
            existing = await db.execute(select(User).where(User.email == email))
            if existing.scalars().first():
                skipped += 1
                continue

            student = User(
                name=str(row["name"]).strip(),
                email=email,
                roll_number=str(row["roll_number"]).strip(),
                year=int(row["year"]),
                division=str(row.get("division", "")).strip() or None,
                role=UserRole.student,
            )
            db.add(student)
            added += 1
        except Exception as e:
            errors.append(f"Row {_ + 2}: {e}")

    await db.commit()
    return {
        "added": added,
        "skipped_duplicates": skipped,
        "errors": errors,
        "total_processed": len(df),
    }


@router.get("/stats")
async def student_stats(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    total = await db.execute(select(func.count(User.id)).where(User.role == UserRole.student))
    tg_registered = await db.execute(
        select(func.count(User.id)).where(
            User.role == UserRole.student,
            User.telegram_registered == True,
        )
    )
    return {
        "total_students": total.scalar(),
        "telegram_registered": tg_registered.scalar(),
    }
