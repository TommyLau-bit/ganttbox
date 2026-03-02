# GanttGold

**Precision swing trading app for XAU/USD (Gold)** — real-time equilibrium box detection, supply/demand zones, automated signal generation, and multi-channel alerts.

---

## Features

- **Equilibrium box (Gantt)** — Weekly swing high/low detection to define premium/discount and 0%/50%/100% levels. Uses AI (ChatGPT) when available, with algorithmic fallback.
- **Supply / demand zones** — Order-block style zones on H4 and H1 with mitigation tracking.
- **FVG (Fair Value Gaps)** — Bullish and bearish gap detection with mitigation checks.
- **Signal evaluation** — Confluence of Gantt bias + zone type (e.g. discount + demand = long). TP/SL from zone and Gantt box.
- **Scheduled checks** — Evaluates every 5 minutes during market hours (24/5 for XAU/USD); outcome tracking every minute.
- **Alerts** — Telegram, Discord, email (SMTP), SMS (Twilio), Pushover, and optional webhooks. Snooze and deduplication (same zone within 1 hour).
- **API & dashboards** — FastAPI with Swagger/ReDoc, equilibrium preview (HTML + Chart.js), alert list/stats/dashboard, market status.

---

## Requirements

- Python 3.10+
- API keys for at least one **market data** source and (optional) **notifications** and **OpenAI**

---

## Quick start

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/gantttrade.git
cd gantttrade
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment

Copy the example env and add your keys:

```bash
cp .env.example .env
# Edit .env with your API keys and notification settings
```

**Minimum for market + equilibrium:**

- **Market data** — Either:
  - `DATA_PROVIDER=alphavantage` and `ALPHAVANTAGE_API_KEY=...`, or  
  - `DATA_PROVIDER=twelvedata` and `TWELVEDATA_API_KEY=...`  
  *(TwelveData is recommended for weekly data used by the Gantt box.)*
- **OpenAI (optional but recommended)** — `OPENAI_API_KEY=...` for AI swing detection; otherwise algorithmic detection is used.

**Optional notifications** — Set any you want:

- Telegram: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- Discord: `DISCORD_WEBHOOK_URL`
- Email: `SMTP_*`, `ALERT_RECIPIENT_EMAIL`
- SMS: Twilio `TWILIO_*`
- Pushover: `PUSHOVER_USER_KEY`, `PUSHOVER_API_TOKEN`
- Webhook: `WEBHOOK_URL`

See [Email setup](email_setup_guide.md) and `setup_telegram_guide.txt` for details.

### 3. Run

```bash
python -m app.run
```

- API: **http://localhost:8000**
- Docs: http://localhost:8000/docs  
- Equilibrium preview: http://localhost:8000/market/equilibrium/preview  
- Alert dashboard: http://localhost:8000/alerts/dashboard  

---

## Configuration (.env)

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | SQLAlchemy DB URL | `sqlite:///./ganttgold.db` |
| `DATA_PROVIDER` | `alphavantage` or `twelvedata` | `alphavantage` |
| `SYMBOL` | Instrument | `XAUUSD` |
| `ALPHAVANTAGE_API_KEY` | AlphaVantage API key | — |
| `TWELVEDATA_API_KEY` | TwelveData API key | — |
| `OPENAI_API_KEY` | OpenAI API key (for AI swing detection) | — |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Telegram bot | — |
| `DISCORD_WEBHOOK_URL` | Discord webhook | — |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | SMTP for email alerts | — |
| `SMTP_FROM_EMAIL`, `ALERT_RECIPIENT_EMAIL` | Sender and recipient | — |
| `TWILIO_*` | Twilio SMS | — |
| `PUSHOVER_USER_KEY`, `PUSHOVER_API_TOKEN` | Pushover | — |
| `WEBHOOK_URL` | Optional webhook for signal payloads | — |

---

## API overview

| Endpoint | Description |
|----------|-------------|
| `GET /health` | Health check |
| `GET /market/equilibrium` | Current equilibrium box + price (JSON) |
| `GET /market/equilibrium/preview` | Visual dashboard (HTML) |
| `GET /market/equilibrium/export` | Export box data (JSON) |
| `GET /market/status` | Market open/closed (XAU/USD 24/5) |
| `GET /alerts/` | List/filter alerts |
| `GET /alerts/stats` | Performance stats |
| `GET /alerts/dashboard` | Alert history dashboard (HTML) |
| `POST /alerts/{id}/snooze` | Snooze alert (body: `{"hours": N}`) |
| `POST /alerts/{id}/unsnooze` | Remove snooze |
| `GET /docs`, `GET /redoc` | OpenAPI docs |

---

## Project structure

```
gantttrade/
├── app/
│   ├── main.py              # FastAPI app
│   ├── run.py               # Entrypoint (uvicorn + scheduler)
│   ├── config.py            # Settings from env
│   ├── analysis/
│   │   ├── gantt.py         # Equilibrium box (Gantt leg) logic
│   │   ├── ai_swing_detector.py   # ChatGPT swing high/low
│   │   ├── swing_detector.py      # Algorithmic swing fallback
│   │   └── zones.py         # Supply/demand + FVG
│   ├── engine/
│   │   ├── scheduler.py     # 5-min evaluation, 1-min outcome check
│   │   └── evaluator.py    # Signal generation (bias + zones → TP/SL)
│   ├── data/
│   │   └── provider.py     # AlphaVantage / TwelveData
│   ├── routes/
│   │   ├── health.py
│   │   ├── market.py       # Equilibrium, preview, export, status
│   │   └── alerts.py       # List, stats, dashboard, snooze
│   ├── services/
│   │   ├── market_state.py # Current equilibrium + chart data
│   │   ├── market_hours.py # XAU/USD open/closed
│   │   ├── performance_tracker.py  # Alert outcome (TP/SL)
│   │   ├── webhook.py
│   │   └── zone_mitigation.py
│   ├── alerts/
│   │   └── notify.py       # Telegram, Discord, email, SMS, Pushover
│   └── storage/
│       ├── db.py           # SQLAlchemy engine/session
│       └── models.py       # Alert model
├── tests/
├── requirements.txt
├── .env.example
├── email_setup_guide.md
├── setup_telegram_guide.txt
└── README.md
```

---

## How it works

1. **Equilibrium box** — From weekly OHLC, the app finds the most recent major swing high and swing low (AI or algorithmic). That defines a “Gantt leg”: high, low, mid, and direction (LONG/SHORT). Price above mid = premium (favor shorts), below mid = discount (favor longs).
2. **Zones** — On H4 and H1 it detects supply zones, demand zones, and FVGs, and tracks whether they’re mitigated.
3. **Signals** — When price is inside a zone and Gantt bias aligns (e.g. discount + demand → long), it generates a signal with TP (Gantt high or low) and SL (opposite side of zone + buffer).
4. **Alerts** — Signals are deduplicated by zone (1-hour window), checked for snooze, then sent to all configured channels and stored as alerts. Outcomes (TP/SL hit) are updated periodically.

---

## Tests

```bash
pytest
```

---

## License

Use and modify as you like. No warranty; for educational and personal use. Trading involves risk.
