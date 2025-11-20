from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import pandas as pd
import numpy as np


@dataclass
class SwingPoint:
    """Represents a detected swing point with confidence score"""
    timestamp: pd.Timestamp
    price: float
    swing_type: str  # 'high' or 'low'
    confidence: float  # 0.0 to 1.0
    confirmation_signals: int  # Number of confirmation signals


class EnhancedSwingDetector:
    """
    AI-enhanced swing detection using multiple confirmation signals and pattern recognition.
    
    Uses:
    - Pivot point detection with multiple window sizes
    - Trend confirmation using moving averages
    - Price action patterns (higher highs/lower lows)
    - Momentum confirmation
    - Volume/volatility patterns (if available)
    """
    
    def __init__(self, min_confidence: float = 0.6):
        self.min_confidence = min_confidence
    
    def detect_swings(self, df: pd.DataFrame) -> tuple[list[SwingPoint], list[SwingPoint]]:
        """
        Detect swing highs and swing lows with confidence scoring.
        
        Returns:
            Tuple of (swing_highs, swing_lows) lists, sorted by timestamp (most recent first)
        """
        if len(df) < 10:
            return [], []
        
        df = df.copy().sort_index()
        
        # Calculate technical indicators for confirmation
        closes = df["close"]
        highs = df["high"]
        lows = df["low"]
        
        # Moving averages for trend confirmation
        sma_8 = closes.rolling(window=8, min_periods=1).mean()
        sma_13 = closes.rolling(window=13, min_periods=1).mean()
        
        # Calculate momentum
        momentum = closes.diff(3)
        
        swing_highs = []
        swing_lows = []
        
        # Use multiple window sizes for pivot detection
        windows = [3, 5, 7]
        
        for i in range(max(windows), len(df) - max(windows)):
            ts = df.index[i]
            high_val = float(highs.iloc[i])
            low_val = float(lows.iloc[i])
            close_val = float(closes.iloc[i])
            
            # Check for swing high with multiple confirmations
            high_confidence = self._evaluate_swing_high(
                df, i, high_val, close_val, sma_8, sma_13, momentum, windows
            )
            if high_confidence >= self.min_confidence:
                swing_highs.append(SwingPoint(
                    timestamp=ts,
                    price=high_val,
                    swing_type='high',
                    confidence=high_confidence,
                    confirmation_signals=self._count_high_signals(df, i, windows)
                ))
            
            # Check for swing low with multiple confirmations
            low_confidence = self._evaluate_swing_low(
                df, i, low_val, close_val, sma_8, sma_13, momentum, windows
            )
            if low_confidence >= self.min_confidence:
                swing_lows.append(SwingPoint(
                    timestamp=ts,
                    price=low_val,
                    swing_type='low',
                    confidence=low_confidence,
                    confirmation_signals=self._count_low_signals(df, i, windows)
                ))
        
        # Sort by timestamp (most recent first)
        swing_highs.sort(key=lambda x: x.timestamp, reverse=True)
        swing_lows.sort(key=lambda x: x.timestamp, reverse=True)
        
        return swing_highs, swing_lows
    
    def _evaluate_swing_high(
        self, df: pd.DataFrame, idx: int, high_val: float, close_val: float,
        sma_8: pd.Series, sma_13: pd.Series, momentum: pd.Series, windows: list[int]
    ) -> float:
        """Evaluate confidence that this is a swing high"""
        confidence = 0.0
        signals = 0
        
        # Signal 1: Pivot high detection (multiple window sizes)
        for window in windows:
            if idx >= window and idx < len(df) - window:
                prev_highs = df["high"].iloc[idx - window:idx]
                next_highs = df["high"].iloc[idx + 1:idx + window + 1]
                if (high_val >= prev_highs.max() and high_val >= next_highs.max()):
                    confidence += 0.25
                    signals += 1
                    break  # Only count once
        
        # Signal 2: Trend reversal confirmation
        if idx > 0 and idx < len(df) - 1:
            # Price was rising before, starts falling after
            prev_close = df["close"].iloc[idx - 1]
            next_close = df["close"].iloc[idx + 1]
            if close_val > prev_close and next_close < close_val:
                confidence += 0.20
                signals += 1
        
        # Signal 3: Moving average crossover (bearish)
        if idx > 0:
            if sma_8.iloc[idx] < sma_8.iloc[idx - 1] or sma_13.iloc[idx] < sma_13.iloc[idx - 1]:
                confidence += 0.15
                signals += 1
        
        # Signal 4: Momentum confirmation (negative momentum after)
        if idx < len(momentum) - 1:
            if momentum.iloc[idx + 1] < 0:
                confidence += 0.15
                signals += 1
        
        # Signal 5: Higher high pattern (this high is higher than previous swing)
        if idx >= 5:
            recent_highs = df["high"].iloc[idx - 5:idx]
            if high_val > recent_highs.max():
                confidence += 0.10
                signals += 1
        
        # Signal 6: Price action - strong rejection (long upper wick)
        if idx < len(df):
            open_val = df["open"].iloc[idx]
            body = abs(close_val - open_val)
            upper_wick = high_val - max(close_val, open_val)
            if upper_wick > body * 0.5:  # Significant upper wick
                confidence += 0.15
                signals += 1
        
        return min(confidence, 1.0)
    
    def _evaluate_swing_low(
        self, df: pd.DataFrame, idx: int, low_val: float, close_val: float,
        sma_8: pd.Series, sma_13: pd.Series, momentum: pd.Series, windows: list[int]
    ) -> float:
        """Evaluate confidence that this is a swing low"""
        confidence = 0.0
        signals = 0
        
        # Signal 1: Pivot low detection (multiple window sizes)
        for window in windows:
            if idx >= window and idx < len(df) - window:
                prev_lows = df["low"].iloc[idx - window:idx]
                next_lows = df["low"].iloc[idx + 1:idx + window + 1]
                if (low_val <= prev_lows.min() and low_val <= next_lows.min()):
                    confidence += 0.25
                    signals += 1
                    break  # Only count once
        
        # Signal 2: Trend reversal confirmation
        if idx > 0 and idx < len(df) - 1:
            # Price was falling before, starts rising after
            prev_close = df["close"].iloc[idx - 1]
            next_close = df["close"].iloc[idx + 1]
            if close_val < prev_close and next_close > close_val:
                confidence += 0.20
                signals += 1
        
        # Signal 3: Moving average crossover (bullish)
        if idx > 0:
            if sma_8.iloc[idx] > sma_8.iloc[idx - 1] or sma_13.iloc[idx] > sma_13.iloc[idx - 1]:
                confidence += 0.15
                signals += 1
        
        # Signal 4: Momentum confirmation (positive momentum after)
        if idx < len(momentum) - 1:
            if momentum.iloc[idx + 1] > 0:
                confidence += 0.15
                signals += 1
        
        # Signal 5: Lower low pattern (this low is lower than previous swing)
        if idx >= 5:
            recent_lows = df["low"].iloc[idx - 5:idx]
            if low_val < recent_lows.min():
                confidence += 0.10
                signals += 1
        
        # Signal 6: Price action - strong rejection (long lower wick)
        if idx < len(df):
            open_val = df["open"].iloc[idx]
            body = abs(close_val - open_val)
            lower_wick = min(close_val, open_val) - low_val
            if lower_wick > body * 0.5:  # Significant lower wick
                confidence += 0.15
                signals += 1
        
        return min(confidence, 1.0)
    
    def _count_high_signals(self, df: pd.DataFrame, idx: int, windows: list[int]) -> int:
        """Count how many confirmation signals for swing high"""
        count = 0
        for window in windows:
            if idx >= window and idx < len(df) - window:
                high_val = df["high"].iloc[idx]
                prev_highs = df["high"].iloc[idx - window:idx]
                next_highs = df["high"].iloc[idx + 1:idx + window + 1]
                if (high_val >= prev_highs.max() and high_val >= next_highs.max()):
                    count += 1
                    break
        return count
    
    def _count_low_signals(self, df: pd.DataFrame, idx: int, windows: list[int]) -> int:
        """Count how many confirmation signals for swing low"""
        count = 0
        for window in windows:
            if idx >= window and idx < len(df) - window:
                low_val = df["low"].iloc[idx]
                prev_lows = df["low"].iloc[idx - window:idx]
                next_lows = df["low"].iloc[idx + 1:idx + window + 1]
                if (low_val <= prev_lows.min() and low_val <= next_lows.min()):
                    count += 1
                    break
        return count


