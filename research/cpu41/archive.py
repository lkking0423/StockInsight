"""Stock-level timestamp audit. Never uses returns to select a headline."""

import hashlib
import itertools
import re
import unicodedata
from collections import Counter, deque
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

from acquire import DATA, POOL, read

START = "2022-12-15"
END = "2026-12-18 15:00:00"
OUT = Path("data")
OUT.mkdir(exist_ok=True)


def normalized(t):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", t)).lower()


ADMIN = re.compile(
    "法律意见|核查意见|议事规则|管理制度|公司章程|议案|监事会决议|董事会决议|活动记录表|登记表|工作报告|股东(大)?会(资料|通知|议事|会议|决议|的通知)|独立董事|审计委员会|验资报告|募集说明书|授权委托|内控评价|保荐书|使用情况鉴证|会计师事务所|投资者关系|持续督导|上市流通的提示|证券事务代表|临时股东会|董事会秘书|换届选举|会议材料|财务报表及审计|内部控制|自我评价报告|会议决议|可行性分析|专项说明|审议意见|股东大会|股东会|备查文件|工作细则|董事会.*决议|规则修订|专项审计|募集资金存放|募集资金使用|验资复核|审阅报告|提示性公告|风险评估报告|转债.*赎回.*提醒|年度报告摘要.*英文"
)
TAPE = re.compile(
    "资金流向|龙虎榜|大宗交易|融资买入|融券卖出|融资余额|北向资金|资金净流|主力资金|资金监控|涨停板|涨停复盘|收评|午评|早盘涨|早盘跌|盘中|股价异动|ETF|etf|成交额|收盘|换手率|港股通|深股通|沪股通|实时行情|涨超\\d|跌超\\d|期权成交|大单涌入|今日涨|今日跌"
)
PROMO = re.compile(
    "平台|理财|信用卡|贵金属|支行|分行|营业部|公益|适老|消费者权益|普及金融|金融知识|反诈|招聘|校园|颁奖|入选.*榜|品牌活动|客户服务|高考|金融教育|马拉松|赞助|社区活动"
)
TAGS = [
    (
        "监管诉讼",
        "处罚|罚款|问询|监管函|立案|仲裁|诉讼|被诉|起诉|调查通知|索赔|判决|警示函|责令改正|违规|违约",
    ),
    (
        "财务业绩",
        "业绩|利润|净利|亏损|扭亏|预盈|预增|预减|预亏|营收|营业收入|季报|年报|年度报告|季度报告|减值|毛利率|同比增长|快报",
    ),
    ("股东行为", "增持|减持|质押|解除限售|回购|股权激励|股份变动|解禁|股票期权"),
    ("订单合同", "签约|中标|订单|合同|签订|供货|采购协议"),
    ("分配融资", "分红|派息|权益分派|可转债|利润分配|股息|配股|融资|发行|债券|分配方案|派发"),
    (
        "产销产品",
        "产销|月销|交付|产能|产量|投产|销售|销量|新产品|新品|新车|车型|获批|量产|海外市场|出海|临床|出口",
    ),
    ("治理重组", "收购|并购|重组|资产出售|合并|股权转让|辞职|董事长|股权变更|资产转让"),
    ("研发合作", "合作|专利|突破|研发|联合|战略协议|技术|共建|战略投资"),
    ("机构观点", "评级|研报|目标价|维持买入|调研"),
]
TAGS = [(k, re.compile(p)) for k, p in TAGS]
POS = re.compile(
    "同比(增长|上升|增加)|净利.{0,12}(增[0-9]|大增|增长|上升|创新高)|扭亏|预增|超预期|获批|获准|创新高|同比大增|签订重大|签署重大|中标|新获订单|获大单|成功投产|大幅增长|上调(评级|目标价)|增持|回购股份|股份回购"
)
NEG = re.compile(
    "净利.{0,12}(下降|下滑|减少|降[0-9]|亏损)|同比(下滑|下降|减少)|预亏|预减|首亏|亏损扩大|转亏|立案调查|被(处罚|起诉|罚|调查)|减持|违约|召回|减值损失|终止(合同|合作)|下调(评级|目标价)|不及预期|罚款|警示函|业绩下滑"
)


def rule(t):
    t = re.sub(r"不减持|未减持|不低于预期|未被处罚|无减持|无增持|不增持", "", t)
    return int(bool(POS.search(t))) - int(bool(NEG.search(t)))


