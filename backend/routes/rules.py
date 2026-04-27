"""
routes/rules.py — Automation rule CRUD.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional

from backend.database import get_db
from backend.models.rule import Rule, TriggerType, ActionType, EventTypeFilter
from backend.models.user import User
from backend.routes.auth import get_current_admin

router = APIRouter(prefix="/rules", tags=["Rules"])


# ─── Schemas ─────────────────────────────────────────────────────────────────

class RuleCreate(BaseModel):
    name: str
    description: Optional[str] = None
    trigger_type: TriggerType
    trigger_value: int = 1
    event_type_filter: EventTypeFilter = EventTypeFilter.all
    action: ActionType = ActionType.send_both
    email_subject_template: Optional[str] = None
    message_template: str


class RuleOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    trigger_type: str
    trigger_value: int
    event_type_filter: str
    action: str
    email_subject_template: Optional[str]
    message_template: str
    is_active: bool

    class Config:
        from_attributes = True


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.get("/", response_model=list[RuleOut])
async def list_rules(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Rule).order_by(Rule.created_at.desc()))
    return result.scalars().all()


@router.post("/", response_model=RuleOut, status_code=201)
async def create_rule(
    data: RuleCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    rule = Rule(**data.model_dump())
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.put("/{rule_id}", response_model=RuleOut)
async def update_rule(
    rule_id: int,
    data: RuleCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Rule).where(Rule.id == rule_id))
    rule = result.scalars().first()
    if not rule:
        raise HTTPException(404, "Rule not found")
    for key, val in data.model_dump().items():
        setattr(rule, key, val)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.patch("/{rule_id}/toggle")
async def toggle_rule(
    rule_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Enable or disable a rule without deleting it."""
    result = await db.execute(select(Rule).where(Rule.id == rule_id))
    rule = result.scalars().first()
    if not rule:
        raise HTTPException(404, "Rule not found")
    rule.is_active = not rule.is_active
    await db.commit()
    return {"id": rule.id, "is_active": rule.is_active}


@router.delete("/{rule_id}")
async def delete_rule(
    rule_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Rule).where(Rule.id == rule_id))
    rule = result.scalars().first()
    if not rule:
        raise HTTPException(404, "Rule not found")
    await db.delete(rule)
    await db.commit()
    return {"message": "Rule deleted"}
