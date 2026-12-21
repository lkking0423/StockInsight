"""Independent historical series for gaps. Preserve original prices and factors."""

import json
import time

import httpx

from acquire import DATA, POOL, http, save, sym


def main():
    with httpx.Client(
        timeout=14,
        trust_env=False,
        headers={"Referer": "https://finance.sina.com.cn/", "User-Agent": "Mozilla/5.0"},
    ) as cl:
        for c in POOL:
            folder = DATA / c
            if (folder / "older.json").exists() or (folder / "sina_prices.json").exists():
                continue
            ticker = sym(c)
            try:
                bars = http(
                    cl,
                    "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData",
                    dict(symbol=ticker, scale=240, ma="no", datalen=1200),
                )
                if isinstance(bars, str):
                    bars = json.loads(bars)
                time.sleep(0.6)
                resp = cl.get("https://finance.sina.com.cn/realstock/company/" + ticker + "/qfq.js")
                resp.raise_for_status()
                assert resp.text.startswith("var " + ticker + "qfq=")
                factors = json.JSONDecoder().raw_decode(resp.text.split("=", 1)[1].strip())[0]["data"]
                assert len(bars) > 600
                save(folder / "sina_prices.json", dict(code=c, bars=bars, factors=factors))
                print(c, bars[0]["day"], len(bars), len(factors), flush=True)
            except PermissionError:
                break
            except Exception as e:
                print("SKIP", c, str(e)[:110], flush=True)


if __name__ == "__main__":
    main()
