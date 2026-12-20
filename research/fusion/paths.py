"""Generate offline KiT features. Run from the lab with KiT in ./KiT."""

import hashlib
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from collect import save
from corpus import prices, read

sys.path.insert(0, str(Path("KiT").resolve()))
from kit_v1.config import Config
from kit_v1.data.normalize import load_stats
from kit_v1.infer import (
    denormalize_paths,
    flow_sample,
    paths_to_ohlcv,
    prepare_inference_window,
)
from kit_v1.model import KlineDiT


def load_model(root):
    ck = root / "step_market_284M.pt"
    with ck.open("rb") as fh:
        if (
            hashlib.file_digest(fh, "sha256").hexdigest()
            != "7637d62c76ab9cce78de04a439f952b25c2a427cd46d4292d4ad9511633ed0b7"
        ):
            raise ValueError("KiT checkpoint hash mismatch")
    bundle = torch.load(ck, map_location="cpu", weights_only=True)
    cfg = Config.from_dict(bundle["config"])
    net = KlineDiT(cfg.model)
    ema = bundle.get("ema") or bundle.get("model")
    weights = ema.get("shadow", ema)
    miss, unexp = net.load_state_dict(weights, strict=False)
    assert not unexp and not (set(miss) & set(dict(net.named_parameters())))
    return net.eval().cuda(), cfg


def features(c, prev):
    ret = c[:, :5] / prev - 1
    q = np.quantile(ret[:, -1], [0.05, 0.50, 0.95])
    return dict(
        kmean=ret[:, -1].mean(),
        kup=(ret[:, -1] > 0).mean(),
        klo=q[0],
        khi=q[2],
        kvol=ret[:, -1].std(),
        kmed=q[1],
    )


def run(k=4, steps=8, batch=4, stride=1):
    root = Path("models/step_market_284M")
    stocks = read(Path("evidence.json"))
    meta = read(root / "instruments.json")
    stats = load_stats(root / "stats.json")
    dates = [r[0] for r in prices("000300")["rows"] if r[0] <= "2026-12-18"]
    trading = np.array(dates, dtype="datetime64[D]")
    # The first 5 projected weekdays after our last anchor are in December.
    anchors = [d for d in dates if d >= "2026-07-20"][:-5:stride] + [dates[-1]]
    frames = {}
    for code in sorted(stocks):
        df = pd.DataFrame(
            prices(code)["rows"], columns=["datetime", "open", "close", "high", "low", "volume"]
        )
        df["datetime"] = pd.to_datetime(df.datetime + " 15:00").astype("datetime64[ns]")
        frames[code] = df

    def build(code, day):
        inst = meta[code + ".SZ"]
        end = pd.Timestamp(day + " 15:00")
        df = frames[code]
        win = prepare_inference_window(
            df.loc[df.datetime <= end],
            "ashare",
            "1d",
            250,
            20,
            stats,
            soft_clip_c=cfg.data.soft_clip_c,
            half_life_days=cfg.data.vol_ema_half_life_days,
            end_ts=end,
            sector_id=inst["sector"],
            inst_id=inst["vocab_index"],
            trading_days=trading,
        )
        assert not win["n_pad"] and win["ctx_timestamps"][-1] == end
        return win

    net, cfg = load_model(root)
    print("KiT-L", sum(p.numel() for p in net.parameters()), torch.cuda.get_device_name(), flush=True)
    jobs = [(c, d) for d in reversed(anchors) for c in sorted(stocks)]
    if k == 64:
        jobs = [("002594", dates[-1])]  # separate illustrative run, never used for training
    folder = Path("paths") / f"k{k}-s{steps}-b{batch}-d{stride}"
    folder.mkdir(exist_ok=True, parents=True)
    t = time.time()
    for i in range(0, len(jobs), batch):
        group = jobs[i : i + batch]
        dest = folder / f"{i:05}.json"
        if dest.exists() and [(r["code"], r["day"]) for r in read(dest)] == group:
            continue
        wins = [build(c, d) for c, d in group]
        cond = {key: torch.cat([w["cond"][key] for w in wins]) for key in wins[0]["cond"]}
        raw = flow_sample(
            net,
            torch.cat([w["x_ctx"] for w in wins]),
            cond,
            Lh=20,
            steps=steps,
            generator=torch.Generator().manual_seed(91000 + i),
            n_paths=k,
            chunk_size=16,
            precision="bf16",
        )
        feats = denormalize_paths(raw, "ashare", "1d", stats, c=cfg.data.soft_clip_c)
        records = []
        for (code, day), win, f in zip(group, wins, feats):
            c = paths_to_ohlcv(f, win["prev_close"], win["prev_ema"], win["half_life_bars"])["close"]
            assert np.isfinite(c).all() and (c > 0).all()
            records.append(
                dict(
                    code=code,
                    day=day,
                    **features(c, win["prev_close"]),
                    paths=c[:, :5].round(4).tolist() if day == dates[-1] else [],
                )
            )
        save(dest, records)
        if i < batch * 4 or i % (batch * 10) == 0:
            print(i, len(jobs), round(time.time() - t, 2), flush=True)
    print("done", len(jobs), round(time.time() - t, 2))


if __name__ == "__main__":
    run(*map(int, sys.argv[1:]))
