"""Teste de fumaça das páginas: rodam sem exceção com banco vazio e com dados."""

from datetime import date, timedelta

import pytest
from sqlmodel import create_engine, select
from streamlit.testing.v1 import AppTest

from core import db
from core.models import Cotacao, CustoMilheiro, Promocao, RegraTransferencia, Saldo

PAGINAS = ["../app.py", "../pages/2_Promocoes.py", "../pages/3_Carteira.py", "../pages/4_Historico.py"]
HOJE = date.today()


@pytest.fixture(autouse=True)
def banco_temporario(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "engine", create_engine(f"sqlite:///{tmp_path / 't.db'}"))
    db.init_db()


def _popular():
    with db.get_session() as s:
        livelo, azul = db.programa_por_nome(s, "Livelo"), db.programa_por_nome(s, "Azul Fidelidade")
        ida = HOJE + timedelta(days=120)
        s.add_all([
            Saldo(programa_id=livelo.id, pontos=120_000, validade=HOJE + timedelta(days=30)),
            Saldo(programa_id=azul.id, pontos=10_000),
            CustoMilheiro(programa_id=livelo.id, valor_centavos=2_500),
            Promocao(origem_id=livelo.id, destino_id=azul.id, bonus_pct=90, inicio=HOJE, fim=HOJE + timedelta(days=1)),
            Cotacao(origem="MGF", destino="LHR", data_ida=ida, preco_dinheiro_centavos=900_000, passageiros=2, companhia="TAP",
                    data_pesquisa=HOJE - timedelta(days=10)),
            Cotacao(origem="MGF", destino="LHR", data_ida=ida, preco_dinheiro_centavos=800_000, passageiros=2, companhia="TAP"),
            Cotacao(origem="MGF", destino="LHR", data_ida=ida + timedelta(days=2), programa_id=azul.id, pontos=150_000,
                    taxas_centavos=60_000, companhia="Azul"),
        ])  # fmt: skip
        s.commit()


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina_vazia(pagina):
    at = AppTest.from_file(pagina, default_timeout=30).run()
    assert not at.exception


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina_com_dados(pagina):
    _popular()
    at = AppTest.from_file(pagina, default_timeout=30).run()
    assert not at.exception
    avisos = " ".join(w.value for w in at.warning)
    assert "termina" in avisos and "vencem" in avisos and "menor preço" in avisos


def test_comparar_ranking():
    _popular()
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    ranking = at.dataframe[0].value
    azul = ranking[ranking["Pagamento"] == "Azul Fidelidade"].iloc[0]
    # milheiro Azul = 2500 / 1,9 = 1316; custo = 150 × 13,16 + 600 = 2574,00
    assert azul["Milheiro usado"] == "R$ 13,16"
    assert azul["Custo efetivo/pax"] == "R$ 2.574,00"
    # referência: R$ 4.000/pax -> (4000 - 600) / 150 = 22,67 por milheiro
    assert azul["Valor do milheiro"] == "R$ 22,67"
    # 150.000 - 10.000 de saldo Azul = 140.000 / 1,9 = 73.685 Livelo
    assert azul["Livelo a transferir (1 pax)"] == "73.685"
    assert azul["Cobre 1 pax"] == "✅" and azul["Cobre 2 pax"] == "❌"
    assert ranking.iloc[0]["Pagamento"] == "Azul Fidelidade"  # mais barato primeiro


def test_comparar_salva_cotacao():
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.number_input[1].set_value(5000.0)  # preço (passageiros é o [0])
    at.button[0].click().run()
    assert not at.exception
    assert "Cotação salva." in [x.value for x in at.success]
    assert at.dataframe  # ranking aparece


def test_comparar_salvar_edicoes_sem_mudar_nada_preserva_dados():
    _popular()
    with db.get_session() as s:
        antes = [c.model_dump() for c in s.exec(select(Cotacao).order_by(Cotacao.id))]
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    next(b for b in at.button if b.label == "Salvar alterações").click().run()
    assert not at.exception
    assert "Alterações salvas." in [x.value for x in at.success]
    with db.get_session() as s:
        assert [c.model_dump() for c in s.exec(select(Cotacao).order_by(Cotacao.id))] == antes


def test_promocoes_compara_com_historico():
    _popular()
    with db.get_session() as s:
        livelo, azul = db.programa_por_nome(s, "Livelo"), db.programa_por_nome(s, "Azul Fidelidade")
        inicio = HOJE - timedelta(days=90)
        s.add(Promocao(origem_id=livelo.id, destino_id=azul.id, bonus_pct=100, inicio=inicio, fim=inicio))
        s.commit()
    at = AppTest.from_file("../pages/2_Promocoes.py", default_timeout=30).run()
    assert not at.exception
    ativas, historico = at.dataframe[0].value, at.dataframe[1].value
    assert ativas.iloc[0]["Vs. últimos 12 meses"].startswith("⏳")  # 90% < 100% anterior
    assert ativas.iloc[0]["Dias restantes"] == 1
    linha = historico.iloc[0]
    assert (linha["Promoções"], linha["Média"], linha["Máximo"]) == (2, "95%", "100%")


def test_promocoes_salvar_regras_sem_mudar_preserva_paridades():
    with db.get_session() as s:
        antes = sorted((r.destino_id, r.paridade) for r in s.exec(select(RegraTransferencia)))
    at = AppTest.from_file("../pages/2_Promocoes.py", default_timeout=30).run()
    next(b for b in at.button if b.label == "Salvar regras").click().run()
    assert not at.exception
    with db.get_session() as s:
        assert sorted((r.destino_id, r.paridade) for r in s.exec(select(RegraTransferencia))) == antes


def test_carteira_valor_estimado_e_clube():
    _popular()
    at = AppTest.from_file("../pages/3_Carteira.py", default_timeout=30).run()
    assert not at.exception
    # Livelo 120.000 × R$ 25,00 = R$ 3.000,00; Azul 10.000 × R$ 13,16 = R$ 131,60
    assert at.metric[0].value == "R$ 3.131,60"
    livelo = at.dataframe[0].value.iloc[0]
    assert livelo["Vence em até 60 dias"] == "120.000" and livelo["Vence em até 90 dias"] == "120.000"
    at.toggle[0].set_value(True).run()  # Azul é a primeira companhia
    with db.get_session() as s:
        assert db.programa_por_nome(s, "Azul Fidelidade").clube_ativo


def test_historico_menor_por_mes_e_csv(monkeypatch):
    import streamlit as st

    capturado = {}
    original = st.download_button

    def espiao(label, data, **kw):
        capturado["csv"] = data.decode("utf-8-sig")
        return original(label, data, **kw)

    monkeypatch.setattr(st, "download_button", espiao)
    _popular()
    at = AppTest.from_file("../pages/4_Historico.py", default_timeout=30).run()
    assert not at.exception
    tabela = at.dataframe[0].value.iloc[0]
    assert tabela["Menor em dinheiro/pax"] == "R$ 4.000,00"
    assert tabela["Menos pontos/pax"] == "150.000 + R$ 600,00"
    assert len(at.get("plotly_chart")) == 2
    linhas = capturado["csv"].splitlines()
    assert linhas[0].startswith("Pesquisa;Rota;Ida;")
    assert len(linhas) == 4  # cabeçalho + 3 cotações
    assert ";4000,00;" in capturado["csv"]  # R$ 8.000 / 2 pax, vírgula decimal
    assert ";150000;600,00;" in capturado["csv"]  # pontos inteiros, taxas em reais
