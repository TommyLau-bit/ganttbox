"""
Market hours awareness service.
Determines if XAU/USD market is currently open for trading.
"""
from __future__ import annotations
from datetime import datetime, time
import pytz


def is_market_open(utc_now: datetime | None = None) -> bool:
    """
    Check if XAU/USD market is currently open.
    
    XAU/USD (Gold) trades 24/5 (Monday 00:00 UTC to Friday 23:59 UTC).
    Market closes Friday 23:59 UTC and reopens Monday 00:00 UTC.
    
    Args:
        utc_now: Current UTC time (defaults to datetime.utcnow())
    
    Returns:
        True if market is open, False otherwise
    """
    if utc_now is None:
        utc_now = datetime.utcnow()
    
    # Convert to UTC if timezone-aware
    if utc_now.tzinfo is not None:
        utc_now = utc_now.astimezone(pytz.UTC).replace(tzinfo=None)
    
    # Get day of week (0 = Monday, 6 = Sunday)
    weekday = utc_now.weekday()
    
    # Market is closed on weekends (Saturday = 5, Sunday = 6)
    if weekday >= 5:  # Saturday or Sunday
        return False
    
    # Market is open Monday-Friday
    return True


def get_market_status() -> dict:
    """
    Get current market status information.
    
    Returns:
        Dictionary with market status details
    """
    now = datetime.utcnow()
    is_open = is_market_open(now)
    weekday = now.weekday()
    
    status = {
        "is_open": is_open,
        "current_time_utc": now.isoformat(),
        "day_of_week": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][weekday],
    }
    
    if not is_open:
        # Calculate when market will reopen
        if weekday == 5:  # Saturday
            # Market reopens Monday 00:00 UTC
            days_until_monday = 2
        elif weekday == 6:  # Sunday
            # Market reopens Monday 00:00 UTC
            days_until_monday = 1
        else:
            days_until_monday = 0
        
        from datetime import timedelta
        next_open = (now + timedelta(days=days_until_monday)).replace(hour=0, minute=0, second=0, microsecond=0)
        status["next_open_utc"] = next_open.isoformat()
        status["hours_until_open"] = (next_open - now).total_seconds() / 3600
    
    return status

