"""Step 5. Frozen market inputs -> independent ballots -> retrieval -> order ticket."""

import gzip
import json
from datetime import datetime
from functools import lru_cache
from math import exp, log
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "step5.json.gz"
RULE = {
    "id": "CN-SIM-01",
    "time": "2026-07-01 00:00:00",
    "title": "教学仿真 · 收盘决策，下一交易日开盘执行，T+1，禁止卖空",
}
GROUPS = ["趋势", "相对强弱", "反转", "新闻", "KiT 路径", "公告模型"]


@lru_cache(1)
def snapshot():
    return json.loads(gzip.decompress(DATA.read_bytes()))


def clip(x, low=-1.0, high=1.0):
    return max(low, min(x, high))


def ballots(r):
    """Six families, two distinct views, two risk tolerances. No cross-vote access."""
    p = (r["score"] - 0.5) / 0.12
    s = r["sent"] if not r["missing"] else 0
    views = [
        (r["r5"] / 0.06, r["r20"] / 0.12),
        (r["excess5"] / 0.05, (r["rsi"] - 0.5) / 0.25),
        (-r["r5"] / 0.1, (0.5 - r["rsi"]) / 0.35),
        (s, s * min(1.5, r["relvol"])),
        (r["kmean"] / 0.07, 2 * r["kup"] - 1),
        (p, p * min(1.0, 0.02 / max(0.001, r["vol20"]))),
    ]
    for group, pair in zip(GROUPS, views):
        for j, v in enumerate(pair):
            for risk, threshold in [("灵敏", 0.18), ("稳健", 0.42)]:
                v = clip(v)
                a = int(v >= threshold) - int(v <= -threshold)
                yield dict(
                    role=group + str(j + 1) + "·" + risk,
                    value=v,
                    threshold=threshold,
                    action=a,
                    confidence=0.5 + 0.5 * abs(v),
                )


def feedback(rows, votes, boundary):
    # Freeze reputations at each month boundary. Maturity must strictly precede it.
    past = []
    net = [0] * 24
    count = [0] * 24
    for j in range(boundary - 5):
        ret = rows[j + 5]["close"] / rows[j]["close"] - 1
        past.append((j, ret))
        for k, v in enumerate(votes[j]):
            if v["action"]:
                count[k] += 1
                net[k] += 1 if ret * v["action"] > 0 else -1
    return [clip(1 + n / (20 + c), 0.6, 1.4) for n, c in zip(net, count)], past


def aggregate(votes, weights):
    mass = [0.0, 0.0, 0.0]
    for vote, w in zip(votes, weights):
        mass[1 + vote["action"]] += w * vote["confidence"]
    sell, hold, buy = (x / sum(mass) for x in mass)
    h = -sum(x * log(x) for x in (sell, hold, buy) if x) / log(3)
    return dict(
        buy=buy, hold=hold, sell=sell, mu=buy - sell, entropy=h, polar=4 * buy * sell
    )


def retrieve(r, docs, rows, past):
    cutoff = datetime.fromisoformat(r["day"] + " 15:00:00")
    assert RULE["time"] <= str(cutoff)
    ranked = []
    for d in docs:
        age = (cutoff - datetime.fromisoformat(d["time"])).total_seconds() / 3600
        if not 0 <= age < 168:
            continue
        relevant = (d["dir"] * r["sent"] > 0) + (d["source"] == "notice")
        rank = 0.45 * exp(-age / 48) + 0.15 * relevant + 0.25 * abs(d["dir"])
        ranked.append(dict(**d, rank=rank))
    ranked.sort(key=lambda d: -d["rank"])

    def distance(j):
        return sum(
            abs(r[k] - rows[j][k]) / scale
            for k, scale in [
                ("vol20", 0.02),
                ("r5", 0.06),
                ("sent", 0.6),
                ("score", 0.12),
            ]
        )

    memory = [
        dict(
            day=rows[j]["day"], mature=rows[j + 5]["day"], ret=ret, distance=distance(j)
        )
        for j, ret in sorted(past, key=lambda x: distance(x[0]))[:3]
    ]
    return ranked[:3], memory


@lru_cache(27)
def desk(code):
    data = snapshot()
    stock = data["stocks"][code]
    rows = stock["rows"]
    votes = [list(ballots(r)) for r in rows]
    out = []
    for i, r in enumerate(rows):
        assert data["splits"][r["fold"]] < r["day"]
        if not i or r["day"][:7] != rows[i - 1]["day"][:7]:
            weights, past = feedback(rows, votes, i)
        news, memory = retrieve(r, stock["docs"], rows, past)
        out.append(
            dict(
                row=r,
                votes=votes[i],
                weights=weights,
                stats=aggregate(votes[i], weights),
                fixed=aggregate(votes[i], [1] * 24),
                news=news,
                memory=memory,
                labelEnd=data["splits"][r["fold"]],
            )
        )
    return out


def decide(x, mode, cfg, account):
    r = x["row"]
    stats = x["stats"] if mode == "full" else x["fixed"]
    mu = stats["mu"] if mode != "kit" else 2 * r["kup"] - 1
    threshold = cfg["threshold"]
    risk = []
    if mode in ("full", "review"):
        if any(n["dir"] < 0 and n["source"] == "notice" for n in x["news"]):
            risk.append("R1 · 前三条证据含负向公告")
        if r["klo"] < -0.15:
            risk.append("R2 · KiT 下分位低于 −15%")
        if stats["polar"] > 0.45:
            risk.append("R3 · 极化度超过 0.45")
        if (
            mode == "full"
            and len(x["memory"]) == 3
            and all(m["ret"] < 0 for m in x["memory"])
        ):
            risk.append("R4 · 三个相似历史窗口均下跌")
    adjust = (
        1
        if mode == "kit"
        else (
            (1 - 0.5 * stats["polar"])
            * (1 - 0.25 * stats["entropy"])
            * min(1.0, 0.03 / max(0.001, r["vol20"]))
        )
    )
    budget = cfg["cap"] * adjust
    weight = account.weight(r["close"])
    name = "路径方向" if mode == "kit" else "净共识"
    reason = f"{name} {mu:+.3f}"
    action, target, key = "HOLD", weight, "wait"
    if account.qty:
        move = account.change(r["close"])
        if move <= -cfg["loss"]:
            key, reason = "loss", f"收盘浮亏 {move:.2%}，达到止损线"
        elif move >= cfg["profit"]:
            key, reason = "profit", f"收盘浮盈 {move:.2%}，达到止盈线"
        elif mu <= -threshold:
            key, reason = "reverse", reason + f" ≤ −{threshold:.2f}，方向反转"
        else:
            reason += "，未触及退出条件，维持持仓"
        if key != "wait":
            action, target = "SELL", 0.0
    elif mu < threshold:
        reason += f" < {threshold:.2f}，空仓等待"
    elif risk:
        key, reason = "veto", "；".join(risk) + "，拦截开仓"
    else:
        action, target, key = "BUY", budget, "entry"
        reason += f" ≥ {threshold:.2f}，按风险预算开仓"
    return dict(
        asOf=r["day"] + " 15:00:00+08:00",
        ruleId=RULE["id"],
        stopLoss=cfg["loss"],
        takeProfit=cfg["profit"],
        evidenceIds=[n["id"] for n in x["news"]] if mode in ("review", "full") else [],
        caseIds=[m["day"] for m in x["memory"]] if mode == "full" else [],
        signal="kit" if mode == "kit" else "votes",
        action=action,
        target=target,
        key=key,
        reason=reason,
        risks=risk,
        direction=mu,
        budget=budget,
        **stats,
    )
