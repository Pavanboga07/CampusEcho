"""
services/scheduler.py — APScheduler background job runner.
Runs rule engine every hour automatically.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
from backend.database import AsyncSessionLocal
from backend.services.rule_engine import run_rule_engine

scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")


async def _hourly_rule_check():
    """Called every hour — runs the full rule engine."""
    print(f"[SCHEDULER] Running rule engine at {datetime.now().strftime('%H:%M %d-%m-%Y')}")
    async with AsyncSessionLocal() as db:
        stats = await run_rule_engine(db)
        print(f"[SCHEDULER] Done: {stats}")


def start_scheduler():
    """Register all jobs and start the scheduler."""

    # Run rule engine every hour
    scheduler.add_job(
        _hourly_rule_check,
        trigger=IntervalTrigger(hours=1),
        id="hourly_rule_check",
        name="Hourly Rule Engine",
        replace_existing=True,
        max_instances=1,   # prevent overlap
    )

    # Also run once every morning at 8 AM (catches any overnight events)
    scheduler.add_job(
        _hourly_rule_check,
        trigger=CronTrigger(hour=8, minute=0),
        id="morning_rule_check",
        name="Morning Rule Engine (8 AM)",
        replace_existing=True,
    )

    scheduler.start()
    print("[SCHEDULER] Started. Rule engine runs every hour + 8 AM daily.")


def stop_scheduler():
    """Gracefully stop the scheduler on app shutdown."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        print("[SCHEDULER] Stopped.")
