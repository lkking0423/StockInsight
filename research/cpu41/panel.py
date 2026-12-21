"""Construct a no-lookahead A-share panel on the CSI300 exchange calendar."""

import numpy as np
import pandas as pd

from archive import DATA, OUT, POOL, read

MKT = "r1 r5 r20 gap5 gap20 macd rsi vol20 relvol range excess5 bench5 bench20 sector5 relative5".split()
TYPES = "财务业绩 监管诉讼 股东行为 订单合同 分配融资 产销产品 研发合作 治理重组 机构观点 其他".split()
SUMMARY = "fresh count n3 n5 sentiment disagree positives negatives age surge".split()


def cols(prefix):
    return [prefix + "_" + s for s in SUMMARY + ["tag" + str(j) for j in range(len(TYPES))]]


def frame(rows):
    x = (
        pd.DataFrame(rows, columns=["day", "open", "close", "high", "low", "volume"])
        .set_index("day")
        .astype(float)
    )
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x.loc[:"2026-12-18"]


def prices(c):
    f = DATA / c
    q = read(f / "q.json")
    recent = frame(q["rows"])
    if (f / "older.json").exists():
        old = frame(read(f / "older.json")["rows"])
        common = recent.index.intersection(old.index)
        assert len(common) > 60 and np.allclose(recent.loc[common], old.loc[common])
        x = pd.concat([old[old.index < recent.index[0]], recent])
        source = "Tencent"
        delta = 0
    else:
        record = read(f / "sina_prices.json")
        factors = sorted(record["factors"], key=lambda y: y["d"], reverse=True)
        rows = []
        for r in record["bars"]:
            d = r["day"]
            factor = next(float(v["f"]) for v in factors if v["d"] <= d)
            assert factor > 0
            rows.append(
                [
                    d,
                    *[float(r[k]) / factor for k in ["open", "close", "high", "low"]],
                    float(r["volume"]) / 100,
                ]
            )
        x = frame(rows)
        common = recent.index.intersection(x.index)
        delta = (x.loc[common, "close"] / recent.loc[common, "close"] - 1).abs().median()
        assert len(common) > 550 and delta < 0.03 and np.isclose(x.close.iloc[-1], recent.close.iloc[-1])
        source = "Sina"
    assert np.isfinite(x).all().all() and x.index.is_unique and (x.volume >= 0).all()
    bad = (
        (x.low <= 0)
        | (x.high < x[["open", "close"]].max(axis=1))
        | (x.low > x[["open", "close"]].min(axis=1))
        | (x.volume == 0)
    )
    return x[~bad], dict(
        code=c,
        provider=source,
        start=x.index[0],
        end=x.index[-1],
        overlap=len(common),
        median_gap=delta,
        invalid=int(bad.sum()),
    )


def relative(close, h):
    return close / close.shift(h) - 1


def extract(b, idx):
    p, v = b.close, b.volume
    rs = p.diff()
    gain = rs.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-rs).clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    m = p.ewm(span=12, adjust=False).mean() - p.ewm(span=26, adjust=False).mean()
    feat = pd.DataFrame(
        dict(
            r1=relative(p, 1),
            r5=relative(p, 5),
            r20=relative(p, 20),
            gap5=p / p.rolling(5).mean() - 1,
            gap20=p / p.rolling(20).mean() - 1,
            macd=(m - m.ewm(span=9, adjust=False).mean()) * 2 / p,
            rsi=gain / (gain + loss),
            vol20=relative(p, 1).rolling(20).std(),
            relvol=v / v.shift(1).rolling(20).mean(),
            range=(b.high - b.low) / p,
            close=p,
        )
    )
    feat = feat.reindex(idx.index)
    feat["bench5"] = relative(idx, 5)
    feat["bench20"] = relative(idx, 20)
    feat["excess5"] = feat.r5 - feat.bench5
    p = p.reindex(idx.index)
    for h in (1, 3, 5):
        feat[f"future{h}"] = p.shift(-h) / p - 1
        feat[f"target{h}"] = idx.index.to_series().shift(-h)
    feat["future_excess5"] = feat.future5 - (idx.shift(-5) / idx - 1)
    feat["future_vol5"] = relative(p, 1).rolling(5).std().shift(-5)
    feat["all_sessions"] = p.notna().rolling(6).sum().shift(-5) == 6
    feat["history"] = p.notna().rolling(21).sum() == 21
    return feat


