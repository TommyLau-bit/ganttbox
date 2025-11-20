from __future__ import annotations
from dataclasses import dataclass
import pandas as pd


@dataclass
class GanttLeg:
    high: float
    low: float
    high_time: pd.Timestamp
    low_time: pd.Timestamp

    @property
    def mid(self) -> float:
        return (self.high + self.low) / 2.0

    def bias(self, price: float) -> str:
        return "premium" if price > self.mid else "discount"
    
    @property
    def direction(self) -> str:
        """
        Determine if this is a bearish (SHORT) or bullish (LONG) gantt box.
        - Bearish: High came first, then low (looking for shorts)
        - Bullish: Low came first, then high (looking for longs)
        """
        if self.high_time < self.low_time:
            return "SHORT"  # High came first, then low - bearish
        else:
            return "LONG"  # Low came first, then high - bullish


@dataclass
class EquilibriumBox:
    high: float
    mid: float
    low: float
    high_time: pd.Timestamp
    low_time: pd.Timestamp
    direction: str  # "SHORT" or "LONG"

    def to_markers(self) -> dict:
        return {
            "high": {"label": "100%", "price": self.high, "time": self.high_time.isoformat()},
            "mid": {"label": "50%", "price": self.mid},
            "low": {"label": "0%", "price": self.low, "time": self.low_time.isoformat()},
        }

    def to_dict(self) -> dict:
        return {
            "high": self.high,
            "mid": self.mid,
            "low": self.low,
            "high_time": self.high_time.isoformat(),
            "low_time": self.low_time.isoformat(),
            "direction": self.direction,
        }


def detect_daily_gantt_leg(
    weekly_df: pd.DataFrame,
    current_price: float,
    lookback: int = 160,
    pivot_window: int = 5,
) -> GanttLeg:
    """
    Determine the equilibrium box using ChatGPT for swing detection.
    
    Uses ChatGPT to analyze weekly price data and identify the most recent
    swing high (uptrend reversal) and swing low (downtrend reversal).
    Falls back to algorithmic detection if ChatGPT is unavailable.
    """
    if weekly_df.empty:
        raise ValueError("weekly dataframe is empty")

    # Try ChatGPT first, fallback to algorithmic detection
    try:
        from .ai_swing_detector import detect_swings_with_chatgpt
        swing_high, swing_low, high_time, low_time = detect_swings_with_chatgpt(
            weekly_df, current_price
        )
        return GanttLeg(
            high=swing_high,
            low=swing_low,
            high_time=high_time,
            low_time=low_time
        )
    except Exception as e:
        # Fallback to enhanced algorithmic detection
        print(f"ChatGPT detection unavailable, using algorithmic fallback: {e}")
        from .swing_detector import detect_swings_enhanced
        swing_high, swing_low = detect_swings_enhanced(weekly_df, current_price)
        return GanttLeg(
            high=swing_high.price,
            low=swing_low.price,
            high_time=swing_high.timestamp,
            low_time=swing_low.timestamp
        )


def detect_daily_gantt_leg_for_long(
    daily_df: pd.DataFrame,
    current_price: float,
    lookback: int = 160,
    pivot_window: int = 3,
) -> GanttLeg | None:
    """
    Determine the active daily range for LONG positions by locating the most recent
    swing low followed by a swing high, where price is below the midpoint (discounted zone).

    - scans the last `lookback` days for pivot highs/lows
    - selects the latest swing low below price, followed by swing high above
    - ensures price is in discounted zone (below mid point)
    - returns None if no valid long setup is found
    """
    if daily_df.empty:
        raise ValueError("daily dataframe is empty")

    df = daily_df.tail(lookback).copy()
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.rolling(window=14, min_periods=1).mean().bfill().ffill().fillna(0)
    body_high = df[["open", "close"]].max(axis=1)
    body_low = df[["open", "close"]].min(axis=1)
    wick_up = df["high"] - body_high
    wick_down = body_low - df["low"]
    wick_factor_high = 1.5
    wick_factor_low = 2.5
    high_adj = df["high"].where(wick_up <= atr * wick_factor_high, body_high)
    low_adj = df["low"].where(wick_down <= atr * wick_factor_low, body_low)
    if len(df) < 30:
        high_cap = float(df["high"].max())
        low_floor = float(df["low"].min())
    else:
        high_cap = float(df["high"].quantile(0.99))
        low_floor = float(df["low"].quantile(0.01))

    def make_leg_for_long(low_val: float, high_val: float, low_time: pd.Timestamp, high_time: pd.Timestamp) -> GanttLeg | None:
        """Create leg for long: low to high, price must be below mid"""
        adj_high = min(high_val, high_cap)
        adj_low = max(low_val, low_floor)
        if not (adj_low <= current_price <= adj_high):
            return None
        leg = GanttLeg(high=adj_high, low=adj_low, high_time=high_time, low_time=low_time)
        # For long positions, price must be in discounted zone (below mid)
        if current_price >= leg.mid:
            return None
        return leg

    swings: list[tuple[str, pd.Timestamp, float]] = []
    for i in range(pivot_window, len(df) - pivot_window):
        ts = df.index[i]
        if high_adj.iloc[i] == high_adj.iloc[i - pivot_window : i + pivot_window + 1].max():
            swings.append(("high", ts, float(df.iloc[i]["high"])))
        if low_adj.iloc[i] == low_adj.iloc[i - pivot_window : i + pivot_window + 1].min():
            swings.append(("low", ts, float(df.iloc[i]["low"])))

    swings.sort(key=lambda s: s[1])

    if not swings:
        return None

    pivot_sequence: list[tuple[str, pd.Timestamp, float]] = []
    for kind, ts, px in swings:
        if not pivot_sequence or pivot_sequence[-1][0] != kind:
            pivot_sequence.append((kind, ts, px))
        else:
            pivot_sequence[-1] = (kind, ts, px)

    # Look for swing low followed by swing high (for long positions)
    for idx in range(len(pivot_sequence) - 1, 0, -1):
        kind_curr, ts_curr, px_curr = pivot_sequence[idx]
        kind_prev, ts_prev, px_prev = pivot_sequence[idx - 1]
        # For long: we want low followed by high
        if kind_prev == "low" and kind_curr == "high":
            leg = make_leg_for_long(px_prev, px_curr, ts_prev, ts_curr)
            if leg:
                return leg

    # Fallback: find nearest low below price and high above, ensuring low comes before high
    lows_below = [(px, ts) for kind, ts, px in pivot_sequence if kind == "low" and px <= current_price]
    highs_above = [(px, ts) for kind, ts, px in pivot_sequence if kind == "high" and px >= current_price]
    
    if lows_below and highs_above:
        # Find the most recent low that has a high after it
        for low_px, low_ts in sorted(lows_below, key=lambda t: t[1], reverse=True):
            for high_px, high_ts in highs_above:
                if high_ts > low_ts:  # High must come after low
                    leg = make_leg_for_long(low_px, high_px, low_ts, high_ts)
                    if leg:
                        return leg

    return None


def build_equilibrium_box(leg: GanttLeg) -> EquilibriumBox:
    return EquilibriumBox(
        high=leg.high,
        mid=leg.mid,
        low=leg.low,
        high_time=leg.high_time,
        low_time=leg.low_time,
        direction=leg.direction
    )


