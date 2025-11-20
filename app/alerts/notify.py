from __future__ import annotations
import json
import smtplib
from email.mime.text import MIMEText
import httpx
from ..config import settings


async def send_telegram(text: str, priority: str = "normal") -> None:
    """Send Telegram notification - instant push to mobile devices"""
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    # Add emoji based on priority
    emoji = "🚨" if priority == "high" else "📊" if priority == "normal" else "ℹ️"
    formatted_text = f"{emoji} {text}"
    async with httpx.AsyncClient(timeout=15) as client:
        try:
            await client.post(url, json={"chat_id": settings.telegram_chat_id, "text": formatted_text})
        except Exception:
            pass  # Fail silently to not interrupt other notifications


async def send_discord(text: str, priority: str = "normal") -> None:
    """Send Discord notification via webhook"""
    if not settings.discord_webhook_url:
        return
    # Add emoji and formatting based on priority
    emoji = "🚨" if priority == "high" else "📊" if priority == "normal" else "ℹ️"
    formatted_text = f"{emoji} {text}"
    async with httpx.AsyncClient(timeout=15) as client:
        try:
            await client.post(settings.discord_webhook_url, json={"content": formatted_text})
        except Exception:
            pass


async def send_pushover(text: str, priority: int = 0) -> None:
    """
    Send Pushover notification - instant push to mobile devices
    Priority: -2 (silent), -1 (quiet), 0 (normal), 1 (high), 2 (emergency)
    """
    if not settings.pushover_user_key or not settings.pushover_api_token:
        return
    url = "https://api.pushover.net/1/messages.json"
    data = {
        "token": settings.pushover_api_token,
        "user": settings.pushover_user_key,
        "message": text,
        "priority": priority,
        "title": "GanttGold Alert",
    }
    async with httpx.AsyncClient(timeout=15) as client:
        try:
            await client.post(url, data=data)
        except Exception:
            pass


async def send_sms(text: str) -> None:
    """Send SMS via Twilio - for critical alerts only"""
    if not all([
        settings.twilio_account_sid,
        settings.twilio_auth_token,
        settings.twilio_from_number,
        settings.twilio_to_number,
    ]):
        return
    
    # Truncate message to SMS limit (160 chars)
    if len(text) > 160:
        text = text[:157] + "..."
    
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
    auth = (settings.twilio_account_sid, settings.twilio_auth_token)
    data = {
        "From": settings.twilio_from_number,
        "To": settings.twilio_to_number,
        "Body": text,
    }
    async with httpx.AsyncClient(timeout=15) as client:
        try:
            await client.post(url, auth=auth, data=data)
        except Exception:
            pass


def send_email(text: str, priority: str = "normal") -> None:
    """Send email notification"""
    if not (settings.smtp_host and settings.smtp_from_email and settings.alert_recipient_email):
        print("⚠️  Email not configured: Missing SMTP settings")
        return
    
    # Validate emails are properly formatted
    try:
        from email_validator import validate_email
        validate_email(settings.smtp_from_email, check_deliverability=False)
        validate_email(settings.alert_recipient_email, check_deliverability=False)
    except Exception as e:
        print(f"⚠️  Invalid email configuration: {e}")
        return
    
    msg = MIMEText(text)
    priority_prefix = "[HIGH PRIORITY] " if priority == "high" else ""
    msg["Subject"] = f"{priority_prefix}GanttGold Alert"
    msg["From"] = settings.smtp_from_email
    msg["To"] = settings.alert_recipient_email
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            if settings.smtp_username and settings.smtp_password:
                server.starttls()
                server.login(settings.smtp_username, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [settings.alert_recipient_email], msg.as_string())
            print(f"✅ Email sent successfully to {settings.alert_recipient_email}")
    except smtplib.SMTPAuthenticationError as e:
        print(f"❌ Email authentication failed: {e}")
        print("💡 For Gmail, you need to use an App Password, not your regular password.")
        print("   Get one at: https://myaccount.google.com/apppasswords")
    except Exception as e:
        print(f"❌ Error sending email: {e}")


async def send_all_notifications(text: str, priority: str = "normal", include_sms: bool = False) -> None:
    """
    Send notifications through all configured channels.
    Priority: "normal" or "high"
    include_sms: Only send SMS for high priority alerts (to avoid costs)
    """
    # Determine Pushover priority
    pushover_priority = 1 if priority == "high" else 0
    
    # Send to all fast notification channels
    await send_telegram(text, priority=priority)
    await send_discord(text, priority=priority)
    await send_pushover(text, priority=pushover_priority)
    
    # Email (slower but reliable backup)
    send_email(text, priority=priority)
    
    # SMS only for high priority (to avoid costs)
    if include_sms and priority == "high":
        await send_sms(text)


