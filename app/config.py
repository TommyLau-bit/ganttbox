import os
from dotenv import load_dotenv
from pydantic import BaseModel, EmailStr, field_validator
from email_validator import validate_email, EmailNotValidError


load_dotenv()


class Settings(BaseModel):
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./ganttgold.db")
    data_provider: str = os.getenv("DATA_PROVIDER", "alphavantage")
    symbol: str = os.getenv("SYMBOL", "XAUUSD")

    # AlphaVantage
    alphavantage_api_key: str | None = os.getenv("ALPHAVANTAGE_API_KEY")

    # TwelveData
    twelvedata_api_key: str | None = os.getenv("TWELVEDATA_API_KEY")
    
    # OpenAI (for ChatGPT swing detection)
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")

    # Notifications
    telegram_bot_token: str | None = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str | None = os.getenv("TELEGRAM_CHAT_ID")
    discord_webhook_url: str | None = os.getenv("DISCORD_WEBHOOK_URL")
    pushover_user_key: str | None = os.getenv("PUSHOVER_USER_KEY")
    pushover_api_token: str | None = os.getenv("PUSHOVER_API_TOKEN")
    twilio_account_sid: str | None = os.getenv("TWILIO_ACCOUNT_SID")
    twilio_auth_token: str | None = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_from_number: str | None = os.getenv("TWILIO_FROM_NUMBER")
    twilio_to_number: str | None = os.getenv("TWILIO_TO_NUMBER")
    smtp_host: str | None = os.getenv("SMTP_HOST")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str | None = os.getenv("SMTP_USERNAME")
    smtp_password: str | None = os.getenv("SMTP_PASSWORD")
    smtp_from_email: str | None = os.getenv("SMTP_FROM_EMAIL")
    alert_recipient_email: str | None = os.getenv("ALERT_RECIPIENT_EMAIL")
    
    # Webhooks
    webhook_url: str | None = os.getenv("WEBHOOK_URL")

    @field_validator("smtp_from_email", "alert_recipient_email")
    @classmethod
    def validate_emails(cls, v: str | None) -> str | None:
        """Validate email addresses if provided"""
        if v:
            v = v.strip()  # Remove any whitespace
            try:
                validate_email(v, check_deliverability=False)
            except EmailNotValidError as e:
                raise ValueError(f"Invalid email address: {v} - {e}")
        return v


settings = Settings()


