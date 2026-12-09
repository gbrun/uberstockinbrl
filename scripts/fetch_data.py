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
    """Usa o yfinance, que se apresenta como navegador e lida com o cookie do Yahoo."""
    import yfinance as yf
    last = None
    for i in range(3):
        try:
            t = yf.Ticker(symbol)
            df = t.history(period=rng, interval=interval, prepost=False, auto_adjust=False)
            if df is None or df.empty:
                raise RuntimeError("resposta vazia")
            points = [(int(ts.timestamp()), float(c)) for ts, c in zip(df.index, df["Close"]) if c == c]
            return (t.history_metadata or {}), points
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"Sem dados para {symbol} {interval}/{rng}: {last}")


def epoch(v):
    """Converte o que o yfinance devolve (Timestamp, datetime ou número) em segundos Unix."""
    if v is None:
        return None
    if hasattr(v, "timestamp"):
        return int(v.timestamp())
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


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
    try:
        import yfinance as yf
        raw = yf.Search(query, max_results=0, news_count=count).news or []
    except Exception as e:  # noqa: BLE001
        print(f"aviso: notícias de {query} falharam: {e}", file=sys.stderr)
        return []
    items = []
    for n in raw:
        link = n.get("link") or ""
        if not link.startswith(("https://", "http://")):
            continue
        items.append({
            "title": n.get("title") or "",
            "publisher": n.get("publisher") or "",
            "link": link,
            "time": epoch(n.get("providerPublishTime")),
        })
    return items


def main():
    out_path = Path(sys.argv[1] if len(sys.argv) > 1 else "site/data.json")
    now = int(time.time())

    stock_meta, _ = chart(STOCK, "5m", "1d")
    fx_meta, _ = chart(FX, "5m", "1d")

    tp = (stock_meta.get("currentTradingPeriod") or {}).get("regular") or {}
    start, end = epoch(tp.get("start")), epoch(tp.get("end"))
    is_open = bool(start and end) and start <= now < end

    series = {}
    for key, (interval, rng_s, rng_f) in PERIODS.items():
        _, s = chart(STOCK, interval, rng_s)
        _, f = chart(FX, interval, rng_f)
        series[key] = join(s, f)
        time.sleep(0.5)

    data = {
        "generated_at": now,
        "quote": {
            "uber_usd": num(stock_meta.get("regularMarketPrice")),
            "uber_prev": num(stock_meta.get("chartPreviousClose") or stock_meta.get("previousClose")),
            "uber_time": epoch(stock_meta.get("regularMarketTime")),
            "usdbrl": num(fx_meta.get("regularMarketPrice")),
            "usdbrl_prev": num(fx_meta.get("chartPreviousClose") or fx_meta.get("previousClose")),
            "usdbrl_time": epoch(fx_meta.get("regularMarketTime")),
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
