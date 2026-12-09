#!/usr/bin/env python3
"""Busca UBER e USD/BRL no Yahoo Finance e grava site/data.json.

Roda no GitHub Actions. Só usa a biblioteca padrão do Python.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from bisect import bisect_right
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
STOCK = "UBER"
FX = "BRL=X"  # USD/BRL no Yahoo

# período -> (intervalo, range da ação, range do câmbio)
PERIODS = {
    "1d": ("5m", "1d", "5d"),
    "1w": ("30m", "5d", "1mo"),
    "1m": ("1d", "1mo", "3mo"),
    "6m": ("1d", "6mo", "1y"),
    "1y": ("1d", "1y", "2y"),
    "5y": ("1wk", "5y", "10y"),
}


def get_json(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"Falha ao buscar {url}: {last}")


def chart(symbol, interval, rng):
    q = urllib.parse.urlencode({"interval": interval, "range": rng, "includePrePost": "false"})
    data = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{q}")
    res = (data.get("chart") or {}).get("result") or []
    if not res:
        err = (data.get("chart") or {}).get("error")
        raise RuntimeError(f"Sem dados para {symbol} {interval}/{rng}: {err}")
    r = res[0]
    ts = r.get("timestamp") or []
    closes = ((r.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    points = [(int(t), float(c)) for t, c in zip(ts, closes) if c is not None]
    return r.get("meta") or {}, points


def join(stock_pts, fx_pts):
    """Para cada ponto da ação, usa o último câmbio até aquele instante."""
    fx_t = [t for t, _ in fx_pts]
    out = []
    for t, usd in stock_pts:
        i = bisect_right(fx_t, t) - 1
        if i < 0:
            if not fx_pts:
                continue
            i = 0
        out.append([t, round(usd, 4), round(fx_pts[i][1], 5)])
    return out


def news(query, count=8):
    q = urllib.parse.urlencode({"q": query, "quotesCount": 0, "newsCount": count, "enableFuzzyQuery": "false"})
    try:
        data = get_json(f"https://query1.finance.yahoo.com/v1/finance/search?{q}")
    except Exception as e:  # noqa: BLE001
        print(f"aviso: notícias de {query} falharam: {e}", file=sys.stderr)
        return []
    items = []
    for n in data.get("news") or []:
        link = n.get("link") or ""
        if not link.startswith(("https://", "http://")):
            continue
        items.append({
            "title": n.get("title") or "",
            "publisher": n.get("publisher") or "",
            "link": link,
            "time": n.get("providerPublishTime"),
        })
    return items


def main():
    out_path = Path(sys.argv[1] if len(sys.argv) > 1 else "site/data.json")
    now = int(time.time())

    stock_meta, _ = chart(STOCK, "5m", "1d")
    fx_meta, _ = chart(FX, "5m", "1d")

    tp = (stock_meta.get("currentTradingPeriod") or {}).get("regular") or {}
    is_open = bool(tp) and tp.get("start", 0) <= now < tp.get("end", 0)

    series = {}
    for key, (interval, rng_s, rng_f) in PERIODS.items():
        _, s = chart(STOCK, interval, rng_s)
        _, f = chart(FX, interval, rng_f)
        series[key] = join(s, f)
        time.sleep(0.5)

    data = {
        "generated_at": now,
        "quote": {
            "uber_usd": stock_meta.get("regularMarketPrice"),
            "uber_prev": stock_meta.get("chartPreviousClose") or stock_meta.get("previousClose"),
            "uber_time": stock_meta.get("regularMarketTime"),
            "usdbrl": fx_meta.get("regularMarketPrice"),
            "usdbrl_prev": fx_meta.get("chartPreviousClose") or fx_meta.get("previousClose"),
            "usdbrl_time": fx_meta.get("regularMarketTime"),
            "market_open": is_open,
        },
        "series": series,
        "news": {
            "uber": news("UBER"),
            "dolar": news("BRL=X"),
        },
    }
    if not data["quote"]["uber_usd"] or not data["quote"]["usdbrl"]:
        raise RuntimeError("Cotação vazia; mantendo o data.json anterior.")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"ok: {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
