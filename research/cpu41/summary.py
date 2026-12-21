"""Export stock coverage and a self-contained, locally viewable audit."""

from pathlib import Path

import pandas as pd

from panel import OUT


def main():
    p = pd.read_parquet(OUT / "panel.parquet")
    ev = pd.read_parquet(OUT / "screened.parquet")
    ev = ev[ev.eligible].copy()
    ev["time"] = pd.to_datetime(ev.time)
    ev["used"] = False
    for c, items in ev.groupby("code"):
        times = (pd.DatetimeIndex(p.loc[p.code == c, "day"]) + pd.Timedelta(hours=15)).append(
            pd.DatetimeIndex(["2099-01-01"])
        )
        d = times[times.searchsorted(items.time)]
        ev.loc[items.index, "used"] = ((d - items.time).dt.total_seconds() < 7 * 86400) & (
            (items.source == "notice") | (items.precision != "date")
        )
    print("used", ev.used.sum(), ev[ev.used].url.nunique(), ev.groupby("source").used.sum())
    stock = (
        p.assign(news=p.media_count > 0, ann=p.ann_count > 0)
        .groupby("code")
        .agg(
            start=("day", "min"),
            end=("day", "max"),
            rows=("day", "size"),
            fresh=("fresh", "sum"),
            active=("any_text", "sum"),
            strict=("timed_text", "sum"),
            news=("news", "sum"),
            ann=("ann", "sum"),
        )
        .reset_index()
    )
    stock = stock.merge(
        pd.read_csv(OUT / "coverage.csv", dtype={"code": str})[
            ["code", "name", "sector", "first_news", "first_sina"]
        ],
        on="code",
    ).merge(pd.read_csv(OUT / "prices.csv", dtype={"code": str})[["code", "provider"]], on="code")
    stock.to_csv(OUT / "by_stock.csv", index=False, encoding="utf-8-sig")
    assert p.shape[0] == 110426 and ev.used.sum() == 47457, "Template describes the December freeze only"
    table = stock.to_json(orient="records", force_ascii=False).replace("<", r"\u003c")
    metrics = pd.read_csv(OUT / "metrics.csv").query('target=="up5"').to_json(orient="records")
    doc = (
        Path("audit.template.html")
        .read_text(encoding="utf8")
        .replace("__DATA__", table)
        .replace("__METRICS__", metrics)
    )
    Path("StockInsight_CPU.html").write_text(doc, encoding="utf8")


if __name__ == "__main__":
    main()
