def generate_signal(row):
    """Evaluate one completed candle. Returns BUY_CE, BUY_PE, or NO_TRADE."""
    required = ["close", "ema9", "ema21", "rsi", "adx", "supertrend_direction"]
    if any(k not in row or row[k] is None for k in required):
        return "NO_TRADE"

    bullish = (
        row["close"] > row["ema9"]
        and row["ema9"] > row["ema21"]
        and row["rsi"] > 55
        and row["adx"] > 20
        and row["supertrend_direction"] == 1
    )
    bearish = (
        row["close"] < row["ema9"]
        and row["ema9"] < row["ema21"]
        and row["rsi"] < 45
        and row["adx"] > 20
        and row["supertrend_direction"] == -1
    )
    if bullish:
        return "BUY_CE"
    if bearish:
        return "BUY_PE"
    return "NO_TRADE"
