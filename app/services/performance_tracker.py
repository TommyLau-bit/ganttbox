"""
Performance tracking service to check if alerts hit TP or SL.
"""
from __future__ import annotations
from datetime import datetime
from ..storage.models import Alert, get_session
from ..data.provider import get_provider
from ..config import settings


async def check_alert_outcomes():
    """
    Check all open alerts to see if TP or SL was hit.
    Updates the alert records with outcome information.
    """
    provider = get_provider()
    
    with get_session() as session:
        # Get all open alerts (outcome is None or "open")
        open_alerts = session.query(Alert).filter(
            (Alert.outcome.is_(None)) | (Alert.outcome == "open")
        ).all()
        
        if not open_alerts:
            return
        
        # Get current price
        try:
            h1 = await provider.get_ohlc(settings.symbol, "H1", limit=1)
            if h1.empty:
                return
            current_price = float(h1["close"].iloc[-1])
        except Exception as e:
            print(f"Error fetching current price: {e}")
            return
        
        updated_count = 0
        
        for alert in open_alerts:
            # Check if TP was hit (for long: price >= TP, for short: price <= TP)
            tp_hit = False
            if alert.direction == "long" and current_price >= alert.tp:
                tp_hit = True
            elif alert.direction == "short" and current_price <= alert.tp:
                tp_hit = True
            
            # Check if SL was hit (for long: price <= SL, for short: price >= SL)
            sl_hit = False
            if alert.direction == "long" and current_price <= alert.sl:
                sl_hit = True
            elif alert.direction == "short" and current_price >= alert.sl:
                sl_hit = True
            
            # Update alert if outcome occurred
            if tp_hit:
                alert.outcome = "tp_hit"
                alert.outcome_price = current_price
                alert.outcome_time = datetime.utcnow()
                updated_count += 1
            elif sl_hit:
                alert.outcome = "sl_hit"
                alert.outcome_price = current_price
                alert.outcome_time = datetime.utcnow()
                updated_count += 1
        
        if updated_count > 0:
            session.commit()
            print(f"✅ Updated {updated_count} alert(s) with outcomes")


async def calculate_performance_metrics() -> dict:
    """
    Calculate overall performance metrics from all alerts.
    Returns a dictionary with win rate, avg R:R, etc.
    """
    with get_session() as session:
        total = session.query(Alert).count()
        
        tp_hit = session.query(Alert).filter(Alert.outcome == "tp_hit").count()
        sl_hit = session.query(Alert).filter(Alert.outcome == "sl_hit").count()
        closed = tp_hit + sl_hit
        
        win_rate = (tp_hit / closed * 100) if closed > 0 else 0.0
        
        # Calculate average R:R
        closed_alerts = session.query(Alert).filter(
            (Alert.outcome == "tp_hit") | (Alert.outcome == "sl_hit")
        ).all()
        
        total_rr = 0.0
        count = 0
        for alert in closed_alerts:
            risk = abs(alert.price - alert.sl)
            reward = abs(alert.tp - alert.price)
            if risk > 0:
                rr = reward / risk
                total_rr += rr
                count += 1
        
        avg_rr = total_rr / count if count > 0 else 0.0
        
        return {
            "total_alerts": total,
            "tp_hit": tp_hit,
            "sl_hit": sl_hit,
            "closed_alerts": closed,
            "win_rate": round(win_rate, 2),
            "avg_risk_reward": round(avg_rr, 2),
        }

