"""Evidence-based reports for the frozen, out-of-time fusion experiment."""

import json
from functools import lru_cache
from pathlib import Path
from statistics import quantiles

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse, RedirectResponse

router = APIRouter(prefix="/api/v1/fusion", tags=["fusion"])
ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def snapshot():
    return json.loads((ROOT / "data" / "fusion.json").read_text("utf8"))


def scenario(case):
    paths = case.get("illustration", case["paths"])
    close = case["bar"]["close"]
    values = [[close] * len(paths), *zip(*paths)]
    bands = []
    for day in values:
        cuts = quantiles(day, n=100, method="inclusive")
        bands.append([round(cuts[i], 4) for i in (4, 49, 94)])
    return dict(n=len(paths), bands=bands, up=sum(p[-1] > close for p in paths))


def interpret(case, study):
    x, bar = case["x"], case["bar"]
    delta = 100 * (case["score"] - case["masked"])
    gap = study["tree"]["full"]["auc"] - study["tree"]["marketKit"]["auc"]
    missing = bool(x["missing"])
    if missing:
        view = "近七天未检索到合格文本，缺失标记已开启。暂时无法判断消息方向"
    else:
        tone = "偏正面" if x["sent"] > 0.1 else "偏负面" if x["sent"] < -0.1 else "接近中性"
        view = f"近七天标题语气{tone}，加权情感为 {x['sent']:+.3f}"
    trend = "走高" if x["r5"] > 0 else "走低" if x["r5"] < 0 else "持平"
    relation = ""
    if not missing and abs(x["sent"]) > 0.1 and x["r5"]:
        relation = "，两者方向" + ("一致" if x["agreement"] > 0 else "相反")
    lead = f"近五个交易日股价{trend}（{x['r5']:+.2%}）。{view}{relation}。"
    if not missing and x["conflict"] >= 0.5:
        lead += "正负面报道分歧较大，均值会掩盖相反的信号。"
    if any(
        "起诉" in a["title"] and a["title"].find(case["name"]) == 0 and "被起诉" not in a["title"]
        for a in case["items"]
    ):
        lead += "诉讼标题可能涉及公司主动维权，负面语气不足以认定公司受损。"
    summary = (
        f"收盘价 {bar['close']:.2f} 元，MA5 为 {bar['ma5']:.2f} 元，"
        f"MA20 为 {bar['ma20']:.2f} 元，RSI14 为 {bar['rsi14']:.1f}。"
        f"近五日相对沪深 300 的收益差为 {100 * x['excess5']:+.2f} 个百分点，"
        f"当日成交量为此前 20 日均量的 {x['relvol']:.2f} 倍。"
    )

    def side(direction):
        points = []
        for i, item in enumerate(case["items"], 1):
            if direction * item["score"] > 0.25:
                points.append(f"「{item['title']}」[证据 {i}]")
                break
        if direction * x["r5"] > 0:
            points.append(f"五日涨跌幅 {x['r5']:+.2%}")
        if direction * x["ma20gap"] > 0:
            points.append(f"收盘价相对 MA20 偏离 {x['ma20gap']:+.2%}")
        return "，".join(points) + "。" if points else "该方向缺少足够的标题或趋势证据。"

    paths = scenario(case)
    lo, med, hi = paths["bands"][-1]
    kit = (
        f"模型输入的 4 条 KiT 路径中，末价高于起点的占比为 {x['kup']:.0%}，"
        f"平均五日收益为 {x['kmean']:+.2%}。"
    )
    if paths["n"] > 4:
        kit += (
            f"另用 {paths['n']} 条独立演示路径估计分布，其中 {paths['up']} 条上涨，"
            f"第五日收盘价的 5%、50%、95% 分位数为 {lo:.2f}、{med:.2f}、{hi:.2f} 元。"
        )
    kit += "路径占比仅反映模拟结果，抽样数量有限。"
    diagnosis = (
        f"LightGBM 对第五个交易日收盘价高于当日的评分为 {case['score']:.2%}。"
        f"固定行情和 KiT，把文本设为缺失并清零交互项后为 {case['masked']:.2%}，"
        f"两者相差 {delta:+.2f} 个百分点。"
    )
    if missing:
        diagnosis += "两次输入相同，零差值不代表市场没有消息。"
    else:
        diagnosis += "这个差值反映模型对文本输入的敏感度，不能归因为新闻引起的股价变动。"
    warning = (
        f"三轮滚动验证共 {study['evaluated']} 个样本，完整模型 AUC 为 "
        f"{study['tree']['full']['auc']:.3f}，相对仅行情与 KiT 的模型变化 {gap:+.3f}。"
        "样本期短，五日标签重叠，历史检索可能漏报。评分未经概率校准，不能证明策略可获利。"
    )
    return dict(
        lead=lead,
        market=summary,
        bull=side(1),
        bear=side(-1),
        kit=kit,
        diagnosis=diagnosis,
        warning=warning,
    )


