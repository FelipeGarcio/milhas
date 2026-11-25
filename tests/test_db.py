from datetime import date, datetime

from sqlmodel import Session, SQLModel, create_engine, select

from core import db
from core.models import CustoMilheiro, Programa, Promocao, RegraTransferencia, Saldo
from core.seed import seed


def _sessao() -> Session:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    return Session(engine)


def test_seed_idempotente():
    s = _sessao()
    seed(s)
    seed(s)
    assert len(s.exec(select(Programa)).all()) == 6
    regras = s.exec(select(RegraTransferencia)).all()
    assert len(regras) == 5
    iberia = db.programa_por_nome(s, "Iberia Plus")
    assert next(r for r in regras if r.destino_id == iberia.id).paridade == 1 / 3.5


def test_saldo_atual_e_ultimo_milheiro():
    s = _sessao()
    seed(s)
    livelo = db.programa_por_nome(s, "Livelo")
    s.add(Saldo(programa_id=livelo.id, pontos=10, registrado_em=datetime(2026, 1, 1)))
    s.add(Saldo(programa_id=livelo.id, pontos=20, registrado_em=datetime(2026, 2, 1)))
    s.add(CustoMilheiro(programa_id=livelo.id, valor_centavos=2800, data=date(2026, 1, 1)))
    s.add(CustoMilheiro(programa_id=livelo.id, valor_centavos=2500, data=date(2026, 3, 1)))
    s.commit()
    assert db.saldos_atuais(s)[livelo.id].pontos == 20
    assert db.ultimo_milheiro(s, livelo.id).valor_centavos == 2500


def test_milheiro_programa_usa_melhor_promocao_e_clube():
    s = _sessao()
    seed(s)
    livelo, azul = db.programa_por_nome(s, "Livelo"), db.programa_por_nome(s, "Azul Fidelidade")
    hoje = date(2026, 11, 24)
    assert db.milheiro_programa(s, azul.id, hoje)[0] is None
    s.add(CustoMilheiro(programa_id=livelo.id, valor_centavos=2_500, data=hoje))
    s.commit()
    assert db.milheiro_programa(s, azul.id, hoje)[0] == 2_500  # paridade-base, sem promoção
    s.add(Promocao(origem_id=livelo.id, destino_id=azul.id, bonus_pct=80, bonus_pct_clube=90,
                   inicio=date(2026, 11, 20), fim=date(2026, 11, 30)))  # fmt: skip
    s.add(Promocao(origem_id=livelo.id, destino_id=azul.id, bonus_pct=100,
                   inicio=date(2026, 10, 1), fim=date(2026, 10, 5)))  # encerrada  # fmt: skip
    s.commit()
    assert db.milheiro_programa(s, azul.id, hoje)[0] == 1_389  # 2500 / 1,8
    azul.clube_ativo = True
    s.commit()
    assert db.milheiro_programa(s, azul.id, hoje)[0] == 1_316  # 2500 / 1,9
    assert db.milheiro_programa(s, livelo.id, hoje)[0] == 2_500
