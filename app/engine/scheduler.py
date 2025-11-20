import asyncio
from datetime import datetime
import pandas as pd
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from ..config import settings
from ..data.provider import get_provider
from ..engine.evaluator import evaluate
from ..analysis.gantt import detect_daily_gantt_leg, detect_daily_gantt_leg_for_long, build_equilibrium_box
from ..alerts.notify import send_all_notifications
from ..storage.models import Alert, get_session
from ..storage.db import init_db
from ..services.performance_tracker import check_alert_outcomes
from ..services.webhook import send_webhook
from ..services.market_hours import is_market_open


async def run_once():
    # Check if market is open (only evaluate during trading hours)
    if not is_market_open():
        print("⏸️  Market is closed - skipping signal evaluation")
        return
    
    provider = get_provider()
    symbol = settings.symbol
    # Use weekly data for gantt detection (consistent with UI)
    weekly = await provider.get_ohlc(symbol, "W", limit=200)
    daily = await provider.get_ohlc(symbol, "D", limit=200)
    h4 = await provider.get_ohlc(symbol, "H4", limit=400)
    h1 = await provider.get_ohlc(symbol, "H1", limit=800)
    price = float(h1["close"].iloc[-1])
    
    # Get both short and long Gantt legs using weekly data (consistent with UI)
    leg_short = detect_daily_gantt_leg(weekly, current_price=price)
    box_short = build_equilibrium_box(leg_short)
    leg_long = detect_daily_gantt_leg_for_long(weekly, current_price=price)
    box_long = build_equilibrium_box(leg_long) if leg_long else None
    
    signals = evaluate(symbol, daily, h4, h1, price, leg=leg_short, weekly=weekly)
    
    # Deduplication: Check for recent alerts for the same zone (within last hour)
    from datetime import timedelta
    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
    
    for sig in signals:
        # Use appropriate box based on signal direction
        box = box_long if sig.direction == "long" and box_long else box_short
        
        # Check if we've already sent an alert for this zone recently or if it's snoozed
        with get_session() as check_session:
            from datetime import datetime
            now = datetime.utcnow()
            
            recent_alert = check_session.query(Alert).filter(
                Alert.symbol == symbol,
                Alert.direction == sig.direction,
                Alert.zone_type == sig.zone.kind,
                Alert.zone_low == sig.zone.low,
                Alert.zone_high == sig.zone.high,
                Alert.created_at >= one_hour_ago
            ).first()
            
            if recent_alert:
                # Check if this zone is snoozed
                if recent_alert.snoozed_until and recent_alert.snoozed_until > now:
                    # Zone is still snoozed - skip
                    continue
                # Skip this signal - we already alerted for this zone recently
                continue
        
        # Format notification text with better structure
        direction_emoji = "🟢" if sig.direction == "long" else "🔴"
        text = (
            f"{direction_emoji} {symbol} {sig.direction.upper()} SIGNAL\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📍 Price: {price:.2f}\n"
            f"📊 Bias: {sig.bias.upper()}\n"
            f"🎯 Zone: {sig.zone.kind.upper()} ({sig.zone.low:.2f} - {sig.zone.high:.2f})\n"
            f"📈 Gantt: {box.low:.2f} / {box.mid:.2f} / {box.high:.2f}\n"
            f"✅ TP: {sig.tp:.2f}\n"
            f"❌ SL: {sig.sl:.2f}\n"
            f"━━━━━━━━━━━━━━━━━━━━"
        )
        
        # Send to all notification channels (high priority for trading signals)
        await send_all_notifications(text, priority="high", include_sms=False)
        
        # Send webhook if configured
        webhook_payload = {
            "symbol": symbol,
            "direction": sig.direction,
            "price": price,
            "bias": sig.bias,
            "zone": {
                "type": sig.zone.kind,
                "low": sig.zone.low,
                "high": sig.zone.high,
            },
            "equilibrium_box": {
                "high": box.high,
                "mid": box.mid,
                "low": box.low,
            },
            "tp": sig.tp,
            "sl": sig.sl,
            "rationale": sig.rationale,
            "timestamp": datetime.utcnow().isoformat(),
        }
        await send_webhook(webhook_payload)
        
        with get_session() as session:
            row = Alert(
                symbol=symbol,
                timeframe=sig.timeframe,
                direction=sig.direction,
                bias=sig.bias,
                zone_type=sig.zone.kind,
                zone_low=sig.zone.low,
                zone_high=sig.zone.high,
                tp=sig.tp,
                sl=sig.sl,
                price=price,
                rationale=sig.rationale,
                gantt_high=box.high,
                gantt_mid=box.mid,
                gantt_low=box.low,
                outcome="open",  # Mark as open when created
            )
            session.add(row)
            session.commit()


def start_scheduler():
    init_db()
    scheduler = AsyncIOScheduler()
    # Run signal evaluation every 5 minutes
    scheduler.add_job(lambda: asyncio.create_task(run_once()), "interval", minutes=5, next_run_time=datetime.now())
    # Check alert outcomes every 1 minute (to catch TP/SL hits quickly)
    scheduler.add_job(lambda: asyncio.create_task(check_alert_outcomes()), "interval", minutes=1, next_run_time=datetime.now())
    scheduler.start()


