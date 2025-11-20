from __future__ import annotations
from dataclasses import dataclass
import pandas as pd


@dataclass
class Zone:
    kind: str  # "supply" | "demand" | "fvg"
    low: float
    high: float
    origin_time: pd.Timestamp
    mitigated: bool = False
    direction: str | None = None  # "bearish" | "bullish" for FVG, None for supply/demand


def detect_fvg(df: pd.DataFrame) -> list[Zone]:
    """
    Simple 3-candle FVG detection:
    - Bullish FVG: low[n+1] > high[n-1]
    - Bearish FVG: high[n+1] < low[n-1]
    Returns unmitigated gaps (no close fully filled after origin).
    """
    zones: list[Zone] = []
    for i in range(1, len(df) - 1):
        p0 = df.iloc[i - 1]
        p2 = df.iloc[i + 1]
        # bearish gap (for shorts) - price gaps down
        if p2["high"] < p0["low"]:
            zone = Zone(kind="fvg", low=p2["high"], high=p0["low"], origin_time=df.index[i], direction="bearish")
            # Check if gap is mitigated (filled) by checking subsequent candles
            if not _is_mitigated(df, i, zone):
                zones.append(zone)
        # bullish gap (for longs) - price gaps up
        if p2["low"] > p0["high"]:
            zone = Zone(kind="fvg", low=p0["high"], high=p2["low"], origin_time=df.index[i], direction="bullish")
            # Check if gap is mitigated (filled) by checking subsequent candles
            if not _is_mitigated(df, i, zone):
                zones.append(zone)
    return merge_overlaps(zones)


def _is_mitigated(df: pd.DataFrame, origin_idx: int, zone: Zone) -> bool:
    """
    Check if an FVG has been mitigated (filled) by checking if any candle
    after the origin has fully filled the gap.
    A gap is considered mitigated if any close price enters the gap range.
    """
    if origin_idx >= len(df) - 1:
        return False
    
    # Check all candles after the origin
    for j in range(origin_idx + 1, len(df)):
        candle = df.iloc[j]
        # If any candle's low goes below the zone high (for bullish FVG) or
        # any candle's high goes above the zone low (for bearish FVG),
        # the gap is considered filled
        if candle["low"] < zone.high and candle["high"] > zone.low:
            # Gap is filled if price fully enters the zone
            if zone.low <= candle["close"] <= zone.high or zone.low <= candle["open"] <= zone.high:
                return True
    return False


def detect_supply_demand(df: pd.DataFrame, lookback: int = 300) -> list[Zone]:
    """
    Detect Supply and Demand zones based on notable price movements on daily timeframe.
    Detects zones from notable moves, filtering out tiny fluctuations.
    
    - Demand (Buyers): Areas where price had a notable move UP (≥2%) from a consolidation area.
      Buyers are waiting in these areas, hoping price re-enters for another move up.
    - Supply (Sellers): Areas where price had a notable move DOWN (≥2%) from a consolidation area.
      Sellers are waiting in these areas, hoping price re-enters for another move down.
    
    Criteria for daily timeframe:
    1. Consolidation/base area: 2-5 days with reasonable range (≤3% of price)
    2. Followed by notable price movement: ≥2% move in 7-12 days
    3. The consolidation area becomes the supply/demand zone
    4. Only keep the most significant zones (top 5 of each type)
    """
    df = df.tail(lookback)
    zones: list[Zone] = []
    
    # For daily timeframe, require notable moves (at least 2% move)
    min_jump_pct = 0.02  # 2% minimum for notable moves
    
    # Require consolidation periods for daily timeframe
    consolidation_days = 2  # Look back 2-5 days for consolidation
    consolidation_max_days = 5
    
    # Look ahead to confirm the move was notable
    move_confirmation_days = 7  # Look ahead 7-12 days to confirm move
    
    for i in range(consolidation_max_days, len(df) - move_confirmation_days):
        # Look back 2-5 days for a consolidation/base area
        base_start = max(0, i - consolidation_max_days)
        base_end = i
        base_candles = df.iloc[base_start:base_end]
        
        if len(base_candles) < consolidation_days:
            continue
        
        # Calculate base range (consolidation area)
        base_high = base_candles["high"].max()
        base_low = base_candles["low"].min()
        base_range = base_high - base_low
        base_mid = (base_high + base_low) / 2
        
        if base_range == 0:
            continue
        
        # Require reasonable consolidation: range should be ≤3% of the base price
        consolidation_pct = base_range / base_mid
        if consolidation_pct > 0.03:  # More than 3% range = too choppy
            continue
        
        # Look ahead 7-12 days for notable price movement
        future_start = i + 1
        future_end = min(len(df), i + move_confirmation_days + 5)
        future_candles = df.iloc[future_start:future_end]
        
        if len(future_candles) < move_confirmation_days:
            continue
        
        future_high = future_candles["high"].max()
        future_low = future_candles["low"].min()
        current_price = df.iloc[i]["close"]
        
        # DEMAND ZONE (Buyers Here): Price had MAJOR move UP
        # Check for significant UP move - price rises significantly above the base
        if future_high > base_high:
            rise_pct = (future_high - base_high) / current_price
            if rise_pct >= min_jump_pct:
                # This is a demand zone - price had a MAJOR jump UP from this area
                # Buyers are waiting here, hoping price re-enters for another move up
                zones.append(Zone(
                    kind="demand",
                    low=float(base_low),
                    high=float(base_high),
                    origin_time=df.index[i]
                ))
        
        # SUPPLY ZONE (Sellers Here): Price had MAJOR move DOWN
        # Check for significant DOWN move - price drops significantly below the base
        if future_low < base_low:
            drop_pct = (base_low - future_low) / current_price
            if drop_pct >= min_jump_pct:
                # This is a supply zone - price had a MAJOR jump DOWN from this area
                # Sellers are waiting here, hoping price re-enters for another move down
                zones.append(Zone(
                    kind="supply",
                    low=float(base_low),
                    high=float(base_high),
                    origin_time=df.index[i]
                ))
    
    # Merge overlapping zones
    zones = merge_overlaps(zones)
    
    # Filter to only keep the most significant zones (top 3-5 of each type)
    # Sort by how recent they are and how significant the move was
    demand_zones = [z for z in zones if z.kind == "demand"]
    supply_zones = [z for z in zones if z.kind == "supply"]
    
    # Keep only the most recent and significant zones (max 5 of each type)
    # Sort by origin_time (most recent first), then take top 5
    demand_zones = sorted(demand_zones, key=lambda z: z.origin_time, reverse=True)[:5]
    supply_zones = sorted(supply_zones, key=lambda z: z.origin_time, reverse=True)[:5]
    
    return demand_zones + supply_zones


