from __future__ import annotations
from abc import ABC, abstractmethod
from datetime import datetime
import pandas as pd
import httpx
from ..config import settings


class MarketDataProvider(ABC):
    @abstractmethod
    async def get_ohlc(self, symbol: str, timeframe: str, limit: int = 500) -> pd.DataFrame: ...


class AlphaVantageProvider(MarketDataProvider):
    """
    Simple AlphaVantage wrapper. AV has strict rate limits; suitable for MVP/backfill.
    """

    base_url = "https://www.alphavantage.co/query"

    def __init__(self, api_key: str | None):
        self.api_key = api_key

    async def get_ohlc(self, symbol: str, timeframe: str, limit: int = 500) -> pd.DataFrame:
        function_map = {
            "D": "TIME_SERIES_DAILY",
            "H4": "TIME_SERIES_INTRADAY",
            "H1": "TIME_SERIES_INTRADAY",
        }
        function = function_map[timeframe]
        params: dict[str, str] = {
            "function": function,
            "symbol": symbol,
            "apikey": self.api_key or "",
        }
        if timeframe in ("H1", "H4"):
            params["interval"] = "60min"
            params["outputsize"] = "compact"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(self.base_url, params=params)
            resp.raise_for_status()
            data = resp.json()
        # Handle common AV errors (rate limits or invalid key)
        if "Note" in data:
            raise RuntimeError(f"AlphaVantage rate limit: {data['Note']}")
        if "Error Message" in data:
            raise RuntimeError(f"AlphaVantage error: {data['Error Message']}")
        key = next((k for k in data.keys() if "Time Series" in k), None)
        if not key or not isinstance(data.get(key), dict):
            raise RuntimeError(f"AlphaVantage unexpected response")
        ts = data[key]
        rows = []
        for t, vals in ts.items():
            rows.append(
                {
                    "time": pd.to_datetime(t),
                    "open": float(vals["1. open"]),
                    "high": float(vals["2. high"]),
                    "low": float(vals["3. low"]),
                    "close": float(vals["4. close"]),
                }
            )
        df = pd.DataFrame(rows).sort_values("time").tail(limit)
        df.set_index("time", inplace=True)
        if timeframe == "H4":
            # Downsample 60min to 240min candles
            o = df["open"].resample("4H").first()
            h = df["high"].resample("4H").max()
            l = df["low"].resample("4H").min()
            c = df["close"].resample("4H").last()
            df = pd.concat([o, h, l, c], axis=1).dropna()
            df.columns = ["open", "high", "low", "close"]
        return df


class TwelveDataProvider(MarketDataProvider):
    base_url = "https://api.twelvedata.com/time_series"

    def __init__(self, api_key: str | None):
        self.api_key = api_key

    async def get_ohlc(self, symbol: str, timeframe: str, limit: int = 500) -> pd.DataFrame:
        interval_map = {"W": "1week", "D": "1day", "H4": "4h", "H1": "1h"}
        params = {
            "symbol": symbol.replace("XAUUSD", "XAU/USD"),
            "interval": interval_map[timeframe],
            "apikey": self.api_key or "",
            "outputsize": min(limit, 5000),
            "format": "JSON",
        }
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(self.base_url, params=params)
            resp.raise_for_status()
            data = resp.json()
        if data.get("status") == "error":
            raise RuntimeError(f"TwelveData error: {data.get('message', 'unknown error')}")
        values = data.get("values")
        if not values:
            raise RuntimeError("TwelveData returned no values")
        rows = []
        for item in values:
            rows.append(
                {
                    "time": pd.to_datetime(item["datetime"]),
                    "open": float(item["open"]),
                    "high": float(item["high"]),
                    "low": float(item["low"]),
                    "close": float(item["close"]),
                }
            )
        df = pd.DataFrame(rows).sort_values("time").tail(limit)
        df.set_index("time", inplace=True)
        return df


def get_provider() -> MarketDataProvider:
    name = settings.data_provider.lower()
    if name == "alphavantage":
        return AlphaVantageProvider(settings.alphavantage_api_key)
    if name == "twelvedata":
        return TwelveDataProvider(settings.twelvedata_api_key)
    raise ValueError(f"Unsupported provider: {name}")


