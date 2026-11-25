# milhas

Calculadora local para decidir se vale mais pagar a passagem em dinheiro ou em pontos, e por qual programa.
Os dados são todos digitados por você e ficam num SQLite em `data/milhas.db`.

## Instalar

Precisa do [uv](https://docs.astral.sh/uv/). Ele baixa o Python 3.12 sozinho.

```bash
uv sync
```

## Rodar

```bash
uv run streamlit run app.py     # abre em http://localhost:8501
uv run pytest                   # testes
```

## Primeiros passos

1. **Carteira**: cadastre o custo do milheiro Livelo, seus saldos e marque os clubes que assina.
2. **Promoções**: cadastre as transferências bonificadas ativas e confira as paridades.
3. **Comparar**: registre as cotações em dinheiro e em pontos de uma rota e veja o ranking.
4. **Histórico**: acompanhe preços e pontos ao longo do tempo e exporte CSV.

O banco é criado no primeiro uso com Livelo, Azul, LATAM Pass, Smiles, Iberia Plus e Qatar e as paridades-base.
Para começar do zero, apague `data/milhas.db`.
