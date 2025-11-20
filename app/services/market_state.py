from __future__ import annotations
from datetime import datetime, timedelta
from typing import Optional
import pandas as pd

from ..config import settings
from ..data.provider import get_provider
from ..analysis.gantt import detect_daily_gantt_leg, build_equilibrium_box
from ..analysis.zones import detect_fvg, detect_supply_demand

_cache: Optional[dict] = None
_cache_time: Optional[datetime] = None
_cache_ttl = timedelta(seconds=30)  # Cache for 30 seconds


async def get_current_equilibrium() -> dict:
    global _cache, _cache_time
    
    # Return cached data if still fresh
    if _cache is not None and _cache_time is not None:
        if datetime.now() - _cache_time < _cache_ttl:
            return _cache
    
    # Fetch fresh data
    provider = get_provider()
    try:
        # Get weekly data to detect trend reversals (swing high and swing low)
        weekly = await provider.get_ohlc(settings.symbol, "W", limit=200)
        # Get daily data for chart display - fetch more to cover longer history
        daily = await provider.get_ohlc(settings.symbol, "D", limit=1000)
        # Get H1 for current price only
        h1 = await provider.get_ohlc(settings.symbol, "H1", limit=1)
    except Exception as e:
        error_result = {"error": str(e), "symbol": settings.symbol}
        # Cache errors for shorter time to retry faster
        _cache = error_result
        _cache_time = datetime.now()
        return error_result
    
    if weekly.empty or daily.empty or h1.empty:
        error_result = {"error": "No data returned from provider", "symbol": settings.symbol}
        _cache = error_result
        _cache_time = datetime.now()
        return error_result
    
    price = float(h1["close"].iloc[-1])
    try:
        # Use weekly timeframe - just find highest high and lowest low
        leg = detect_daily_gantt_leg(weekly, current_price=price)
    except Exception as e:
        error_result = {"error": str(e), "symbol": settings.symbol}
        _cache = error_result
        _cache_time = datetime.now()
        return error_result
    
    box = build_equilibrium_box(leg)
    
    # Prepare chart data - show recent price action (last 30 days)
    # This focuses on current price action and makes it more visible
    start_date = pd.Timestamp.now() - pd.Timedelta(days=30)
    
    # Filter daily candles from 30 days ago to present
    filtered_daily = daily[(daily.index >= start_date) & (daily.index <= pd.Timestamp.now())]
    
    # Limit to maximum 30 candles to focus on recent action
    if len(filtered_daily) > 30:
        filtered_daily = filtered_daily.tail(30)
    
    # Sort by time to ensure chronological order
    filtered_daily = filtered_daily.sort_index()
    
    chart_data = []
    for idx, row in filtered_daily.iterrows():
        chart_data.append({
            "time": idx.isoformat(),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"])
        })
    
    # Detect zones (FVG, Supply, Demand) from FULL daily data (not just filtered 30 days)
    # We need more historical data to find significant zones
    fvg_zones = detect_fvg(daily)
    supply_demand_zones = detect_supply_demand(daily, lookback=len(daily))
    all_zones = fvg_zones + supply_demand_zones
    
    # Filter zones that are within the swing range (box high to box low)
    # A zone is relevant if it overlaps with the swing range
    # Also filter FVG zones based on direction: SHORT = bearish FVG, LONG = bullish FVG
    relevant_zones = []
    box_direction = box.direction  # "SHORT" or "LONG"
    
    for zone in all_zones:
        # Zone overlaps if: zone.high >= box.low AND zone.low <= box.high
        if zone.high >= box.low and zone.low <= box.high:
            # Filter FVG zones by direction
            if zone.kind == "fvg":
                # For SHORT: only show bearish FVGs
                # For LONG: only show bullish FVGs
                if box_direction == "SHORT" and zone.direction != "bearish":
                    continue
                if box_direction == "LONG" and zone.direction != "bullish":
                    continue
            
            relevant_zones.append({
                "kind": zone.kind,
                "low": float(zone.low),
                "high": float(zone.high),
                "origin_time": zone.origin_time.isoformat(),
                "mitigated": zone.mitigated,
                "direction": zone.direction  # Include direction for FVG zones
            })
    
    # Keep H1 price for current price (most accurate), but chart shows daily candles
    
    result = {
        "symbol": settings.symbol,
        "price": price,
        "equilibrium_box": box.to_dict(),
        "markers": box.to_markers(),
        "chart_data": chart_data,  # Add candlestick data for chart
        "zones": relevant_zones,  # Add zones for labeling on chart
    }
    
    # Update cache
    _cache = result
    _cache_time = datetime.now()
    return result


