import pandas as pd
from app.analysis.zones import detect_fvg, detect_supply_demand


def make_df(vals):
    rows = []
    for i, (o, h, l, c) in enumerate(vals, start=1):
        rows.append({"time": pd.Timestamp(f"2024-01-{i:02d}"), "open": o, "high": h, "low": l, "close": c})
    return pd.DataFrame(rows).set_index("time")


def test_detect_fvg_basic():
    df = make_df([
        (100, 105, 99, 104),
        (104, 106, 103, 105),
        (107, 110, 107, 109),  # bullish gap vs first bar high (105) -> low (107) > 105
    ])
    zones = detect_fvg(df)
    assert len(zones) >= 1


def test_supply_demand_not_empty_on_impulse():
    # base small body then strong bullish
    df = make_df([
        (100, 104, 98, 101),
        (101, 102, 100, 101.2),
        (101.2, 102, 100.8, 101.3),  # base
        (101.4, 105, 101.3, 104.5),
        (104.6, 108, 104.5, 107.5),
    ])
    zones = detect_supply_demand(df)
    assert any(z.kind == "demand" for z in zones)


