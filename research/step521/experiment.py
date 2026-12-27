"""Frozen 5.2.1 study. All controls share signal days and actual fills."""

import sys

from portfolio import ARMS, simulate
from signal_model import BASE, ROOT, ic, interval, pd, train

PAIRS = [
    ("net", "full"),
    ("buffer", "net"),
    ("buffer", "full"),
    ("buffer", "hold"),
    ("peer", "peer_old"),
    ("peer_buf", "peer_old_buf"),
    ("peer", "peer_full"),
    ("peer_buf", "peer"),
    ("peer_buf", "hold"),
]


def main():
    s = (
        pd.read_parquet(ROOT / "scores.parquet")
        if "--replay-only" in sys.argv
        else train()
    )
    ic(s)
    panel = pd.read_parquet(BASE / "panel.parquet")
    # Supplemental cost diagnostic, excludes the paid benchmarks.
    free = simulate(panel, s, 0, random=False, free=True)[0]
    free.to_csv(ROOT / "no_cost.csv", index=False)
    sets = [[], [], [], []]
    yearly = []
    contrasts = []
    for phase in range(5):
        a, c, t, p = simulate(panel, s, phase)
        for out, g in zip(sets, [a, c, t, p]):
            out.append(g.assign(phase=phase))
        x = c.set_index("day")
        ret = x.pct_change()
        ret.iloc[0] = x.iloc[0] - 1
        for yr, f in ret.groupby(ret.index.str[:4]):
            yearly.append(
                {"phase": phase, "year": yr, **((1 + f).prod() - 1).to_dict()}
            )
        for left, right in PAIRS + ([("peer_buf", "random")] if not phase else []):
            lo, hi = interval(ret[[left, right]], 10, True)
            contrasts.append(
                {
                    "phase": phase,
                    "arm": left,
                    "ref": right,
                    "delta": x[left].iloc[-1] - x[right].iloc[-1],
                    "low": lo,
                    "high": hi,
                }
            )
        print(phase, x.iloc[-1][ARMS].round(4).tolist(), flush=True)
    for name, frames in zip(["runs", "curves", "trades", "targets"], sets):
        zipped = name in ["trades", "targets"]
        pd.concat(frames).to_csv(
            ROOT / (name + ".csv" + (".gz" if zipped else "")),
            index=False,
            compression={"method": "gzip", "mtime": 0} if zipped else None,
        )
    pd.DataFrame(yearly).to_csv(ROOT / "years.csv", index=False)
    pd.DataFrame(contrasts).to_csv(ROOT / "paired.csv", index=False)


if __name__ == "__main__":
    main()
