"""
routes/events.py — Academic event CRUD.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from backend.database import get_db
from backend.models.event import Event, EventType
from backend.models.user import User
from backend.routes.auth import get_current_admin

router = APIRouter(prefix="/events", tags=["Events"])


# ─── Schemas ─────────────────────────────────────────────────────────────────

class EventCreate(BaseModel):
    title: str
    description: Optional[str] = None
    event_type: EventType
    event_date: datetime
    event_end_date: Optional[datetime] = None
    venue: Optional[str] = None
    year: Optional[int] = None          # None = all years
    division: Optional[str] = None      # None = all divisions


class EventOut(BaseModel):
    id: int
    title: str
    description: Optional[str]
    event_type: str
    event_date: datetime
    event_end_date: Optional[datetime]
    venue: Optional[str]
    year: Optional[int]
    division: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.get("/", response_model=list[EventOut])
async def list_events(
    upcoming_only: bool = False,
    event_type: Optional[EventType] = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    query = select(Event).where(Event.is_active == True)
    if upcoming_only:
        query = query.where(Event.event_date >= datetime.utcnow())
    if event_type:
        query = query.where(Event.event_type == event_type)
    result = await db.execute(query.order_by(Event.event_date))
    return result.scalars().all()


@router.post("/", response_model=EventOut, status_code=201)
async def create_event(
    data: EventCreate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    event = Event(**data.model_dump(), created_by=admin.id)
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


@router.get("/{event_id}", response_model=EventOut)
async def get_event(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Event).where(Event.id == event_id))
    event = result.scalars().first()
    if not event:
        raise HTTPException(404, "Event not found")
    return event


@router.put("/{event_id}", response_model=EventOut)
async def update_event(
    event_id: int,
    data: EventCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Event).where(Event.id == event_id))
    event = result.scalars().first()
    if not event:
        raise HTTPException(404, "Event not found")
    for key, val in data.model_dump().items():
        setattr(event, key, val)
    await db.commit()
    await db.refresh(event)
    return event


@router.delete("/{event_id}")
async def delete_event(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Event).where(Event.id == event_id))
    event = result.scalars().first()
    if not event:
        raise HTTPException(404, "Event not found")
    event.is_active = False     # Soft delete
    await db.commit()
    return {"message": "Event deactivated"}
