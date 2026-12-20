"""Frozen Chinese finance BERT on titles only. Event tags are auditable rules."""

import re
from pathlib import Path

from corpus import read, save

# name, pattern, intensity, half-life (wall-clock hours)
EVENTS = [
    ("诉讼与监管", "诉讼|起诉|调查|处罚|立案|罚款|诉状|监管函|仲裁", 0.9, 72),
    ("经营业绩", "业绩|净利|亏损|扭亏|利润|季报|年报|营收|年度报告|营业收入|季度报告", 1.0, 96),
    ("股东交易", "增持|减持|股份回购|大股东|解除质押|股权激励", 0.75, 48),
    ("订单与合同", "订单|合同|中标|签约|大单|终止合作", 0.85, 72),
    ("分红与融资", "派息|分红|权益分派|定增|可转债|股息|分配方案", 0.7, 48),
    (
        "产品与产销",
        "销量|产量|销售|投产|交付|产能|量产|保有量|出海|上市发布|获批|发布新|进驻|车型|新车|牌照|首发",
        0.7,
        48,
    ),
    ("研发与合作", "研发|专利|技术|合作|联合|签署|突破", 0.55, 36),
    ("市场观点", "评级|研报|调研|目标价|买入评级", 0.4, 24),
]


def tag(title):
    return next(((t, i, h) for t, p, i, h in EVENTS if re.search(p, title)), ("其他", 0.25, 24))


def run():
    import torch
    from transformers import BertForSequenceClassification, BertTokenizerFast

    folder = "models/sentiment"
    tok = BertTokenizerFast.from_pretrained(folder, local_files_only=True)
    model = (
        BertForSequenceClassification.from_pretrained(folder, local_files_only=True, use_safetensors=True)
        .eval()
        .cuda()
    )
    ix = model.config.label2id
    corpus = read(Path("evidence.json"))
    rows = sum(corpus.values(), [])
    check = ["公司净利润同比增长50%，创历史新高", "公司净利润大幅下滑，预计亏损十亿元", "董事会召开会议"]
    titles = check + [r["title"] for r in rows]
    scores = []
    with torch.inference_mode():
        for i in range(0, len(titles), 48):
            batch = tok(
                titles[i : i + 48], return_tensors="pt", truncation=True, max_length=112, padding=True
            ).to("cuda")
            prob = model(**batch).logits.softmax(-1).cpu()
            scores.extend((prob[:, ix["positive"]] - prob[:, ix["negative"]]).tolist())
            if i == 0:
                print(ix, list(zip(check, scores[:3])), flush=True)
                if not scores[0] > 0 > scores[1]:
                    raise ValueError("failed direction sanity check")
    for r, s in zip(rows, scores[3:]):
        r["event"], r["strength"], r["half"] = tag(r["title"])
        r["score"] = round(s, 5)
    save(Path("sentiment.json"), corpus)
    print("scored", len(rows), flush=True)
    for r in corpus["002594"][-12:]:
        print(r["score"], r["event"], r["title"][:36])


if __name__ == "__main__":
    run()
