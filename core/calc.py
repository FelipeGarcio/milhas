"""Fórmulas puras. Dinheiro sempre em centavos (int); bônus em % (90 = 90%)."""

from datetime import date
from math import ceil, floor

# Folga para erro de ponto flutuante (ex.: 35000 * (1/3.5) = 9999.999...).
_EPS = 1e-9


def _fator(paridade: float, bonus_pct: float) -> float:
    return paridade * (1 + bonus_pct / 100)


def pontos_recebidos(
    pontos_origem: int, paridade: float, bonus_pct: float, limite_bonus: int | None = None
) -> int:
    """Pontos que chegam no destino. limite_bonus = teto de pontos bônus (no destino)."""
    base = pontos_origem * paridade
    bonus = base * bonus_pct / 100
    if limite_bonus is not None:
        bonus = min(bonus, limite_bonus)
    return floor(base + bonus + _EPS)


def pontos_livelo_necessarios(
    pontos_cotacao: int, paridade: float, bonus_pct: float, minimo: int = 0, multiplo: int = 1
) -> int:
    """Pontos de origem a transferir para cobrir pontos_cotacao no destino."""
    if pontos_cotacao <= 0:
        return 0
    n = max(ceil(pontos_cotacao / _fator(paridade, bonus_pct) - _EPS), minimo)
    return ceil(n / multiplo) * multiplo


def livelo_a_transferir(
    pontos_necessarios: int,
    saldo_destino: int,
    paridade: float,
    bonus_pct: float,
    minimo: int = 0,
    multiplo: int = 1,
) -> int:
    """Pontos de origem a transferir, descontando o que já tenho no programa de destino."""
    falta = max(0, pontos_necessarios - saldo_destino)
    return pontos_livelo_necessarios(falta, paridade, bonus_pct, minimo, multiplo)


def custo_milheiro_destino(milheiro_origem_centavos: int, paridade: float, bonus_pct: float) -> int:
    return round(milheiro_origem_centavos / _fator(paridade, bonus_pct))


def custo_efetivo(pontos: int, milheiro_destino_centavos: int, taxas_centavos: int) -> int:
    return round(pontos * milheiro_destino_centavos / 1000) + taxas_centavos


def valor_por_milheiro(preco_dinheiro_centavos: int, taxas_centavos: int, pontos: int) -> int:
    """Quanto cada 1.000 pontos 'vale' nesta emissão. Compensa se > custo do milheiro."""
    if pontos <= 0:
        raise ValueError("pontos deve ser positivo")
    return round((preco_dinheiro_centavos - taxas_centavos) * 1000 / pontos)


def economia(preco_dinheiro_centavos: int, custo_efetivo_centavos: int) -> tuple[int, float]:
    """(economia em centavos, % sobre o preço em dinheiro). Negativo = pontos sai mais caro."""
    valor = preco_dinheiro_centavos - custo_efetivo_centavos
    pct = valor / preco_dinheiro_centavos * 100 if preco_dinheiro_centavos else 0.0
    return valor, pct


def bonus_aplicavel(bonus_pct: float, bonus_pct_clube: float | None, clube_ativo: bool) -> float:
    """Bônus que vale para mim: o de clube, se assino o clube e a promoção tiver um."""
    if clube_ativo and bonus_pct_clube is not None:
        return max(bonus_pct, bonus_pct_clube)
    return bonus_pct


def resumo_bonus(historico: list[float]) -> tuple[float, float] | None:
    """(média, máximo) dos bônus; None se não houver histórico."""
    if not historico:
        return None
    return sum(historico) / len(historico), max(historico)


def avaliar_bonus(atual: float, historico: list[float]) -> str:
    """Compara o bônus atual com as outras promoções do mesmo par."""
    resumo = resumo_bonus(historico)
    if resumo is None:
        return "sem histórico para comparar"
    media, maximo = resumo
    if atual >= maximo:
        return "🔥 igual ou acima do máximo"
    if atual >= media:
        return "👍 acima da média"
    return "⏳ abaixo da média: talvez valha esperar"


def razao_de_paridade(paridade: float) -> tuple[float, float]:
    """1/3.5 -> (3.5, 1.0): quantos pontos de origem viram quantos no destino."""
    if paridade >= 1:
        return 1.0, round(paridade, 4)
    return round(1 / paridade, 4), 1.0


def paridade_de_razao(de: float, para: float) -> float:
    if de <= 0 or para <= 0:
        raise ValueError("razão deve ser positiva")
    return para / de


def dias_restantes(data: date, hoje: date) -> int:
    return (data - hoje).days


def pontos_vencendo(validade: date | None, hoje: date, dias: int = 60) -> bool:
    return validade is not None and 0 <= dias_restantes(validade, hoje) < dias


def promocao_terminando(fim: date, hoje: date, dias: int = 3) -> bool:
    return 0 <= dias_restantes(fim, hoje) < dias


def centavos(reais: float) -> int:
    """Converte o valor digitado em reais para centavos."""
    return round(reais * 100)


def brl(centavos: int) -> str:
    """1234567 -> 'R$ 12.345,67'."""
    sinal = "-" if centavos < 0 else ""
    reais, cents = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{cents:02d}"


def pts(n: int) -> str:
    """95000 -> '95.000'."""
    return f"{n:,}".replace(",", ".")


def pct_br(x: float) -> str:
    """12.345 -> '12,3%'."""
    return f"{x:.1f}".replace(".", ",") + "%"


def data_br(d: date) -> str:
    return d.strftime("%d/%m/%Y")
