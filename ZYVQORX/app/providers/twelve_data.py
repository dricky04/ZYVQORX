import aiohttp
import pandas as pd
from app.config import TWELVE_DATA_API_KEY
from app.providers.base import MarketDataProvider

class TwelveDataProvider(MarketDataProvider):
    """Read-only Forex data provider. These prices may differ from broker quotes."""
    async def candles(self, symbol: str, interval: str, outputsize: int = 120):
        if not TWELVE_DATA_API_KEY:
            raise RuntimeError("TWELVE_DATA_API_KEY is missing")
        url = "https://api.twelvedata.com/time_series"
        params = {"symbol": symbol, "interval": interval, "outputsize": outputsize,
                  "apikey": TWELVE_DATA_API_KEY, "format": "JSON"}
        timeout = aiohttp.ClientTimeout(total=20)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, params=params) as response:
                response.raise_for_status()
                payload = await response.json()
        if "values" not in payload:
            raise RuntimeError(payload.get("message", "No candle data returned"))
        df = pd.DataFrame(payload["values"])
        df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
        for col in ["open", "high", "low", "close"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["open", "high", "low", "close"])
        return df.set_index("datetime").sort_index()
