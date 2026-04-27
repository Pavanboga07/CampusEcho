"""
bot/telegram_bot.py — Telegram bot command handlers.
Handles student registration and AI query replies.
"""

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes, ConversationHandler,
)
from sqlalchemy import select
from backend.database import AsyncSessionLocal
from backend.models.user import User, UserRole
from backend.models.enquiry import Enquiry, EnquiryChannel
from backend.models.event import Event
from backend.services.ai_service import ai_service
from backend.config import get_settings
from datetime import datetime, timezone, timedelta

settings = get_settings()

# Conversation state
WAITING_FOR_ROLL = 1


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start — begin student registration."""
    await update.message.reply_text(
        f"🎓 *Welcome to {settings.COLLEGE_SHORT_NAME} Notify Bot!*\n\n"
        f"_{settings.COLLEGE_NAME}_\n"
        f"AIDS Department\n\n"
        "Please enter your *Roll Number* to register and receive updates:",
        parse_mode="Markdown",
    )
    return WAITING_FOR_ROLL


async def receive_roll_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Match roll number to student in DB and save chat_id."""
    roll_no = update.message.text.strip().upper()
    chat_id = str(update.effective_chat.id)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.roll_number == roll_no, User.role == UserRole.student)
        )
        student = result.scalars().first()

        if not student:
            await update.message.reply_text(
                f"❌ Roll number *{roll_no}* not found.\n"
                "Please check your roll number or contact your coordinator.",
                parse_mode="Markdown",
            )
            return WAITING_FOR_ROLL

        # Register chat_id
        student.telegram_chat_id = chat_id
        student.telegram_registered = True
        await db.commit()

    await update.message.reply_text(
        f"✅ *Registered successfully!*\n\n"
        f"Welcome, *{student.name}*!\n"
        f"Roll No: `{roll_no}`\n"
        f"Year: {student.year}\n\n"
        "You'll now receive all college updates here.\n"
        "You can also ask me any question! 🤖",
        parse_mode="Markdown",
    )
    return ConversationHandler.END


async def upcoming(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/upcoming — show events in next 7 days."""
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Event).where(
                Event.is_active == True,
                Event.event_date >= now,
                Event.event_date <= now + timedelta(days=7),
            ).order_by(Event.event_date).limit(5)
        )
        events = result.scalars().all()

    if not events:
        await update.message.reply_text("📅 No upcoming events in the next 7 days.")
        return

    msg = "📅 *Upcoming Events (Next 7 Days)*\n\n"
    for e in events:
        date_str = e.event_date.strftime("%d %b %Y, %I:%M %p")
        msg += f"• *{e.title}*\n  📌 {e.event_type.upper()} | 🗓 {date_str}\n\n"

    await update.message.reply_text(msg, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/help — show available commands."""
    await update.message.reply_text(
        "🤖 *Available Commands*\n\n"
        "/start — Register with your roll number\n"
        "/upcoming — View upcoming events\n"
        "/help — Show this message\n\n"
        "Or just type any question and I'll answer it! 💬",
        parse_mode="Markdown",
    )


async def handle_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle free-text messages — route to AI."""
    user_text = update.message.text
    chat_id = str(update.effective_chat.id)

    await update.message.reply_text("🤔 Let me check that for you...")

    # Find student
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.telegram_chat_id == chat_id)
        )
        student = result.scalars().first()
        student_name = student.name if student else "Student"

        # Get upcoming events for context
        now = datetime.now(timezone.utc)
        events_result = await db.execute(
            select(Event).where(
                Event.is_active == True,
                Event.event_date >= now,
                Event.event_date <= now + timedelta(days=30),
            ).limit(10)
        )
        upcoming_events = [
            {"title": e.title, "event_type": e.event_type,
             "event_date": e.event_date.strftime("%d %b %Y")}
            for e in events_result.scalars().all()
        ]

        # AI response
        ai_response, priority = await ai_service.answer_query(
            query=user_text,
            student_name=student_name,
            upcoming_events=upcoming_events,
        )

        # Save enquiry
        enquiry = Enquiry(
            student_id=student.id if student else None,
            sender_name=student_name,
            channel=EnquiryChannel.telegram,
            original_query=user_text,
            ai_response=ai_response,
            priority=priority,
        )
        db.add(enquiry)
        await db.commit()

    priority_tag = "🔴 *[URGENT — Admin Notified]*\n\n" if priority == "high" else ""
    await update.message.reply_text(
        f"{priority_tag}{ai_response}",
        parse_mode="Markdown",
    )


def create_bot_app() -> Application:
    """Build and return the Telegram bot application."""
    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN not set in .env")

    app = Application.builder().token(token).build()

    # Registration conversation
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={WAITING_FOR_ROLL: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_roll_number)]},
        fallbacks=[],
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler("upcoming", upcoming))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_query))

    return app