@router.get("")
def universe():
    return [{"code": k, "name": v["name"]} for k, v in sorted(snapshot()["cases"].items())]


@router.get("/paper.pdf")
def paper():
    path = ROOT.parent / "docs" / "StockInsight_Report_4.pdf"
    if not path.exists():
        path = ROOT / "static" / path.name
    if not path.exists():
        return RedirectResponse("https://github.com/lkking0423/StockInsight/blob/main/docs/StockInsight_Report_4.pdf")
    return FileResponse(path, media_type="application/pdf")


@router.get("/{code}")
def analyze(code: str):
    data = snapshot()
    case = data["cases"].get(code)
    if not case:
        raise HTTPException(404, "该股票不在本期研究样本中，请从样本列表选择。")
    study = data["study"]
    return {
        **case,
        "study": study,
        "scenario": scenario(case),
        "report": interpret(case, study),
        "mode": "historical_snapshot",
    }


def markdown(case):
    x, r, study = case["x"], case["report"], case["study"]
    lines = [
        f"# {case['name']}（{x['code']}）场内外综合分析",
        f"研究快照 · {x['day']} 15:00（北京时间） · 前复权日线 · 预测期 5 个交易日",
        "## 综合研判",
        r["lead"],
        r["diagnosis"],
        "## 两种视角",
        "**支持因素**　" + r["bull"],
        "**风险因素**　" + r["bear"],
        "## 盘面与情景",
        r["market"],
        r["kit"],
        "## 文本证据",
        f"近 168 小时去重后共 {case['n']} 条。强度 {x['impact']:.3f}，分歧 {x['conflict']:.3f}。"
        "下列内容按权重选取，兼顾正负两面。标题语气可能与企业实际损益不同。",
    ]
    for i, a in enumerate(case["items"], 1):
        name = "新闻" if a["source"] == "news" else "公告"
        lines.append(
            f"{i}. [{a['title']}]({a['url']})　{a['time']} · {name} · {a['event']} · "
            f"情感 {a['score']:+z.3f} · 权重 {a['weight']:.3f}"
        )
    lines.extend(
        [
            "## 融合逻辑与验证",
            f"树模型基准值为 {case['bias']:+.4f}。按特征组汇总的对数几率贡献为"
            f"行情 {case['effects']['market']:+.4f}、文本 {case['effects']['text']:+.4f}、"
            f"KiT {case['effects']['kit']:+.4f}、交互项 {case['effects']['cross']:+.4f}。"
            "将四项贡献与基准相加后经 sigmoid 函数映射到 0 至 1。上述贡献和屏蔽实验的差值单位不同。",
            "东方财富新闻与公告按发布时间截断。金融 BERT 给出正面概率减负面概率，"
            "事件强度乘以时间衰减得到权重，计算加权均值、离散度和正负占比。"
            "文本缺失单独编码。盘后与休市期间的消息到下一次收盘才可用。",
            "腾讯财经日线生成动量、均线偏离、MACD、RSI、量比等特征。KiT 读取此前含当日的 250 根日线，"
            "生成 20 步路径后截取前 5 步。LightGBM 联合学习行情、文本、路径统计和情感与动量、波动的交互。",
            f"训练池共 {study['stocks']} 只股票、{study['n']} 条已知结果的样本。按日期前推，每轮先剔除"
            "标签跨入验证期的样本，再对接下来的 15 个交易日预测。最后用全部已成熟样本重新拟合个股评分。",
            "输入组合 | LightGBM AUC | 逻辑回归 AUC\n---|---:|---:\n"
            + "\n".join(
                f"{label} | {study['tree'][key]['auc']:.4f} | {study['logit'][key]['auc']:.4f}"
                for key, label in [
                    ("market", "行情"),
                    ("text", "文本"),
                    ("kit", "KiT"),
                    ("marketText", "行情＋文本"),
                    ("marketKit", "行情＋KiT"),
                    ("full", "三者融合"),
                ]
            ),
            r["warning"],
            "StockInsight 自动生成 · 仅供课程研究，不构成投资建议。",
        ]
    )
    return "\n\n".join(lines) + "\n"


@router.get("/{code}/report")
def report(code: str):
    return Response(
        markdown(analyze(code)),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="StockInsight-{code}.md"'},
    )
