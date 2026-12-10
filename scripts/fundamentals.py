#!/usr/bin/env python3
"""Indicadores de fundamentos e mercado da UBER, com um sinal por bloco.

Gera site/fundamentals.json. Roda no máximo uma vez a cada ~20 h: se a versão
publicada no site for recente, ela é reaproveitada.

Cada bloco traz os números, um sinal ("fav", "neu", "desf" ou "ctx" para contexto)
e a regra usada, em texto, para a página mostrar. Não é recomendação de investimento.
"""
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

SITE_URL = "https://gbrun.github.io/uberstockinbrl/fundamentals.json"
MAX_AGE_H = 20
STOCK, PEERS, MARKET, FX = "UBER", ["LYFT", "DASH"], "SPY", "BRL=X"


def num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def pct(a, b):
    a, b = num(a), num(b)
    return None if a is None or not b else (a / b - 1) * 100


def row(df, *names):
    """Primeira linha encontrada de um demonstrativo do yfinance, da mais recente para a mais antiga."""
    if df is None or getattr(df, "empty", True):
        return []
    for n in names:
        if n in df.index:
            s = df.loc[n]
            cols = sorted(s.index, reverse=True)
            return [num(s[c]) for c in cols]
    return []


def ttm(vals):
    v = [x for x in vals[:4] if x is not None]
    return sum(v) if len(v) == 4 else None


def info_of(t):
    try:
        return t.get_info() or {}
    except Exception as e:  # noqa: BLE001
        print(f"aviso: info falhou: {e}", file=sys.stderr)
        return {}


def history_close(t, period):
    df = t.history(period=period, interval="1d", auto_adjust=True)
    return [num(c) for c in df["Close"]] if df is not None and not df.empty else []


def rsi(closes, n=14):
    if len(closes) <= n:
        return None
    gains = losses = 0.0
    for a, b in zip(closes[-n - 1:-1], closes[-n:]):
        d = b - a
        gains += max(d, 0)
        losses += max(-d, 0)
    if losses == 0:
        return 100.0
    rs = (gains / n) / (losses / n)
    return 100 - 100 / (1 + rs)


def ret(closes, days):
    return pct(closes[-1], closes[-1 - days]) if len(closes) > days else None