def aggregate(items, idx, prefix):
    # Each item first appears on the earliest exchange close at/after publication.
    times = pd.DatetimeIndex(idx) + pd.Timedelta(hours=15)
    take = times.searchsorted(pd.DatetimeIndex(items.time), side="left")
    assert (take < len(times)).all()
    counts = np.bincount(take, minlength=len(times))
    cs = np.r_[0, counts.cumsum()]
    n = len(times)
    a = np.zeros((n, len(SUMMARY) + len(TYPES)), dtype=float)
    pol = items.direction.to_numpy()
    types = items.event.map({t: i for i, t in enumerate(TYPES)}).to_numpy(dtype=int)
    hours = pd.DatetimeIndex(items.time).as_unit("ns").asi8 / 3.6e12
    cut = times.as_unit("ns").asi8 / 3.6e12
    lo = np.searchsorted(hours, cut - 168, side="right")
    hi = np.searchsorted(hours, cut, side="right")
    assert np.array_equal(hi, cs[1:])
    for j in range(n):
        left, right = lo[j], hi[j]
        a[j, 0] = counts[j]
        a[j, 1] = right - left
        a[j, 2] = cs[j + 1] - cs[max(0, j - 2)]
        a[j, 3] = cs[j + 1] - cs[max(0, j - 4)]
        a[j, 8] = 168
        a[j, 9] = counts[j] - (cs[j] - cs[max(0, j - 20)]) / 20
        if right == left:
            continue
        ages = cut[j] - hours[left:right]
        w = np.exp2(-ages / 48)
        s = pol[left:right]
        total = w.sum()
        mean = w @ s / total
        a[j, 4:9] = [mean, np.sqrt((w @ (s - mean) ** 2) / total), w @ (s > 0), w @ (s < 0), ages[-1]]
        a[j, 10:] = np.bincount(types[left:right], weights=w, minlength=len(TYPES))
    return pd.DataFrame(a, index=idx, columns=cols(prefix))


def main():
    idx = prices("000300")[0].close
    cov = pd.read_csv(OUT / "coverage.csv", dtype={"code": str}).set_index("code")
    events = pd.read_parquet(OUT / "screened.parquet")
    events = events[events.eligible]
    frames = []
    checks = []
    for c in POOL:
        bars, check = prices(c)
        checks.append(check)
        ft = extract(bars, idx)
        ft["sector"] = POOL[c]
        ft["code"] = c
        ev = events[events.code == c].sort_values("time")
        assert len(ev) > 0
        notice = ev.source == "notice"
        precise = ev.precision != "date"
        blocks = [ft]
        for pref, mask in [("ann", notice), ("strict", notice & precise), ("media", ~notice & precise)]:
            blocks.append(aggregate(ev[mask], idx.index, pref))
        ft = pd.concat(blocks, axis=1)
        ft["media_observed"] = ft.index >= (
            pd.Timestamp(cov.loc[c, "first_news"]) + pd.Timedelta(days=7)
        ).strftime("%Y-%m-%d")
        ft["ann_observed"] = ft.index >= (
            pd.Timestamp(cov.loc[c, "first_notice"]) + pd.Timedelta(days=7)
        ).strftime("%Y-%m-%d")
        ft["any_text"] = (ft.ann_count + ft.media_count) > 0
        ft["timed_text"] = (ft.strict_count + ft.media_count) > 0
        ft["fresh"] = (ft.ann_fresh + ft.media_fresh) > 0
        frames.append(ft.loc["2023-01-01":])
    p = pd.concat(frames).reset_index().sort_values(["day", "code"])
    # Aggregate peers before any filtering by label availability.
    p["sector5"] = p.groupby(["day", "sector"]).r5.transform("mean")
    p["relative5"] = p.r5 - p.sector5
    p = p[p.history & p.all_sessions & p.ann_observed].dropna(
        subset=MKT + ["future_vol5", "future_excess5"]
    )
    assert p.groupby(["day", "code"]).size().max() == 1 and (p.day < p.target5).all()
    assert np.isfinite(p[MKT + cols("ann") + cols("strict") + cols("media")]).all().all()
    for h in [1, 3, 5]:
        p["up" + str(h)] = (p[f"future{h}"] > 0).astype(int)
    p["excess_up"] = (p.future_excess5 > 0).astype(int)
    p["vol_up"] = (p.future_vol5 > p.vol20).astype(int)
    p.to_parquet(OUT / "panel.parquet", index=False)
    checks = pd.DataFrame(checks)
    checks.to_csv(OUT / "prices.csv", index=False)
    print(
        checks.groupby("provider").agg(
            stocks=("code", "count"),
            overlap=("overlap", "min"),
            invalid=("invalid", "sum"),
            maxgap=("median_gap", "max"),
        )
    )
    print(len(p), p.day.min(), p.day.max(), p.day.nunique(), p.code.nunique())
    print(
        p.groupby(p.day.str[:4]).agg(
            rows=("code", "size"),
            stocks=("code", "nunique"),
            active=("any_text", "sum"),
            strict=("timed_text", "sum"),
            fresh=("fresh", "sum"),
            media=("media_observed", "sum"),
            up=("up5", "mean"),
        )
    )


if __name__ == "__main__":
    main()
