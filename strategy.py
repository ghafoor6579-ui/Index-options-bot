import pandas as pd


def _rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.where(avg_loss.ne(0), 100)
    rsi = rsi.where(avg_gain.ne(0) | avg_loss.ne(0), 50)
    return rsi


def _adx(frame, period=14):
    high = frame["high"]
    low = frame["low"]
    close = frame["close"]

    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    atr = true_range.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    plus_smoothed = plus_dm.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    minus_smoothed = minus_dm.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

    plus_di = 100 * plus_smoothed / atr.replace(0, pd.NA)
    minus_di = 100 * minus_smoothed / atr.replace(0, pd.NA)
    denominator = (plus_di + minus_di).replace(0, pd.NA)
    dx = 100 * (plus_di - minus_di).abs() / denominator
    return dx.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def _supertrend(frame, period=10, multiplier=3.0):
    high = frame["high"]
    low = frame["low"]
    close = frame["close"]
    previous_close = close.shift(1)

    tr = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

    midpoint = (high + low) / 2
    basic_upper = midpoint + multiplier * atr
    basic_lower = midpoint - multiplier * atr

    final_upper = basic_upper.copy()
    final_lower = basic_lower.copy()
    direction = pd.Series(index=frame.index, dtype="float64")

    for i in range(len(frame)):
        if pd.isna(atr.iloc[i]):
            continue

        if i == 0 or pd.isna(atr.iloc[i - 1]):
            direction.iloc[i] = 1
            continue

        if (
            basic_upper.iloc[i] < final_upper.iloc[i - 1]
            or close.iloc[i - 1] > final_upper.iloc[i - 1]
        ):
            final_upper.iloc[i] = basic_upper.iloc[i]
        else:
            final_upper.iloc[i] = final_upper.iloc[i - 1]

        if (
            basic_lower.iloc[i] > final_lower.iloc[i - 1]
            or close.iloc[i - 1] < final_lower.iloc[i - 1]
        ):
            final_lower.iloc[i] = basic_lower.iloc[i]
        else:
            final_lower.iloc[i] = final_lower.iloc[i - 1]

        previous_direction = direction.iloc[i - 1]
        if previous_direction == 1:
            direction.iloc[i] = -1 if close.iloc[i] < final_lower.iloc[i] else 1
        else:
            direction.iloc[i] = 1 if close.iloc[i] > final_upper.iloc[i] else -1

    return direction.ffill()


def add_indicators(candles):
    """Return a copy of completed OHLCV candles with EMA, RSI, ADX and Supertrend."""
    required = {"high", "low", "close"}
    if not required.issubset(candles.columns):
        raise ValueError(f"Candles must contain {sorted(required)}")
    if len(candles) < 35:
        raise ValueError("At least 35 completed candles are required")

    result = candles.copy()
    result["ema9"] = result["close"].ewm(span=9, adjust=False).mean()
    result["ema21"] = result["close"].ewm(span=21, adjust=False).mean()
    result["rsi"] = _rsi(result["close"], 14)
    result["adx"] = _adx(result, 14)
    result["supertrend_direction"] = _supertrend(result, 10, 3.0)

    result = result.dropna(subset=["ema9", "ema21", "rsi", "adx", "supertrend_direction"])
    if result.empty:
        raise ValueError("Indicators are not ready; fetch more completed candles")
    result["supertrend_direction"] = result["supertrend_direction"].astype(int)
    return result


def generate_signal(row):
    """Evaluate one completed candle. Returns BUY_CE, BUY_PE, or NO_TRADE."""
    required = ["close", "ema9", "ema21", "rsi", "adx", "supertrend_direction"]
    if any(k not in row or row[k] is None or pd.isna(row[k]) for k in required):
        return "NO_TRADE"

    bullish = (
        row["close"] > row["ema9"]
        and row["ema9"] > row["ema21"]
        and row["rsi"] > 55
        and row["adx"] > 25
        and row["supertrend_direction"] == 1
    )
    bearish = (
        row["close"] < row["ema9"]
        and row["ema9"] < row["ema21"]
        and row["rsi"] < 45
        and row["adx"] > 25
        and row["supertrend_direction"] == -1
    )

    if bullish:
        return "BUY_CE"
    if bearish:
        return "BUY_PE"
    return "NO_TRADE"