def detect_swings_enhanced(weekly_df: pd.DataFrame, current_price: float) -> tuple[Optional[SwingPoint], Optional[SwingPoint]]:
    """
    Enhanced swing detection using AI-style pattern recognition.
    
    Returns:
        Tuple of (most_recent_swing_high, most_recent_swing_low)
    """
    if weekly_df.empty:
        raise ValueError("weekly dataframe is empty")
    
    detector = EnhancedSwingDetector(min_confidence=0.5)
    swing_highs, swing_lows = detector.detect_swings(weekly_df)
    
    # Get most recent swing high and low
    most_recent_high = swing_highs[0] if swing_highs else None
    most_recent_low = swing_lows[0] if swing_lows else None
    
    # Fallback to highest/lowest if no confident swings found
    if most_recent_high is None:
        idx_max = weekly_df["high"].idxmax()
        most_recent_high = SwingPoint(
            timestamp=idx_max,
            price=float(weekly_df.loc[idx_max, "high"]),
            swing_type='high',
            confidence=0.5,
            confirmation_signals=1
        )
    
    if most_recent_low is None:
        idx_min = weekly_df["low"].idxmin()
        most_recent_low = SwingPoint(
            timestamp=idx_min,
            price=float(weekly_df.loc[idx_min, "low"]),
            swing_type='low',
            confidence=0.5,
            confirmation_signals=1
        )
    
    return most_recent_high, most_recent_low

