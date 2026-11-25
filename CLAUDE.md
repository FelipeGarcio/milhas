# Calculadora de milhas
App local em Python 3.12 + Streamlit + SQLModel/SQLite.

## Regras
- Toda fórmula fica em core/calc.py, como função pura com type hints, sem I/O.
- Dinheiro sempre em centavos (int). Converter só na exibição.
- Toda função nova em calc.py ganha teste em tests/test_calc.py.
- Rodar `uv run pytest` antes de dar uma tarefa por concluída.
- Interface em português; formato BR (R$ 1.234,56; datas dd/mm/aaaa).
- Página nova precisa ser registrada no st.navigation de app.py.
- Não fazer scraping nem chamadas a sites de companhias aéreas ou programas de pontos. Todos os dados são digitados por mim.

## Comandos
- `uv run streamlit run app.py`
- `uv run pytest`

## Estrutura de pastas
```
milhas/
  app.py                 # entrada do Streamlit (página Comparar) + st.navigation com todas as páginas
  pages/
    2_Promocoes.py
    3_Carteira.py
    4_Historico.py
  core/
    calc.py              # fórmulas puras
    models.py            # SQLModel
    db.py                # engine, sessão, criação das tabelas
    seed.py              # programas e paridades iniciais
    ui.py                # cabeçalho de página, faixa de alertas, mensagem após salvar
  tests/
    test_calc.py
    test_db.py
    test_pages.py        # AppTest das páginas em banco temporário
  data/milhas.db
```
