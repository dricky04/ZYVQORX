from dataclasses import dataclass
from app.indicators import enrich

@dataclass
class Signal:
    symbol: str
    market: str
    direction: str
    score: int
    timeframe: str
    expiry_minutes: int
    entry_price: float
    reasons: list[str]

def evaluate(symbol: str, market: str, m1, m5, min_score: int = 85):
    # Require enough completed candles; never invent or simulate a market price.
    if m1 is None or m5 is None or len(m1) < 60 or len(m5) < 60:
        return None
    a, b = enrich(m1), enrich(m5)
    x, trend = a.iloc[-1], b.iloc[-1]
    if x.isna().any() or trend.isna().any():
        return None

    call, put, reasons = 0, 0, []
    if trend.ema9 > trend.ema21:
        call += 25; reasons.append("Tendance M5 haussière")
    elif trend.ema9 < trend.ema21:
        put += 25; reasons.append("Tendance M5 baissière")

    if x.ema9 > x.ema21:
        call += 20; reasons.append("EMA 9 au-dessus EMA 21 en M1")
    elif x.ema9 < x.ema21:
        put += 20; reasons.append("EMA 9 sous EMA 21 en M1")

    if 52 < x.rsi14 < 65:
        call += 15; reasons.append("RSI favorable aux acheteurs")
    elif 35 < x.rsi14 < 48:
        put += 15; reasons.append("RSI favorable aux vendeurs")
    else:
        # RSI trop extrême ou neutre → pénalité
        if call > put: call -= 10
        elif put > call: put -= 10
        reasons.append("RSI moins favorable")

    if x.macd > x.macd_signal:
        call += 15; reasons.append("MACD haussier")
    elif x.macd < x.macd_signal:
        put += 15; reasons.append("MACD baissier")

    if x.adx14 >= 20:
        if call > put: call += 10
        elif put > call: put += 10
        reasons.append("Force de tendance ADX suffisante")

    if x.close > x.bb_lower and x.close < x.bb_upper:
        if call > put: call += 5
        elif put > call: put += 5
        reasons.append("Prix dans les bandes de Bollinger")

    direction, score = ("CALL", call) if call > put else ("PUT", put)
    # Conflicting/weak setups are rejected rather than forced into a trade.
    if score < min_score or abs(call-put) < 25:
        return None
    return Signal(symbol, market, direction, min(score, 100), "M1 / confirmation M5",
                  1, float(x.close), reasons)
