"""Qualitative screen. Analyst is an AI; not human gold labels or return targets."""

import hashlib
import re

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from archive import OUT, normalized, rule

# First 40 randomly ordered items from each source reviewed from title+stock only.
# x = weak/irrelevant/procedural; 0 = relevant, direction unresolved; +/- direct favorable/adverse.
ANNOTATIONS = [
    ["-+x00+0-0+", "0+xx0x0xxx", "+00000+xx+", "-x+000++00"],
    ["+0+++++0x+", "0+++++++0+", "+ -xx0-+00x".replace(" ", ""), "x000++x+0-"],
    ["0x0000x000", "00000xxxx0", "00000xx000", "0x+xx0x+xx"],
]
NOISE = re.compile(
    r"决议公告|会议通告|考核管理|管理办法|决策制度|接待日|网上说明会|业绩说明会|月报表|翌日披露|资金占用|审计报告|董事会会议|委任表格|h股公告$|关于召开|中介机构|提示公告|自查报告|工作报告|编制说明|承诺函|股东资料|异动|净流出|净流入|资金流出|资金流入|跳水|集体拉升|冠名|走访|参观|公益|表彰|马拉松|支行|分行|培训班|高考|获奖|荣获|村长班|峰会致辞"
)
# Next 60 per source reviewed after locking filters. No price labels or BERT predictions shown.
ANNOTATIONS[0] += ["+++0+++00+", "x+x+00xx++", "0000++xx0+", "00+0+0+00+", "0x0--x+0xx", "x++0+0+0x+"]
ANNOTATIONS[1] += ["x0+x+0x+0x", "x+0x0-++0+", "00xxx0+000", "xx0+-00+0x", "0-0+0+00+x", "+x000x-0+0"]
ANNOTATIONS[2] += ["00xx0xx000", "x00+x0xx00", "+0x0x+x000", "0x000+0x00", "x0x0+xx0x0", "-0x00000x0"]


def screen(name, title):
    t = normalized(title)
    if (
        normalized(name) == "中国银行"
        and "中国银行业" in t
        and "中国银行" not in t.replace("中国银行业", "")
    ):
        return False
    if NOISE.search(t):
        return False
    if name in ["华泰证券", "中信证券", "招商证券", "国泰海通", "东方财富", "同花顺"] and re.search(
        "策略|分析师|看多|建议关注|板块|投资机会|展望|研报|行业景气|政策解读|怎么看|给予.*评级", t
    ):
        return False
    return True


def refine(t):
    t = normalized(t)
    if re.search(
        "未减持|不减持|尚未减持|无减持|未实施减持|终止减持|减持计划.*未|无增持|取消回购|否认|辟谣|维权|拟减持.*(公司|股票)|未回购|未进行回购",
        t,
    ):
        return 0
    if re.search(
        "净利.{0,16}(降超|减少|下滑|下跌|下降|同比降|大降|亏损)|业绩下滑|增亏|预亏|预减|由盈转亏", t
    ):
        return -1
    if re.search(
        "净利.{0,18}(同比增|预增|增长|上升)|同比扭亏|大幅预增|获药品注册证|获得药品注册证|临床试验批准|获批上市|毛利率.{0,5}提升|首次获批",
        t,
    ):
        return 1
    return rule(t)


def enrich(df):
    df = df.copy()
    df["eligible"] = [screen(a.name, a.title) for a in df.itertuples()]
    df["direction"] = [refine(t) for t in df.title]
    return df


if __name__ == "__main__":
    events = enrich(pd.read_parquet(OUT / "events.parquet"))
    events.to_parquet(OUT / "screened.parquet", index=False)
    print(events.groupby(["source", "eligible"]).size())
    print(events[events.eligible].groupby("source").direction.value_counts())
    if not (OUT / "review.parquet").exists():
        raise SystemExit(0)
    r = enrich(pd.read_parquet(OUT / "review.parquet"))
    if (
        hashlib.sha256(r.key.str.cat().encode()).hexdigest()
        != "de00b862f99261afb84ecd2d5904c0af3b23ef1e2b490d45dccda370055d0a07"
    ):
        print("Different titles, skipping frozen audit labels")
        raise SystemExit(0)
    signs = {100 * i + j: x for i, g in enumerate(ANNOTATIONS) for j, x in enumerate("".join(g))}
    assert len(signs) == 300 and all(len(t) == 10 for g in ANNOTATIONS for t in g)
    r["assistant_review"] = [signs.get(j, "") for j in r.index]
    r["role"] = np.where(r.index % 100 < 40, "development", "audit")
    r.to_csv(OUT / "review_scores.csv", index=False, encoding="utf-8-sig")
    r = r[r.role == "audit"]
    print(
        "held out",
        len(r),
        "weak",
        sum(r.assistant_review == "x"),
        "kept",
        r.eligible.sum(),
        "weak kept",
        sum(r.eligible & (r.assistant_review == "x")),
    )
    for src, g in r.groupby("source"):
        z = g[g.assistant_review != ""]
        print(
            src,
            "n",
            len(z),
            "weak",
            sum(z.assistant_review == "x"),
            "kept",
            z.eligible.sum(),
            "weak kept",
            sum(z.eligible & (z.assistant_review == "x")),
            "BERT neutral",
            sum(g.bert_class == 0),
        )
    z = r[r.assistant_review.isin(["-", "0", "+"])]
    y = z.assistant_review.map({"-": -1, "0": 0, "+": 1}).astype(int)
    for name in ["bert_class", "polarity", "direction"]:
        print(name, len(y), (y == z[name]).mean(), f1_score(y, z[name], average="macro"))
    print("near0", (r.bert.abs() < 0.01).mean(), "extreme", (r.bert.abs() > 0.99).mean())
