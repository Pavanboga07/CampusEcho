"""
services/email_service.py — Async Gmail SMTP email sender.
"""

import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
from backend.config import get_settings

settings = get_settings()


# ─── HTML email wrapper ──────────────────────────────────────────────────────

def _build_html_email(student_name: str, subject: str, body_html: str) -> str:
    """Wraps body content in a branded HTML email template."""
    year = datetime.now().year
    return f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background:#f4f6f9; margin:0; padding:0; }}
    .container {{ max-width:600px; margin:30px auto; background:#ffffff;
                  border-radius:12px; overflow:hidden; box-shadow:0 4px 20px rgba(0,0,0,0.08); }}
    .header {{ background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
               padding:30px; text-align:center; }}
    .header h1 {{ color:#e94560; margin:0; font-size:22px; letter-spacing:1px; }}
    .header p  {{ color:#a8b2d8; margin:5px 0 0; font-size:13px; }}
    .body {{ padding:30px; color:#333; line-height:1.7; }}
    .body h2 {{ color:#1a1a2e; font-size:20px; }}
    .footer {{ background:#f4f6f9; padding:16px; text-align:center;
               font-size:12px; color:#888; }}
    .badge {{ display:inline-block; background:#e94560; color:#fff;
              padding:4px 12px; border-radius:20px; font-size:12px; margin-bottom:12px; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>🎓 {settings.COLLEGE_NAME}</h1>
      <p>AIDS Department — Automated Notifications</p>
    </div>
    <div class="body">
      <span class="badge">{settings.COLLEGE_SHORT_NAME}</span>
      <h2>{subject}</h2>
      <p>Dear <strong>{student_name}</strong>,</p>
      {body_html}
      <br>
      <p style="color:#666; font-size:13px;">
        This is an automated message. Please do not reply to this email.<br>
        For queries, contact your department coordinator.
      </p>
    </div>
    <div class="footer">
      © {year} {settings.COLLEGE_NAME}. All rights reserved.<br>
      AIDS Department | Automated Communication System
    </div>
  </div>
</body>
</html>
"""


# ─── Sender ──────────────────────────────────────────────────────────────────

async def send_email(
    to_email: str,
    subject: str,
    body_html: str,
    student_name: str = "Student",
) -> tuple[bool, str]:
    """
    Send a branded HTML email.
    Returns (success: bool, error_message: str)
    """
    if not settings.GMAIL_USER or not settings.GMAIL_APP_PASSWORD:
        return False, "Gmail credentials not configured in .env"

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.GMAIL_USER}>"
        msg["To"] = to_email
        msg["Subject"] = f"[{settings.COLLEGE_SHORT_NAME}] {subject}"

        html_content = _build_html_email(student_name, subject, body_html)
        msg.attach(MIMEText(html_content, "html"))

        await aiosmtplib.send(
            msg,
            hostname="smtp.gmail.com",
            port=587,
            start_tls=True,
            username=settings.GMAIL_USER,
            password=settings.GMAIL_APP_PASSWORD,
        )
        return True, ""

    except Exception as e:
        error = f"Email failed to {to_email}: {str(e)}"
        print(f"[EMAIL ERROR] {error}")
        return False, error


async def send_bulk_email(
    recipients: list[dict],   # [{"email": ..., "name": ...}]
    subject: str,
    body_html: str,
) -> dict:
    """
    Send emails to multiple recipients.
    Returns {"sent": int, "failed": int, "errors": list}
    """
    sent = 0
    failed = 0
    errors = []

    for recipient in recipients:
        ok, err = await send_email(
            to_email=recipient["email"],
            subject=subject,
            body_html=body_html,
            student_name=recipient.get("name", "Student"),
        )
        if ok:
            sent += 1
        else:
            failed += 1
            errors.append(err)

    return {"sent": sent, "failed": failed, "errors": errors}
