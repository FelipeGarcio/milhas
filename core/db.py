from datetime import date
from pathlib import Path

from sqlalchemy import func
from sqlmodel import Session, SQLModel, create_engine, select

from core import models  # noqa: F401  (registra as tabelas)
from core.models import CustoMilheiro, Programa, Promocao, Saldo
from core.seed import seed

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "milhas.db"
DB_PATH.parent.mkdir(exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}")


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)


def get_session() -> Session:
    return Session(engine, expire_on_commit=False)


# Consultas compartilhadas entre páginas


def programas(s: Session) -> dict[int, Programa]:
    return {p.id: p for p in s.exec(select(Programa).order_by(Programa.id))}


def programa_por_nome(s: Session, nome: str) -> Programa | None:
    return s.exec(select(Programa).where(Programa.nome == nome)).first()


def saldos_atuais(s: Session) -> dict[int, Saldo]:
    """Último saldo registrado de cada programa."""
    ultimo = (
        select(Saldo.programa_id, func.max(Saldo.registrado_em).label("m"))
        .group_by(Saldo.programa_id)
        .subquery()
    )
    q = select(Saldo).join(
        ultimo, (Saldo.programa_id == ultimo.c.programa_id) & (Saldo.registrado_em == ultimo.c.m)
    )
    return {x.programa_id: x for x in s.exec(q)}


def ultimo_milheiro(s: Session, programa_id: int) -> CustoMilheiro | None:
    q = (
        select(CustoMilheiro)
        .where(CustoMilheiro.programa_id == programa_id)
        .order_by(CustoMilheiro.data.desc(), CustoMilheiro.id.desc())
    )
    return s.exec(q).first()


def promocoes_ativas(s: Session, hoje: date) -> list[Promocao]:
    q = select(Promocao).where(Promocao.inicio <= hoje, Promocao.fim >= hoje).order_by(Promocao.fim)
    return list(s.exec(q))
