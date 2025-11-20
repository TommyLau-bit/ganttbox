import pandas as pd
from app.analysis.gantt import detect_daily_gantt_leg, build_equilibrium_box


def test_detect_daily_gantt_leg_simple():
    data = []
    # upward then pullback
    for i in range(10):
        o = 100 + i
        h = o + 2
        l = o - 2
        c = o + 1
        data.append({"time": pd.Timestamp(f"2024-01-{i+1:02d}"), "open": o, "high": h, "low": l, "close": c})
    df = pd.DataFrame(data).set_index("time")
    leg = detect_daily_gantt_leg(df, current_price=df["close"].iloc[-1], lookback=10)
    assert leg.high >= leg.low
    assert isinstance(leg.mid, float)


def test_detect_daily_gantt_leg_works_with_price_outside():
    """Test that function works even when price is outside the swing range"""
    data = []
    for i in range(6):
        o = 100 + i
        h = o + 1
        l = o - 1
        c = o + 0.5
        data.append({"time": pd.Timestamp(f"2024-02-{i+1:02d}"), "open": o, "high": h, "low": l, "close": c})
    df = pd.DataFrame(data).set_index("time")
    price = df["close"].iloc[-1] + 50  # far above range
    leg = detect_daily_gantt_leg(df, current_price=price, lookback=6)
    # Should still return valid leg with most recent swings
    assert leg.high >= leg.low
    assert isinstance(leg.mid, float)


def test_detect_uses_most_recent_swings():
    rows = [
        {"time": pd.Timestamp("2024-01-01"), "open": 1900, "high": 1905, "low": 1895, "close": 1902},
        {"time": pd.Timestamp("2024-01-02"), "open": 1902, "high": 1915, "low": 1900, "close": 1910},  # early high
        {"time": pd.Timestamp("2024-01-03"), "open": 1910, "high": 1912, "low": 1890, "close": 1895},  # low
        {"time": pd.Timestamp("2024-01-04"), "open": 1895, "high": 1900, "low": 1885, "close": 1890},
        {"time": pd.Timestamp("2024-01-05"), "open": 1890, "high": 1930, "low": 1888, "close": 1920},  # later high
        {"time": pd.Timestamp("2024-01-08"), "open": 1920, "high": 1925, "low": 1870, "close": 1880},  # latest low
        {"time": pd.Timestamp("2024-01-09"), "open": 1880, "high": 1890, "low": 1875, "close": 1885},
    ]
    df = pd.DataFrame(rows).set_index("time")
    price = 1885
    leg = detect_daily_gantt_leg(df, current_price=price)
    assert leg.high == 1930
    assert leg.low == 1870


def test_build_equilibrium_box():
    rows = [
        {"time": pd.Timestamp("2024-01-01"), "open": 1900, "high": 1920, "low": 1890, "close": 1910},
        {"time": pd.Timestamp("2024-01-02"), "open": 1910, "high": 1950, "low": 1900, "close": 1940},
    ]
    df = pd.DataFrame(rows).set_index("time")
    price = 1940
    leg = detect_daily_gantt_leg(df, current_price=price, pivot_window=1)
    box = build_equilibrium_box(leg)
    assert box.high == leg.high
    assert box.low == leg.low
    assert box.mid == leg.mid
    data = box.to_dict()
    assert data["high_time"].startswith("2024-01-02")
    assert data["low_time"].startswith("2024-01-01")


