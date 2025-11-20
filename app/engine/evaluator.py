from __future__ import annotations
from dataclasses import dataclass
import pandas as pd
from ..analysis.gantt import detect_daily_gantt_leg, detect_daily_gantt_leg_for_long, GanttLeg
from ..analysis.zones import (
    detect_fvg,
    detect_supply_demand,
    Zone,
    has_historical_demand_zone_that_worked,
    has_historical_resistance_break,
    has_historical_support_break,
    has_historical_supply_zone_that_worked,
)


@dataclass
class Signal:
    direction: str  # long / short
    bias: str
    timeframe: str
    zone: Zone
    tp: float
    sl: float
    rationale: str


def pick_direction(bias: str, zone: Zone) -> str | None:
    if bias == "discount" and zone.kind in ("demand", "fvg"):
        return "long"
    if bias == "premium" and zone.kind in ("supply", "fvg"):
        return "short"
    return None


def make_tp_sl(direction: str, gantt_high: float, gantt_low: float, zone: Zone, buffer: float = 0.1) -> tuple[float, float]:
    if direction == "long":
        tp = gantt_high
        sl = zone.low - buffer
    else:
        tp = gantt_low
        sl = zone.high + buffer
    return tp, sl


def evaluate(
    symbol: str,
    daily: pd.DataFrame,
    h4: pd.DataFrame,
    h1: pd.DataFrame,
    price: float,
    leg: GanttLeg | None = None,
    weekly: pd.DataFrame | None = None,
) -> list[Signal]:
    signals: list[Signal] = []
    
    # Check for short positions (premium zone) - existing logic
    if leg is None:
        # Use weekly data if provided, otherwise fall back to daily
        if weekly is not None:
            leg = detect_daily_gantt_leg(weekly, current_price=price)
        else:
            leg = detect_daily_gantt_leg(daily, current_price=price)
    bias = leg.bias(price)
    zones = detect_supply_demand(h4) + detect_fvg(h4) + detect_supply_demand(h1) + detect_fvg(h1)
    
    for z in zones:
        direction = pick_direction(bias, z)
        if not direction:
            continue
        # if price currently within zone bounds
        if z.low <= price <= z.high:
            # For short positions, validate with historical supply zones OR support breaks
            has_supply_validation = False
            has_support_break = False
            if direction == "short":
                # Check if there's a historical supply zone that worked (price went down)
                has_supply_validation = (
                    has_historical_supply_zone_that_worked(h4, price, lookback_candles=150) or
                    has_historical_supply_zone_that_worked(h1, price, lookback_candles=200)
                )
                # Check if there's a historical support break (price broke below support and went down)
                has_support_break = (
                    has_historical_support_break(h4, price, lookback_candles=150) or
                    has_historical_support_break(h1, price, lookback_candles=200)
                )
                # Only generate signal if at least one validation exists
                if not (has_supply_validation or has_support_break):
                    continue  # Skip this signal if no historical validation
            
            tp, sl = make_tp_sl(direction, leg.high, leg.low, z)
            validation_note = ""
            if direction == "short":
                if has_supply_validation and has_support_break:
                    validation_note = " | validated by historical supply zone & support break"
                elif has_supply_validation:
                    validation_note = " | validated by historical supply zone"
                elif has_support_break:
                    validation_note = " | validated by historical support break"
            rationale = f"{symbol} {direction.upper()} | bias={bias} | zone={z.kind} [{z.low:.2f}-{z.high:.2f}]{validation_note}"
            signals.append(Signal(direction, bias, "H1/H4", z, tp, sl, rationale))
    
    # Check for long positions (discounted zone with FVG)
    # Use weekly data if provided, otherwise fall back to daily
    if weekly is not None:
        long_leg = detect_daily_gantt_leg_for_long(weekly, current_price=price)
    else:
        long_leg = detect_daily_gantt_leg_for_long(daily, current_price=price)
    if long_leg is not None:
        # Price must be in discounted zone (below mid)
        if price < long_leg.mid:
            # Get FVGs and filter for those within discounted zone (below mid)
            fvg_zones = detect_fvg(h4) + detect_fvg(h1)
            for fvg in fvg_zones:
                # FVG must be within discounted zone (below the Gantt mid point)
                if fvg.high <= long_leg.mid:
                    # Check if price is entering the FVG
                    if fvg.low <= price <= fvg.high:
                        # Validate with historical price action: demand zone OR resistance break
                        # Use both H4 and H1 data for validation
                        has_demand_validation = (
                            has_historical_demand_zone_that_worked(h4, price, lookback_candles=150) or
                            has_historical_demand_zone_that_worked(h1, price, lookback_candles=200)
                        )
                        has_resistance_break = (
                            has_historical_resistance_break(h4, price, lookback_candles=150) or
                            has_historical_resistance_break(h1, price, lookback_candles=200)
                        )
                        
                        # Only generate signal if there's historical validation
                        if not (has_demand_validation or has_resistance_break):
                            continue  # Skip if no historical validation
                        
                        tp, sl = make_tp_sl("long", long_leg.high, long_leg.low, fvg)
                        validation_note = " | validated by historical "
                        if has_demand_validation and has_resistance_break:
                            validation_note += "demand zone & resistance break"
                        elif has_demand_validation:
                            validation_note += "demand zone"
                        else:
                            validation_note += "resistance break"
                        rationale = f"{symbol} LONG | bias=discount | Gantt box [{long_leg.low:.2f}-{long_leg.mid:.2f}-{long_leg.high:.2f}] | FVG in discounted zone [{fvg.low:.2f}-{fvg.high:.2f}]{validation_note}"
                        signals.append(Signal("long", "discount", "H1/H4", fvg, tp, sl, rationale))
    
    return signals


