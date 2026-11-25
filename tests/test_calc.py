from datetime import date

import pytest

from core.calc import (
    avaliar_bonus,
    paridade_de_razao,
    razao_de_paridade,
    resumo_bonus,
    bonus_aplicavel,
    brl,
    centavos,
    custo_efetivo,
    custo_milheiro_destino,
    data_br,
    dias_restantes,
    economia,
    livelo_a_transferir,
    pct_br,
    pontos_livelo_necessarios,
    pontos_recebidos,
    pontos_vencendo,
    promocao_terminando,
    pts,
    valor_por_milheiro,
)

IBERIA = 1 / 3.5
HOJE = date(2026, 11, 24)


# pontos_recebidos
def test_livelo_azul_bonus_90():
    assert pontos_recebidos(50_000, 1.0, 90) == 95_000


def test_recebidos_sem_bonus_e_zero():
    assert pontos_recebidos(50_000, 1.0, 0) == 50_000
    assert pontos_recebidos(0, 1.0, 90) == 0


def test_recebidos_iberia_paridade_3_5():
    assert pontos_recebidos(35_000, IBERIA, 0) == 10_000
    assert pontos_recebidos(3_500, IBERIA, 0) == 1_000


def test_recebidos_limite_bonus():
    assert pontos_recebidos(100_000, 1.0, 100, limite_bonus=30_000) == 130_000
    assert pontos_recebidos(10_000, 1.0, 100, limite_bonus=30_000) == 20_000
    assert pontos_recebidos(100_000, 1.0, 100, limite_bonus=0) == 100_000


# pontos_livelo_necessarios
def test_necessarios_basico():
    assert pontos_livelo_necessarios(95_000, 1.0, 90) == 50_000
    assert pontos_livelo_necessarios(95_001, 1.0, 90) == 50_001


def test_necessarios_iberia():
    assert pontos_livelo_necessarios(10_000, IBERIA, 0) == 35_000


def test_necessarios_minimo_e_multiplo():
    assert pontos_livelo_necessarios(100, 1.0, 0, minimo=1_000) == 1_000
    assert pontos_livelo_necessarios(1_001, 1.0, 0, multiplo=1_000) == 2_000
    assert pontos_livelo_necessarios(10_000, IBERIA, 0, multiplo=1_000) == 35_000


def test_necessarios_zero():
    assert pontos_livelo_necessarios(0, 1.0, 90, minimo=1_000) == 0


def test_necessarios_ida_e_volta_com_recebidos():
    n = pontos_livelo_necessarios(77_777, 1.0, 80)
    assert pontos_recebidos(n, 1.0, 80) >= 77_777
    assert pontos_recebidos(n - 1, 1.0, 80) < 77_777


# livelo_a_transferir
def test_livelo_a_transferir_desconta_saldo_destino():
    assert livelo_a_transferir(95_000, 0, 1.0, 90) == 50_000
    assert livelo_a_transferir(95_000, 19_000, 1.0, 90) == 40_000
    assert livelo_a_transferir(95_000, 200_000, 1.0, 90, minimo=1_000) == 0


# custo_milheiro_destino
def test_milheiro_azul_bonus_90():
    assert custo_milheiro_destino(2_500, 1.0, 90) == 1_316


def test_milheiro_sem_bonus_e_iberia():
    assert custo_milheiro_destino(2_500, 1.0, 0) == 2_500
    assert custo_milheiro_destino(2_500, IBERIA, 0) == 8_750


# custo_efetivo
def test_custo_efetivo():
    assert custo_efetivo(100_000, 1_316, 30_000) == 131_600 + 30_000
    assert custo_efetivo(0, 1_316, 30_000) == 30_000


# valor_por_milheiro
def test_valor_por_milheiro():
    # R$ 5.000 em dinheiro, R$ 500 de taxas, 150 mil pontos -> R$ 30,00 por milheiro
    assert valor_por_milheiro(500_000, 50_000, 150_000) == 3_000


def test_valor_por_milheiro_zero_pontos():
    with pytest.raises(ValueError):
        valor_por_milheiro(500_000, 50_000, 0)


# economia
def test_economia():
    assert economia(500_000, 400_000) == (100_000, 20.0)
    assert economia(500_000, 600_000) == (-100_000, -20.0)
    assert economia(0, 100) == (-100, 0.0)


# bonus_aplicavel
def test_bonus_aplicavel():
    assert bonus_aplicavel(80, 100, clube_ativo=True) == 100
    assert bonus_aplicavel(80, 100, clube_ativo=False) == 80
    assert bonus_aplicavel(80, None, clube_ativo=True) == 80


# histórico de bônus
def test_resumo_bonus():
    assert resumo_bonus([80, 100, 90]) == (90, 100)
    assert resumo_bonus([]) is None


def test_avaliar_bonus():
    assert avaliar_bonus(100, [80, 100]).startswith("🔥")
    assert avaliar_bonus(95, [80, 100]).startswith("👍")
    assert avaliar_bonus(70, [80, 100]).startswith("⏳")
    assert avaliar_bonus(70, []) == "sem histórico para comparar"


# paridade <-> razão
def test_razao_paridade_ida_e_volta():
    assert razao_de_paridade(1.0) == (1.0, 1.0)
    assert razao_de_paridade(IBERIA) == (3.5, 1.0)
    assert razao_de_paridade(1 / 3) == (3.0, 1.0)
    assert razao_de_paridade(2.0) == (1.0, 2.0)
    assert paridade_de_razao(3.5, 1) == IBERIA
    assert paridade_de_razao(1, 2) == 2.0


def test_paridade_de_razao_invalida():
    with pytest.raises(ValueError):
        paridade_de_razao(0, 1)


# alertas
def test_dias_restantes():
    assert dias_restantes(date(2026, 11, 27), HOJE) == 3


def test_pontos_vencendo():
    assert pontos_vencendo(date(2027, 1, 22), HOJE)  # 59 dias
    assert not pontos_vencendo(date(2027, 1, 23), HOJE)  # 60 dias
    assert pontos_vencendo(date(2027, 2, 1), HOJE, dias=90)
    assert not pontos_vencendo(None, HOJE)
    assert not pontos_vencendo(date(2026, 11, 1), HOJE)  # já venceu


def test_promocao_terminando():
    assert promocao_terminando(HOJE, HOJE)
    assert promocao_terminando(date(2026, 11, 26), HOJE)
    assert not promocao_terminando(date(2026, 11, 27), HOJE)


# formatação
def test_centavos():
    assert centavos(13.16) == 1_316
    assert centavos(0.29) == 29  # 0.29 * 100 = 28.999...
    assert centavos(0) == 0


def test_brl():
    assert brl(123_456) == "R$ 1.234,56"
    assert brl(5) == "R$ 0,05"
    assert brl(0) == "R$ 0,00"
    assert brl(-1_316) == "-R$ 13,16"
    assert brl(123_456_789) == "R$ 1.234.567,89"


def test_data_br():
    assert data_br(date(2026, 3, 5)) == "05/03/2026"


def test_pts():
    assert pts(95_000) == "95.000"
    assert pts(0) == "0"


def test_pct_br():
    assert pct_br(12.345) == "12,3%"
    assert pct_br(-20) == "-20,0%"
