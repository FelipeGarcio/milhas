"""Partes de interface compartilhadas entre as páginas."""

from datetime import date

import streamlit as st
from sqlmodel import select

from core import db
from core.calc import brl, data_br, dias_restantes, pontos_vencendo, promocao_terminando, pts
from core.models import Cotacao

DIAS_RECORDE = 7  # só alerta recorde de preço pesquisado nos últimos N dias


def pagina(titulo: str, icone: str) -> None:
    st.set_page_config(page_title=f"{titulo} · Milhas", page_icon=icone, layout="wide")
    db.init_db()
    if msg := st.session_state.pop("flash", None):
        st.success(msg)
    for msg in alertas(date.today()):
        st.warning(msg)
    st.title(f"{icone} {titulo}")


def recarregar(msg: str) -> None:
    """Mostra msg após o rerun (st.success some quando a página recarrega)."""
    st.session_state["flash"] = msg
    st.rerun()


def _em(n: int) -> str:
    return "hoje" if n == 0 else f"em {n} dia(s)"


def alertas(hoje: date) -> list[str]:
    msgs = []
    with db.get_session() as s:
        progs = db.programas(s)
        for p in db.promocoes_ativas(s, hoje):
            if promocao_terminando(p.fim, hoje):
                msgs.append(
                    f"⏰ Promoção {progs[p.origem_id].nome} → {progs[p.destino_id].nome} "
                    f"({p.bonus_pct:g}%) termina {_em(dias_restantes(p.fim, hoje))} ({data_br(p.fim)})."
                )
        for sd in db.saldos_atuais(s).values():
            if sd.pontos > 0 and pontos_vencendo(sd.validade, hoje):
                msgs.append(
                    f"⌛ {pts(sd.pontos)} pontos {progs[sd.programa_id].nome} vencem "
                    f"{_em(dias_restantes(sd.validade, hoje))} ({data_br(sd.validade)})."
                )
        em_dinheiro = s.exec(
            select(Cotacao)
            .where(Cotacao.programa_id.is_(None), Cotacao.preco_dinheiro_centavos.is_not(None))
            .order_by(Cotacao.data_pesquisa, Cotacao.id)
        )
        minimo: dict[tuple[str, str], int] = {}
        recordes: dict[tuple[str, str], str] = {}
        for c in em_dinheiro:
            rota = (c.origem, c.destino)
            preco = round(c.preco_dinheiro_centavos / c.passageiros)
            ant = minimo.get(rota)
            if ant is not None and preco < ant and dias_restantes(hoje, c.data_pesquisa) <= DIAS_RECORDE:
                recordes[rota] = (
                    f"📉 {c.origem} → {c.destino}: {brl(preco)}/pax ({c.companhia or 'sem companhia'}, "
                    f"ida {data_br(c.data_ida)}) é o menor preço já registrado para a rota "
                    f"(anterior: {brl(ant)})."
                )
            minimo[rota] = preco if ant is None else min(ant, preco)
    return msgs + list(recordes.values())
