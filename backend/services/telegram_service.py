"""
services/telegram_service.py — Send messages via Telegram Bot API.
"""

from telegram import Bot
from telegram.error import TelegramError
from backend.config import get_settings

settings = get_settings()

# Singleton bot instance
_bot: Bot | None = None


def get_bot() -> Bot:
    global _bot
    if _bot is None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise RuntimeError("TELEGRAM_BOT_TOKEN not set in .env")
        _bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
    return _bot


async def send_telegram(
    chat_id: str,
    message: str,
    parse_mode: str = "Markdown",
) -> tuple[bool, str]:
    """
    Send a message to a specific Telegram chat.
    Returns (success: bool, error_message: str)
    """
    try:
        bot = get_bot()
        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=parse_mode,
        )
        return True, ""
    except TelegramError as e:
        error = f"Telegram failed to chat_id {chat_id}: {str(e)}"
        print(f"[TELEGRAM ERROR] {error}")
        return False, error
    except Exception as e:
        return False, str(e)


async def send_bulk_telegram(
    recipients: list[dict],   # [{"chat_id": ..., "name": ..., "message": ...}]
) -> dict:
    """
    Send personalized Telegram messages to multiple students.
    Returns {"sent": int, "failed": int, "errors": list}
    """
    sent = 0
    failed = 0
    errors = []

    for r in recipients:
        if not r.get("chat_id"):
            failed += 1
            errors.append(f"No Telegram chat_id for: {r.get('name', 'unknown')}")
            continue

        ok, err = await send_telegram(r["chat_id"], r["message"])
        if ok:
            sent += 1
        else:
            failed += 1
            errors.append(err)

    return {"sent": sent, "failed": failed, "errors": errors}


def format_reminder(
    student_name: str,
    event_title: str,
    event_type: str,
    event_date: str,
    venue: str = "",
    extra: str = "",
) -> str:
    """Format a standard Telegram reminder message with Markdown."""
    type_emoji = {
        "exam": "📝",
        "assignment": "📚",
        "notice": "📢",
        "holiday": "🎉",
        "workshop": "🔧",
        "other": "📌",
    }.get(event_type.lower(), "📌")

    msg = f"""{type_emoji} *{settings.COLLEGE_SHORT_NAME} Reminder*

Hello *{student_name}*!

*{event_title}*
📅 Date: {event_date}"""

    if venue:
        msg += f"\n📍 Venue: {venue}"

    if extra:
        msg += f"\n\n{extra}"

    msg += f"\n\n_— {settings.COLLEGE_NAME}_"
    return msg
