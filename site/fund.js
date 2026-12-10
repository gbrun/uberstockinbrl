// Fundamentos e mercado + "Minha posição".
// Lê fundamentals.json (recalculado 1x por dia) e recebe as cotações do script principal
// pelo evento "ub:data". A posição fica só no localStorage deste navegador.
{
  const $ = (id) => document.getElementById(id);
  const brl = new Intl.NumberFormat('pt-BR', {style: 'currency', currency: 'BRL'});
  const usd = new Intl.NumberFormat('pt-BR', {style: 'currency', currency: 'USD'});
  const pctF = new Intl.NumberFormat('pt-BR', {signDisplay: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1});
  const n1 = new Intl.NumberFormat('pt-BR', {minimumFractionDigits: 1, maximumFractionDigits: 1});
  const n0 = new Intl.NumberFormat('pt-BR', {maximumFractionDigits: 0});
  const ok = (v) => v !== null && v !== undefined && Number.isFinite(v);
  const mult = (v) => (ok(v) ? `${n1.format(v)}×` : '—');
  const sp = (v) => (ok(v) ? `${pctF.format(v)}%` : '—');
  const pl = (v) => (ok(v) ? `${n1.format(v)}%` : '—');
  const bi = (v) => (ok(v) ? `US$ ${n1.format(v / 1e9)} bi` : '—');
  const when = (s) => new Date(s * 1000).toLocaleString('pt-BR', {dateStyle: 'short', timeStyle: 'short'});
  const money = (v, f) => `${v >= 0 ? '+' : '−'}${f.format(Math.abs(v))}`;
  const SIG = {fav: 'Favorável', neu: 'Neutro', desf: 'Desfavorável', ctx: 'Contexto'};

  let FUND = null;
  let QUOTE = null;

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function block(title, b, rows) {
    const art = el('article', 'blk');
    const h = el('header');
    h.append(el('h3', '', title), el('span', `chip ${b.signal}`, SIG[b.signal] || '—'));
    const dl = el('dl', 'kv');
    for (const [k, v] of rows) dl.append(el('dt', '', k), el('dd', '', v));
    art.append(h, dl, el('p', 'rule', `Regra: ${b.rule}`));
    return art;
  }

  function renderFund() {
    const box = $('fu-blocks');
    box.replaceChildren();
    if (!FUND || !FUND.blocks) {
      const d = el('div', 'blk');
      d.append(el('p', 'rule', 'Fundamentos ainda não disponíveis. São recalculados na próxima atualização em horário de pregão.'));
      box.append(d);
      return;
    }
    const B = FUND.blocks;
    $('fu-gen').textContent = `dados de ${when(FUND.generated_at)}`;
    const v = B.valuation, g = B.growth, ba = B.balance, a = B.analysts, m = B.momentum, cu = B.currency;
    const pr = v.peers || {};
    const peer = (k) => `${mult(pr.LYFT && pr.LYFT[k])} · ${mult(pr.DASH && pr.DASH[k])}`;
    const d = a.distribution;
    const vsSpy = (k) => (m.vs_spy && m.vs_spy[k] ? `${sp(m.vs_spy[k].uber)} vs. ${sp(m.vs_spy[k].spy)}` : '—');
    box.append(
      block('Valuação', v, [
        ['P/L atual', mult(v.trailing_pe)],
        ['P/L projetado', mult(v.forward_pe)],
        ['P/L projetado Lyft · DoorDash', peer('forward_pe')],
        ['EV/EBITDA', mult(v.ev_ebitda)],
        ['EV/EBITDA Lyft · DoorDash', peer('ev_ebitda')],
        ['P/L projetado vs. média dos pares', sp(v.vs_peers_forward_pe)],
        ['Valor de mercado', bi(v.market_cap)],
      ]),
      block('Crescimento e rentabilidade', g, [
        ['Receita vs. mesmo trimestre de 1 ano antes', sp(g.revenue_yoy)],
        ['Margem operacional (último trimestre)', pl(g.op_margin)],
        ['Margem operacional 1 ano antes', pl(g.op_margin_year_ago)],
        ['Variação da margem', ok(g.op_margin_delta_pp) ? `${pctF.format(g.op_margin_delta_pp)} p.p.` : '—'],
        ['Margem bruta', pl(g.gross_margin)],
        ['Margem líquida', pl(g.net_margin)],
      ]),
      block('Balanço e caixa', ba, [
        ['Fluxo de caixa livre (12 meses)', bi(ba.fcf_ttm)],
        ['Rendimento do fluxo de caixa livre', pl(ba.fcf_yield)],
        ['Caixa', bi(ba.cash)],
        ['Dívida', bi(ba.debt)],
        ['Recompra de ações (12 meses)', bi(ba.buyback_ttm)],
      ]),
      block('Analistas', a, [
        ['Preço-alvo médio', ok(a.target_mean) ? usd.format(a.target_mean) : '—'],
        ['Faixa dos alvos', ok(a.target_low) && ok(a.target_high) ? `${usd.format(a.target_low)} a ${usd.format(a.target_high)}` : '—'],
        ['Potencial até o alvo médio', sp(a.upside)],
        ['Número de analistas', ok(a.n) ? n0.format(a.n) : '—'],
        ['Compra · manutenção · venda', d ? `${d.strongBuy + d.buy} · ${d.hold} · ${d.sell + d.strongSell}` : '—'],
        ['Nota média (1 = compra forte; 5 = venda)', ok(a.rec_mean) ? n1.format(a.rec_mean) : '—'],
      ]),
      block('Momento e risco', m, [
        ['Preço vs. média de 50 pregões', sp(m.vs_ma50)],
        ['Preço vs. média de 200 pregões', sp(m.vs_ma200)],
        ['IFR (RSI) de 14 dias', ok(m.rsi14) ? n0.format(m.rsi14) : '—'],
        ['Distância da máxima de 52 semanas', sp(m.from_high)],
        ['Volatilidade anualizada', pl(m.vol_1y)],
        ['Beta', ok(m.beta) ? m.beta.toFixed(2).replace('.', ',') : '—'],
        ['UBER vs. S&P 500 em 3 meses', vsSpy('3m')],
        ['UBER vs. S&P 500 em 1 ano', vsSpy('1y')],
      ]),
      block('Câmbio', cu, [
        ['Dólar em 3 meses', sp(cu.chg_3m)],
        ['Dólar em 1 ano', sp(cu.chg_1y)],
        ['UBER em 1 ano, em US$', sp(cu.uber_usd_1y)],
        ['UBER em 1 ano, em R$', sp(cu.uber_brl_1y)],
      ])
    );
    const sc = $('fu-score');
    sc.replaceChildren();
    const cnt = {fav: 0, neu: 0, desf: 0};
    for (const k of ['valuation', 'growth', 'balance', 'analysts', 'momentum']) if (B[k] && B[k].signal in cnt) cnt[B[k].signal]++;
    sc.append(
      el('span', 'chip fav', `${cnt.fav} favorável${cnt.fav === 1 ? '' : 'is'}`),
      el('span', 'chip neu', `${cnt.neu} neutro${cnt.neu === 1 ? '' : 's'}`),
      el('span', 'chip desf', `${cnt.desf} desfavorável${cnt.desf === 1 ? '' : 'is'}`),
      el('span', 'chip ctx', 'câmbio: só contexto')
    );
  }

  // ---- Minha posição ---------------------------------------------------------
  const FIELDS = ['p-qty', 'p-px', 'p-fx', 'p-tot'];
  const parseNum = (s) => {
    s = String(s || '').trim().replace(/\s/g, '');
    if (!s) return null;
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const v = Number(s);
    return Number.isFinite(v) ? v : null;
  };

  function renderPos() {
    const kv = $('pos-kv');
    kv.replaceChildren();
    const add = (k, v, cls) => { const dd = el('dd', cls || '', v); kv.append(el('dt', '', k), dd); };
    const [q, p0, f0, tot] = FIELDS.map((id) => parseNum($(id).value));
    if (!q || !p0 || !f0) { add('Preencha quantidade, preço médio e dólar médio.', ''); return; }
    if (!QUOTE) { add('Aguardando cotação…', ''); return; }
    const p = QUOTE.uber_usd, f = QUOTE.usdbrl;
    const cost = q * p0 * f0, val = q * p * f, res = val - cost;
    const fromStock = q * (p - p0) * f0, fromFx = q * p * (f - f0);
    add('Valor atual', brl.format(val));
    add('Custo', brl.format(cost));
    add('Resultado', `${money(res, brl)} (${pctF.format((val / cost - 1) * 100)}%)`, res >= 0 ? 'up' : 'down');
    add('· vindo da ação', money(fromStock, brl), fromStock >= 0 ? 'up' : 'down');
    add('· vindo do câmbio', money(fromFx, brl), fromFx >= 0 ? 'up' : 'down');
    add('Resultado só em US$', `${pctF.format((p / p0 - 1) * 100)}%`);
    if (tot) add('Peso no patrimônio', `${n1.format((val / tot) * 100)}%`);
  }

  for (const id of FIELDS) {
    const input = $(id);
    try { input.value = localStorage.getItem(`uberbrl-${id}`) || ''; } catch (e) { /* sem armazenamento */ }
    input.addEventListener('input', () => {
      try { localStorage.setItem(`uberbrl-${id}`, input.value); } catch (e) { /* sem armazenamento */ }
      renderPos();
    });
  }
  $('pos-form').addEventListener('submit', (e) => e.preventDefault());

  window.addEventListener('ub:data', (e) => { QUOTE = e.detail && e.detail.quote; renderPos(); });

  async function loadFund() {
    try {
      const r = await fetch(`fundamentals.json?t=${Date.now()}`, {cache: 'no-store'});
      FUND = r.ok ? await r.json() : null;
    } catch (e) {
      FUND = null;
    }
    renderFund();
  }

  renderPos();
  loadFund();
  setInterval(() => { if (!document.hidden) loadFund(); }, 30 * 60000);
}
