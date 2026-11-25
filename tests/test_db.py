from datetime import date, datetime

from sqlmodel import Session, SQLModel, create_engine, select

from core import db
from core.models import CustoMilheiro, Programa, RegraTransferencia, Saldo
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
