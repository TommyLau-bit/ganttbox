"""
Zone mitigation detection service.
Detects when supply/demand zones or FVGs have been filled/mitigated.
"""
from __future__ import annotations
import pandas as pd
from ..analysis.zones import Zone


def check_zone_mitigation(df: pd.DataFrame, zone: Zone, origin_idx: int) -> bool:
    """
    Check if a zone has been mitigated (filled) by subsequent price action.
    
    A zone is considered mitigated if:
    - For demand zones: Price closes below the zone low
    - For supply zones: Price closes above the zone high
    - For FVG: Price fully fills the gap (closes within the gap range)
    
    Args:
        df: DataFrame with OHLC data
        zone: The zone to check
        origin_idx: Index where the zone originated
    
    Returns:
        True if zone is mitigated, False otherwise
    """
    if origin_idx >= len(df) - 1:
        return False
    
    # Check all candles after the origin
    for i in range(origin_idx + 1, len(df)):
        candle = df.iloc[i]
        
        if zone.kind == "demand":
            # Demand zone is mitigated if price closes below zone low
            if candle["close"] < zone.low:
                return True
        elif zone.kind == "supply":
            # Supply zone is mitigated if price closes above zone high
            if candle["close"] > zone.high:
                return True
        elif zone.kind == "fvg":
            # FVG is mitigated if price fully fills the gap
            # (closes within the gap range)
            if zone.low <= candle["close"] <= zone.high:
                return True
    
    return False


def mark_mitigated_zones(df: pd.DataFrame, zones: list[Zone]) -> list[Zone]:
    """
    Mark zones as mitigated if they've been filled.
    
    Args:
        df: DataFrame with OHLC data
        zones: List of zones to check
    
    Returns:
        List of zones with mitigated flag updated
    """
    for zone in zones:
        # Find the origin index
        try:
            origin_idx = df.index.get_loc(zone.origin_time)
        except (KeyError, ValueError):
            # If exact timestamp not found, find closest
            time_diffs = (df.index - zone.origin_time).abs()
            origin_idx = time_diffs.idxmin()
            origin_idx = df.index.get_loc(origin_idx)
        
        # Check if mitigated
        zone.mitigated = check_zone_mitigation(df, zone, origin_idx)
    
    return zones

