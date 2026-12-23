from abc import ABC, abstractmethod

class MarketDataProvider(ABC):
    @abstractmethod
    async def candles(self, symbol: str, interval: str, outputsize: int = 120):
        """Return a pandas DataFrame indexed by timestamp with OHLC columns."""
        raise NotImplementedError
