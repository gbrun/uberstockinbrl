# UBER em reais

Página estática que mostra a ação da Uber (UBER, NYSE) convertida para reais, com gráfico por período (1D, 1S, 1M, 6M, 1A, 5A), visão em R$ ou US$ × câmbio, e as últimas notícias da Uber e do dólar.

## Como funciona

- `scripts/fetch_data.py` busca no Yahoo Finance a cotação da UBER, o câmbio USD/BRL (`BRL=X`) e as notícias, e grava `site/data.json`. Só usa a biblioteca padrão do Python.
- `.github/workflows/update.yml` roda esse script a cada ~5–15 minutos durante o pregão da NYSE (seg–sex, 9h25–16h15 de Nova York) e publica a pasta `site/` no GitHub Pages. Não faz commits: os dados vão só para o site publicado.
- `scripts/fundamentals.py` calcula, no máximo uma vez por dia, seis blocos de fundamentos e mercado (valuação vs. Lyft e DoorDash, crescimento, balanço, analistas, momento e câmbio), cada um com um sinal e a regra usada, e grava `site/fundamentals.json`.
- `site/index.html` e `site/fund.js` leem esses arquivos e se atualizam sozinhos com a página aberta. O bloco "Minha posição" fica só no navegador (localStorage).

## Configuração (uma vez)

1. Em **Settings → Pages**, em *Build and deployment → Source*, escolha **GitHub Actions**.
2. Em **Actions**, rode o workflow *Atualizar cotações e publicar* uma vez (*Run workflow*) ou faça um push na `main`.

O site fica em `https://gbrun.github.io/uberstockinbrl/`.

## Observações

- O Yahoo Finance não tem API oficial; os endpoints usados são públicos mas podem mudar ou limitar acesso. Se o script falhar, o site mantém a última versão publicada.
- O GitHub desliga agendamentos de repositórios sem atividade há 60 dias; o último passo do workflow reativa o próprio agendamento para evitar isso.