def build():
    import yfinance as yf

    u = yf.Ticker(STOCK)
    info = info_of(u)
    price = num(info.get("currentPrice")) or num(info.get("regularMarketPrice"))

    # --- Valuação: UBER contra a média de Lyft e DoorDash ---------------------
    peers = {}
    for p in PEERS:
        pi = info_of(yf.Ticker(p))
        peers[p] = {"forward_pe": num(pi.get("forwardPE")), "ev_ebitda": num(pi.get("enterpriseToEbitda")),
                    "ps": num(pi.get("priceToSalesTrailing12Months"))}
        time.sleep(1)

    def peer_avg(k):
        # múltiplos acima de 100× (lucro perto de zero) não dizem nada e distorcem a média
        v = [x[k] for x in peers.values() if x[k] is not None and 0 < x[k] <= 100]
        return sum(v) / len(v) if v else None

    fpe, eve = num(info.get("forwardPE")), num(info.get("enterpriseToEbitda"))
    fpe_p, eve_p = peer_avg("forward_pe"), peer_avg("ev_ebitda")
    rel = [r for r in (pct(fpe, fpe_p), pct(eve, eve_p)) if r is not None]
    if rel and all(r <= -10 for r in rel):
        s_val = "fav"
    elif rel and all(r >= 10 for r in rel):
        s_val = "desf"
    else:
        s_val = "neu"
    valuation = {
        "signal": s_val,
        "rule": "Favorável se o P/L projetado e o EV/EBITDA estão 10% ou mais abaixo da média de Lyft e DoorDash; desfavorável se ambos estão 10% ou mais acima. Múltiplos acima de 100× ficam fora da média.",
        "trailing_pe": num(info.get("trailingPE")), "forward_pe": fpe, "ev_ebitda": eve,
        "ps": num(info.get("priceToSalesTrailing12Months")), "market_cap": num(info.get("marketCap")),
        "peers": peers, "peer_forward_pe": fpe_p, "peer_ev_ebitda": eve_p,
        "vs_peers_forward_pe": pct(fpe, fpe_p), "vs_peers_ev_ebitda": pct(eve, eve_p),
    }

    # --- Crescimento e rentabilidade ------------------------------------------
    inc = u.quarterly_income_stmt
    rev = row(inc, "Total Revenue", "Operating Revenue")
    opi = row(inc, "Operating Income")
    margins = [o / r * 100 if o is not None and r else None for o, r in zip(opi, rev)]
    rev_yoy = pct(rev[0], rev[4]) if len(rev) > 4 else num(info.get("revenueGrowth")) and num(info.get("revenueGrowth")) * 100
    m_now = margins[0] if margins else None
    m_year = margins[4] if len(margins) > 4 else None
    m_delta = m_now - m_year if m_now is not None and m_year is not None else None
    if rev_yoy is not None and rev_yoy >= 10 and (m_delta is None or m_delta >= 0):
        s_gr = "fav"
    elif (rev_yoy is not None and rev_yoy < 5) or (m_delta is not None and m_delta <= -2):
        s_gr = "desf"
    else:
        s_gr = "neu"
    cols = sorted(inc.columns, reverse=True)[:5] if inc is not None and not inc.empty else []
    growth = {
        "signal": s_gr,
        "rule": "Favorável se a receita cresce 10% ou mais sobre o mesmo trimestre do ano anterior e a margem operacional não caiu; desfavorável se cresce menos de 5% ou a margem caiu 2 pontos ou mais.",
        "revenue_yoy": rev_yoy, "op_margin": m_now, "op_margin_year_ago": m_year, "op_margin_delta_pp": m_delta,
        "gross_margin": num(info.get("grossMargins")) and num(info.get("grossMargins")) * 100,
        "net_margin": num(info.get("profitMargins")) and num(info.get("profitMargins")) * 100,
        "quarters": [{"date": str(c.date()), "revenue": rev[i] if i < len(rev) else None,
                      "op_margin": margins[i] if i < len(margins) else None} for i, c in enumerate(cols)],
    }

    # --- Balanço e caixa ------------------------------------------------------
    cf = u.quarterly_cashflow
    fcf = ttm(row(cf, "Free Cash Flow"))
    buyback = ttm(row(cf, "Repurchase Of Capital Stock"))
    cash, debt = num(info.get("totalCash")), num(info.get("totalDebt"))
    mcap = num(info.get("marketCap"))
    fcf_yield = fcf / mcap * 100 if fcf is not None and mcap else None
    if fcf is not None and fcf > 0 and cash is not None and debt is not None and cash >= debt:
        s_bal = "fav"
    elif fcf is not None and fcf < 0:
        s_bal = "desf"
    else:
        s_bal = "neu"
    balance = {
        "signal": s_bal,
        "rule": "Favorável se o fluxo de caixa livre dos últimos 12 meses é positivo e o caixa cobre a dívida; desfavorável se o fluxo de caixa livre é negativo.",
        "fcf_ttm": fcf, "fcf_yield": fcf_yield, "cash": cash, "debt": debt,
        "buyback_ttm": -buyback if buyback is not None else None,
    }

    # --- Analistas -------------------------------------------------------------
    target = num(info.get("targetMeanPrice"))
    upside = pct(target, price)
    dist = None
    try:
        rec = u.recommendations
        if rec is not None and not rec.empty:
            r0 = rec.iloc[0]
            dist = {k: int(r0.get(k, 0) or 0) for k in ("strongBuy", "buy", "hold", "sell", "strongSell")}
    except Exception as e:  # noqa: BLE001
        print(f"aviso: recomendações falharam: {e}", file=sys.stderr)
    if upside is not None and upside >= 15:
        s_an = "fav"
    elif upside is not None and upside < 0:
        s_an = "desf"
    else:
        s_an = "neu"
    analysts = {
        "signal": s_an,
        "rule": "Favorável se o preço-alvo médio está 15% ou mais acima do preço atual; desfavorável se está abaixo dele.",
        "target_mean": target, "target_low": num(info.get("targetLowPrice")), "target_high": num(info.get("targetHighPrice")),
        "upside": upside, "n": num(info.get("numberOfAnalystOpinions")), "rec_mean": num(info.get("recommendationMean")),
        "distribution": dist,
    }

    # --- Momento e risco -------------------------------------------------------
    closes = [c for c in history_close(u, "1y") if c is not None]
    spy = [c for c in history_close(yf.Ticker(MARKET), "1y") if c is not None]
    last = closes[-1] if closes else price
    ma50 = sum(closes[-50:]) / 50 if len(closes) >= 50 else None
    ma200 = sum(closes[-200:]) / 200 if len(closes) >= 200 else None
    hi52 = max(closes) if closes else None
    vol = None
    if len(closes) > 20:
        rets = [math.log(b / a) for a, b in zip(closes[:-1], closes[1:])]
        mu = sum(rets) / len(rets)
        vol = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)) * math.sqrt(252) * 100
    above50 = ma50 is not None and last > ma50
    above200 = ma200 is not None and last > ma200
    if above50 and above200:
        s_mo = "fav"
    elif ma50 is not None and ma200 is not None and not above50 and not above200:
        s_mo = "desf"
    else:
        s_mo = "neu"
    rel = {}
    for k, d in (("3m", 63), ("6m", 126), ("1y", len(closes) - 1)):
        a, b = ret(closes, d), ret(spy, min(d, len(spy) - 1)) if spy else None
        rel[k] = {"uber": a, "spy": b, "diff": a - b if a is not None and b is not None else None}
    momentum = {
        "signal": s_mo,
        "rule": "Favorável se o preço está acima das médias de 50 e 200 pregões; desfavorável se está abaixo das duas. O IFR (RSI) acima de 70 indica alta esticada; abaixo de 30, queda esticada.",
        "price": last, "ma50": ma50, "ma200": ma200, "vs_ma50": pct(last, ma50), "vs_ma200": pct(last, ma200),
        "rsi14": rsi(closes), "high52": hi52, "from_high": pct(last, hi52), "vol_1y": vol,
        "beta": num(info.get("beta")), "vs_spy": rel,
    }

    # --- Câmbio (contexto, sem sinal) -------------------------------------------
    fxc = [c for c in history_close(yf.Ticker(FX), "1y") if c is not None]
    fx3, fx1y = ret(fxc, 63), ret(fxc, len(fxc) - 1) if fxc else None
    u1y = rel["1y"]["uber"]
    brl1y = ((1 + u1y / 100) * (1 + fx1y / 100) - 1) * 100 if u1y is not None and fx1y is not None else None
    currency = {
        "signal": "ctx",
        "rule": "Contexto, sem sinal: o dólar subindo aumenta o valor da ação em reais, e caindo diminui, independentemente da empresa.",
        "usdbrl": fxc[-1] if fxc else None, "chg_3m": fx3, "chg_1y": fx1y,
        "uber_usd_1y": u1y, "uber_brl_1y": brl1y,
    }

    return {
        "generated_at": int(time.time()),
        "symbol": STOCK,
        "blocks": {"valuation": valuation, "growth": growth, "balance": balance,
                   "analysts": analysts, "momentum": momentum, "currency": currency},
    }


def previous():
    try:
        req = urllib.request.Request(f"{SITE_URL}?t={int(time.time())}", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "site/fundamentals.json")
    force = "--force" in sys.argv
    prev = previous()
    fresh = prev and time.time() - prev.get("generated_at", 0) < MAX_AGE_H * 3600
    if fresh and not force:
        data = prev
        print("fundamentos: reaproveitando a versão publicada")
    else:
        try:
            data = build()
            print("fundamentos: recalculados")
        except Exception as e:  # noqa: BLE001
            if not prev:
                print(f"aviso: fundamentos indisponíveis: {e}", file=sys.stderr)
                return
            data = prev
            print(f"aviso: falhou ({e}); mantendo a versão anterior", file=sys.stderr)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