def gather(c):
    name = read(DATA / c / "q.json")["name"]
    short = normalized(name)
    alias = {short, c}
    if c == "000725":
        alias.add("京东方")
    if c == "603501":
        alias.add("韦尔股份")
    if c == "601211":
        alias.add("国泰君安")
    stats = Counter()
    records = []
    floor = {}
    for src in ["notice", "news", "sina"]:
        dates = []
        for f in sorted((DATA / c).glob(src + "-*.json")):
            for stamp, title, body, url, day in read(f)["items"]:
                stats["raw_" + src] += 1
                exact = bool(stamp) and not stamp.endswith(" 00:00:00")
                if stamp and not exact:
                    stamp = stamp[:10] + " 23:59:59"
                if not stamp and src == "notice" and day:
                    stamp = day + " 23:59:59"
                try:
                    dt = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    stats["bad_time"] += 1
                    continue
                dates.append(stamp[:10])
                if not START <= stamp <= END:
                    stats["outside"] += 1
                    continue
                if not url or urlsplit(url).scheme not in ("https", "http") or len(title) < 5:
                    stats["invalid"] += 1
                    continue
                t = normalized(title)
                positions = [t.find(a) for a in alias if a in t]
                pos = min(positions, default=999)
                if src != "notice" and not positions:
                    stats["unlinked"] += 1
                    continue
                if src != "notice" and TAPE.search(t):
                    stats["market_recap"] += 1
                    continue
                if src == "notice" and ADMIN.search(t):
                    stats["procedural"] += 1
                    continue
                tag = next((k for k, p in TAGS if p.search(t)), "其他")
                if src != "notice" and (pos > 18 or (PROMO.search(t) and tag == "其他")):
                    stats["weak"] += 1
                    continue
                clean = re.sub(r"\W", "", t)
                key = hashlib.sha1((c + "|" + stamp + "|" + url).encode()).hexdigest()[:16]
                records.append(
                    dict(
                        code=c,
                        name=name,
                        source=src,
                        time=stamp,
                        precision=("minute" if src == "sina" else "second") if exact else "date",
                        title=title,
                        excerpt=body,
                        url=url,
                        event=tag,
                        polarity=rule(t),
                        key=key,
                        clean=clean,
                        dt=dt,
                    )
                )
        floor["first_" + src] = min(dates, default="")
    seen = set()
    recent = deque()
    kept = []
    for r in sorted(records, key=lambda a: (a["dt"], a["key"])):
        t = r.pop("clean")
        d = r.pop("dt")
        while recent and d - recent[0][0] > timedelta(hours=48):
            recent.popleft()
        if r["url"] in seen:
            stats["duplicate_url"] += 1
            continue
        seen.add(r["url"])
        tokens = set(itertools.pairwise(t))
        if any(
            t == s
            or (
                len(tokens) > 7
                and len(tokens & other) / max(1, min(len(tokens), len(other))) >= 0.77
                and nums == re.findall(r"\d+", t)
            )
            for _, other, s, nums in recent
        ):
            stats["duplicate_title"] += 1
            continue
        recent.append((d, tokens, t, re.findall(r"\d+", t)))
        kept.append(r)
        stats["keep_" + r["source"]] += 1
        stats["date_only"] += int(r["precision"] == "date")
    assert sum(stats["raw_" + k] for k in ["news", "notice", "sina"]) == len(kept) + sum(
        stats[k]
        for k in [
            "bad_time",
            "invalid",
            "outside",
            "unlinked",
            "market_recap",
            "procedural",
            "weak",
            "duplicate_url",
            "duplicate_title",
        ]
    )
    return kept, dict(code=c, name=name, sector=POOL[c], **floor, **stats)


def main():
    rows = []
    audit = []
    for c in POOL:
        a, b = gather(c)
        rows += a
        audit.append(b)
    cov = pd.DataFrame(audit).fillna(0)
    df = pd.DataFrame(rows).sort_values(["code", "time", "key"])
    assert df.key.is_unique and df.time.max() <= END
    df.to_parquet(OUT / "events.parquet", index=False)
    cov.to_csv(OUT / "coverage.csv", index=False, encoding="utf-8-sig")
    print(cov.sum(numeric_only=True).to_dict())
    print(df.groupby(["source", "precision"]).size(), df.groupby([df.time.str[:4], "source"]).size())
    print(
        "missing sources",
        cov.loc[
            (cov.first_notice == "") | (cov.first_news == ""),
            ["code", "name", "first_notice", "first_news"],
        ],
    )


if __name__ == "__main__":
    main()