def merge_overlaps(zones: list[Zone]) -> list[Zone]:
    zones = sorted(zones, key=lambda z: (z.low, z.high))
    merged: list[Zone] = []
    for z in zones:
        if not merged:
            merged.append(z)
            continue
        last = merged[-1]
        if z.low <= last.high and z.kind == last.kind:
            last.high = max(last.high, z.high)
            last.low = min(last.low, z.low)
        else:
            merged.append(z)
    return merged


def has_historical_demand_zone_that_worked(df: pd.DataFrame, current_price: float, lookback_candles: int = 100) -> bool:
    """
    Check if there's a historical demand zone (to the left) where price previously
    went up after entering that zone. This validates long setups.
    
    Returns True if a demand zone exists before current price and price moved up after it.
    """
    if len(df) < 10:
        return False
    
    # Get historical data before current price (look to the left)
    current_idx = len(df) - 1
    start_idx = max(0, current_idx - lookback_candles)
    historical_df = df.iloc[start_idx:current_idx]
    
    if len(historical_df) < 5:
        return False
    
    # Detect demand zones in historical data
    demand_zones = detect_supply_demand(historical_df, lookback=len(historical_df))
    demand_zones = [z for z in demand_zones if z.kind == "demand"]
    
    for zone in demand_zones:
        # Find when this zone was created - find the closest index
        try:
            if zone.origin_time in historical_df.index:
                zone_idx = historical_df.index.get_loc(zone.origin_time)
            else:
                # Find the closest timestamp
                time_diffs = (historical_df.index - zone.origin_time).abs()
                zone_idx = time_diffs.idxmin()
                zone_idx = historical_df.index.get_loc(zone_idx)
        except (KeyError, ValueError):
            continue
        
        # Check if price entered this zone and then went up
        # Look for candles after zone origin where price was in the zone
        for i in range(zone_idx, len(historical_df)):
            candle = historical_df.iloc[i]
            # Check if price entered the demand zone
            if zone.low <= candle["close"] <= zone.high or zone.low <= candle["low"] <= zone.high:
                # Check if price moved up after entering (look at next 5-10 candles)
                look_ahead = min(10, len(historical_df) - i - 1)
                if look_ahead > 0:
                    future_candles = historical_df.iloc[i + 1:i + 1 + look_ahead]
                    if len(future_candles) > 0:
                        # Check if price moved significantly up
                        max_future_high = future_candles["high"].max()
                        entry_price = candle["close"]
                        if max_future_high > entry_price * 1.01:  # At least 1% move up
                            return True
    
    return False


