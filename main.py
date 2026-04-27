"""
main.py — FastAPI application entry point.
Starts the API server, scheduler, and Telegram bot together.
"""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from backend.database import init_db
from backend.services.scheduler import start_scheduler, stop_scheduler
from backend.config import get_settings

settings = get_settings()


# ─── Lifespan (startup / shutdown) ───────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # STARTUP
    print(f"[STARTUP] Starting {settings.COLLEGE_SHORT_NAME} Communication System...")
    await init_db()
    start_scheduler()

    # Start Telegram bot in a background task so conflicts never crash the API
    if settings.TELEGRAM_BOT_TOKEN and "YOUR_BOT_TOKEN" not in settings.TELEGRAM_BOT_TOKEN and "PASTE_YOUR" not in settings.TELEGRAM_BOT_TOKEN:
        async def _run_bot():
            try:
                from backend.bot.telegram_bot import create_bot_app
                bot_app = create_bot_app()
                await bot_app.initialize()
                await bot_app.start()
                await bot_app.updater.start_polling(drop_pending_updates=True)
                print("[BOT] Telegram Bot started (polling)")
                app.state.bot_app = bot_app
            except Exception as e:
                print(f"[BOT] Could not start Telegram bot: {e}")
        asyncio.create_task(_run_bot())
    else:
        print("[BOT] Telegram bot token not configured — skipping.")

    yield

    # SHUTDOWN
    print("[SHUTDOWN] Shutting down...")
    stop_scheduler()
    if hasattr(app.state, "bot_app"):
        await app.state.bot_app.updater.stop()
        await app.state.bot_app.stop()
        await app.state.bot_app.shutdown()
    print("[SHUTDOWN] Shutdown complete.")


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(
    title=f"{settings.COLLEGE_NAME} — AI Communication System",
    description="Automated communication platform for AIDS department",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow the frontend to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Lock down in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routes ──────────────────────────────────────────────────────────────────

from backend.routes import auth, events, rules, students, dashboard

app.include_router(auth.router)
app.include_router(events.router)
app.include_router(rules.router)
app.include_router(students.router)
app.include_router(dashboard.router)


@app.get("/")
async def root():
    return {
        "system": settings.COLLEGE_NAME,
        "department": settings.DEPARTMENT,
        "status": "running",
        "ai_provider": settings.AI_PROVIDER,
        "docs": "/docs",
    }


# ─── Serve Frontend ──────────────────────────────────────────────────────────

frontend_path = os.path.join(os.path.dirname(__file__), "frontend")
if os.path.exists(frontend_path):
    app.mount("/app", StaticFiles(directory=frontend_path, html=True), name="frontend")
