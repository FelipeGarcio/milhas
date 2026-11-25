from datetime import date
from pathlib import Path

from sqlalchemy import func
from sqlmodel import Session, SQLModel, create_engine, select

from core import models  # noqa: F401  (registra as tabelas)
from core.calc import bonus_aplicavel, brl, custo_milheiro_destino, data_br
from core.models import CustoMilheiro, Programa, Promocao, RegraTransferencia, Saldo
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


def melhor_bonus(s: Session, destino_id: int, hoje: date) -> float:
    """Maior bônus ativo Livelo -> destino, usando o bônus de clube se o clube do destino estiver ativo."""
    livelo, destino = programa_por_nome(s, "Livelo"), s.get(Programa, destino_id)
    return max(
        (
            bonus_aplicavel(p.bonus_pct, p.bonus_pct_clube, destino.clube_ativo)
            for p in promocoes_ativas(s, hoje)
            if p.origem_id == livelo.id and p.destino_id == destino_id
        ),
        default=0.0,
    )


def milheiro_programa(s: Session, pid: int, hoje: date) -> tuple[int | None, str]:
    """(custo do milheiro em centavos, de onde veio). Companhia: Livelo + melhor promoção ativa."""
    livelo = programa_por_nome(s, "Livelo")
    mil_livelo = ultimo_milheiro(s, livelo.id)
    if pid == livelo.id:
        if mil_livelo:
            return mil_livelo.valor_centavos, f"registrado em {data_br(mil_livelo.data)}"
        return None, "Cadastre o custo do milheiro Livelo na Carteira."
    regra = s.exec(
        select(RegraTransferencia).where(
            RegraTransferencia.origem_id == livelo.id, RegraTransferencia.destino_id == pid
        )
    ).first()
    if regra and mil_livelo:
        bonus = melhor_bonus(s, pid, hoje)
        v = custo_milheiro_destino(mil_livelo.valor_centavos, regra.paridade, bonus)
        promo = f"promoção de {bonus:g}%" if bonus else "sem promoção ativa"
        return v, f"Livelo a {brl(mil_livelo.valor_centavos)}, paridade {regra.paridade:.4g}, {promo}"
    if m := ultimo_milheiro(s, pid):
        return m.valor_centavos, f"último custo registrado em {data_br(m.data)}"
    return None, "Sem custo do milheiro: cadastre o da Livelo na Carteira."
