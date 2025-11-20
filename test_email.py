#!/usr/bin/env python3
"""Test script to send a test email notification"""
import asyncio
from app.alerts.notify import send_email, send_all_notifications


def test_email():
    """Send a test email"""
    test_message = (
        "🟢 TEST EMAIL - GanttGold Alert System\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📍 This is a test notification\n"
        "📊 Email system is working correctly!\n"
        "✅ If you received this, your email configuration is correct.\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    
    print("Sending test email...")
    try:
        send_email(test_message, priority="normal")
        print("✅ Test email sent successfully!")
        print("Please check your inbox (and spam folder if you don't see it).")
    except Exception as e:
        print(f"❌ Error sending email: {e}")
        print("\nPlease check your .env file configuration:")
        print("- SMTP_HOST")
        print("- SMTP_PORT")
        print("- SMTP_USERNAME")
        print("- SMTP_PASSWORD")
        print("- SMTP_FROM_EMAIL")
        print("- ALERT_RECIPIENT_EMAIL")


async def test_all_notifications():
    """Test all notification channels"""
    test_message = (
        "🟢 TEST - GanttGold Alert System\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📍 This is a test notification\n"
        "📊 All notification systems are being tested!\n"
        "✅ If you received this, your configuration is correct.\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    
    print("Sending test notifications to all configured channels...")
    try:
        await send_all_notifications(test_message, priority="normal", include_sms=False)
        print("✅ Test notifications sent successfully!")
        print("Please check:")
        print("- Email inbox (and spam folder)")
        print("- Telegram (if configured)")
        print("- Discord (if configured)")
        print("- Pushover (if configured)")
    except Exception as e:
        print(f"❌ Error sending notifications: {e}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        # Test all notification channels
        asyncio.run(test_all_notifications())
    else:
        # Test email only
        test_email()

