"""Causal features. Input is strictly ascending unadjusted daily OHLCV."""
from statistics import mean, pstdev


def daily_features(bars: list[dict]) -> list[dict]:
    closes, volumes, returns, result = [], [], [], []
    fast = slow = bars[0]["close"]
    signal = gain = loss = 0.0
    for bar in bars:
        price = bar["close"]
        rsi = None
        if closes:
            change = price - closes[-1]
            # Wilder smoothing after the initial simple 14-change average.
            n = min(len(closes), 14)
            gain += (max(change, 0) - gain) / n
            loss += (max(-change, 0) - loss) / n
            if n == 14:
                rsi = round(100 * gain / (gain + loss), 4) if gain + loss else 50
            returns.append(price / closes[-1] - 1)
        closes.append(price)
        fast += (price - fast) * 2 / 13
        slow += (price - slow) * 2 / 27
        diff = fast - slow
        signal += (diff - signal) * 2 / 10
        avg = mean(volumes[-20:]) if len(volumes) >= 20 else None
        ratio = bar["volume"] / avg if avg else None
        volumes.append(bar["volume"])
        result.append({
            **bar,
            **{f"ma{n}": round(mean(closes[-n:]), 4) if len(closes) >= n else None
               for n in (5, 10, 20)},
            "rsi14": rsi,
            "dif": round(diff, 5), "dea": round(signal, 5),
            "macd": round(2 * (diff - signal), 5),
            "volatility20": round(pstdev(returns[-20:]), 6) if len(returns) >= 20 else None,
            "volume_ratio": round(ratio, 4) if ratio is not None else None,
            "unusual": ratio is not None and ratio >= 2,
        })
    return result