def has_historical_resistance_break(df: pd.DataFrame, current_price: float, lookback_candles: int = 100) -> bool:
    """
    Check if there was a previous resistance break (price broke above a resistance level).
    This validates long setups by showing price has momentum to break through resistance.
    
    Returns True if price previously broke above a resistance level.
    """
    if len(df) < 20:
        return False
    
    # Get historical data before current price
    current_idx = len(df) - 1
    start_idx = max(0, current_idx - lookback_candles)
    historical_df = df.iloc[start_idx:current_idx]
    
    if len(historical_df) < 10:
        return False
    
    # Find resistance levels (local highs that were tested)
    # Look for swing highs that were broken above
    window = 5
    for i in range(window, len(historical_df) - window):
        # Check if this is a local high (resistance)
        local_high = historical_df.iloc[i]["high"]
        is_resistance = True
        
        # Check if it's a local maximum
        for j in range(max(0, i - window), min(len(historical_df), i + window + 1)):
            if j != i and historical_df.iloc[j]["high"] > local_high:
                is_resistance = False
                break
        
        if not is_resistance:
            continue
        
        # Check if price later broke above this resistance
        resistance_level = local_high
        for j in range(i + 1, len(historical_df)):
            candle = historical_df.iloc[j]
            # If price closed above resistance, it's a break
            if candle["close"] > resistance_level * 1.001:  # Small buffer for noise
                # Check if price continued up after break
                look_ahead = min(5, len(historical_df) - j - 1)
                if look_ahead > 0:
                    future_candles = historical_df.iloc[j + 1:j + 1 + look_ahead]
                    if len(future_candles) > 0:
                        # Price should stay above or continue up
                        if future_candles["close"].min() > resistance_level * 0.998:
                            return True
    
    return False


def has_historical_support_break(df: pd.DataFrame, current_price: float, lookback_candles: int = 100) -> bool:
    """
    Check if there was a previous support break (price broke below a support level and went down).
    This validates short setups by showing price previously broke below support and continued down.
    When price returns to that area, it's likely to break down again.
    
    Returns True if price previously broke below a support level and went down.
    """
    if len(df) < 20:
        return False
    
    # Get historical data before current price
    current_idx = len(df) - 1
    start_idx = max(0, current_idx - lookback_candles)
    historical_df = df.iloc[start_idx:current_idx]
    
    if len(historical_df) < 10:
        return False
    
    # Find support levels (local lows that were tested)
    # Look for swing lows that were broken below
    window = 5
    for i in range(window, len(historical_df) - window):
        # Check if this is a local low (support)
        local_low = historical_df.iloc[i]["low"]
        is_support = True
        
        # Check if it's a local minimum
        for j in range(max(0, i - window), min(len(historical_df), i + window + 1)):
            if j != i and historical_df.iloc[j]["low"] < local_low:
                is_support = False
                break
        
        if not is_support:
            continue
        
        # Check if price later broke below this support
        support_level = local_low
        for j in range(i + 1, len(historical_df)):
            candle = historical_df.iloc[j]
            # If price closed below support, it's a break
            if candle["close"] < support_level * 0.999:  # Small buffer for noise
                # Check if price continued down after break
                look_ahead = min(5, len(historical_df) - j - 1)
                if look_ahead > 0:
                    future_candles = historical_df.iloc[j + 1:j + 1 + look_ahead]
                    if len(future_candles) > 0:
                        # Price should stay below or continue down
                        if future_candles["close"].max() < support_level * 1.002:
                            return True
    
    return False


def has_historical_supply_zone_that_worked(df: pd.DataFrame, current_price: float, lookback_candles: int = 100) -> bool:
    """
    Check if there's a historical supply zone (to the left) where price previously
    went down after entering that zone. This validates short setups.
    
    Returns True if a supply zone exists before current price and price moved down after it.
    """
    if len(df) < 10:
        return False
    
    # Get historical data before current price (look to the left)
    current_idx = len(df) - 1
    start_idx = max(0, current_idx - lookback_candles)
    historical_df = df.iloc[start_idx:current_idx]
    
    if len(historical_df) < 5:
        return False
    
    # Detect supply zones in historical data
    supply_zones = detect_supply_demand(historical_df, lookback=len(historical_df))
    supply_zones = [z for z in supply_zones if z.kind == "supply"]
    
    for zone in supply_zones:
        # Find when this zone was created - find the closest index
        try:
            if zone.origin_time in historical_df.index:
                zone_idx = historical_df.index.get_loc(zone.origin_time)
            else:
                # Find the closest timestamp
                time_diffs = (historical_df.index - zone.origin_time).abs()
                zone_idx = time_diffs.idxmin()
                zone_idx = historical_df.index.get_loc(zone_idx)
        except (KeyError, ValueError):
            continue
        
        # Check if price entered this zone and then went down
        # Look for candles after zone origin where price was in the zone
        for i in range(zone_idx, len(historical_df)):
            candle = historical_df.iloc[i]
            # Check if price entered the supply zone
            if zone.low <= candle["close"] <= zone.high or zone.low <= candle["high"] <= zone.high:
                # Check if price moved down after entering (look at next 5-10 candles)
                look_ahead = min(10, len(historical_df) - i - 1)
                if look_ahead > 0:
                    future_candles = historical_df.iloc[i + 1:i + 1 + look_ahead]
                    if len(future_candles) > 0:
                        # Check if price moved significantly down
                        min_future_low = future_candles["low"].min()
                        entry_price = candle["close"]
                        if min_future_low < entry_price * 0.99:  # At least 1% move down
                            return True
    
    return False


