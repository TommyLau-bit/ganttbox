# Email Setup Guide - Alternative Options

## Option 1: Outlook/Hotmail (Easier than Gmail)

Update your `.env` file with these settings:

```bash
SMTP_HOST=smtp-mail.outlook.com
SMTP_PORT=587
SMTP_USERNAME=your_email@outlook.com
SMTP_PASSWORD=your_regular_password
SMTP_FROM_EMAIL=your_email@outlook.com
ALERT_RECIPIENT_EMAIL=your_email@outlook.com
```

## Option 2: Yahoo Mail

```bash
SMTP_HOST=smtp.mail.yahoo.com
SMTP_PORT=587
SMTP_USERNAME=your_email@yahoo.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=your_email@yahoo.com
ALERT_RECIPIENT_EMAIL=your_email@yahoo.com
```

## Option 3: Use Telegram Instead (Recommended - Easiest!)

Telegram is much easier to set up and gives instant push notifications:

1. Open Telegram and search for @BotFather
2. Send `/newbot` and follow instructions
3. Copy the bot token
4. Send `/start` to your bot
5. Get your chat ID by visiting: https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
6. Look for "chat":{"id":123456789} - that's your chat ID

Then update `.env`:
```bash
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

## Option 4: Use Discord

1. Go to your Discord server settings
2. Integrations → Webhooks → New Webhook
3. Copy the webhook URL

Then update `.env`:
```bash
DISCORD_WEBHOOK_URL=your_webhook_url_here
```

