"""Saldos, custo do milheiro, valor estimado da carteira e clubes ativos."""

from datetime import date

import pandas as pd
import streamlit as st

from core import db
from core.calc import brl, centavos, data_br, pontos_vencendo, pts
from core.models import ORIGENS_MILHEIRO, CustoMilheiro, Programa, Saldo
from core.ui import pagina, recarregar

pagina("Carteira", "👛")
hoje = date.today()

with db.get_session() as s:
    progs = db.programas(s)
    saldos = db.saldos_atuais(s)
    milheiros = {pid: db.milheiro_programa(s, pid, hoje) for pid in progs}

ids = {p.nome: pid for pid, p in progs.items()}

# ---------- Formulários ----------
c1, c2 = st.columns(2)
with c1.form("novo_saldo", clear_on_submit=True):
    st.markdown("**Atualizar saldo**")
    programa = st.selectbox("Programa", list(ids))
    pontos = st.number_input("Saldo atual (pontos)", 0, step=1000)
    validade = st.date_input("Validade dos pontos que vencem primeiro (opcional)", None, format="DD/MM/YYYY")
    if st.form_submit_button("Salvar saldo", type="primary"):
        with db.get_session() as s:
            s.add(Saldo(programa_id=ids[programa], pontos=pontos, validade=validade))
            s.commit()
        recarregar(f"Saldo {programa} atualizado.")

with c2.form("novo_milheiro", clear_on_submit=True):
    st.markdown("**Custo do milheiro** (R$ por 1.000 pontos)")
    programa_m = st.selectbox("Programa", list(ids), key="prog_milheiro")
    valor = st.number_input("Valor (R$)", 0.0, step=0.5, format="%.2f")
    origem = st.selectbox("Como foi obtido", ORIGENS_MILHEIRO)
    data_m = st.date_input("Data", hoje, format="DD/MM/YYYY")
    if st.form_submit_button("Salvar custo", type="primary"):
        if valor <= 0:
            st.error("Informe o valor.")
        else:
            with db.get_session() as s:
                s.add(
                    CustoMilheiro(
                        programa_id=ids[programa_m], valor_centavos=centavos(valor), origem=origem, data=data_m
                    )
                )
                s.commit()
            recarregar(f"Custo do milheiro {programa_m} salvo.")


# ---------- Clubes ----------
def _salvar_clube(pid: int) -> None:
    with db.get_session() as s:
        p = s.get(Programa, pid)
        p.clube_ativo = st.session_state[f"clube_{pid}"]
        s.add(p)
        s.commit()


st.subheader("Clubes ativos")
st.caption("Com o clube ativo, as promoções usam o bônus de clube no cálculo do milheiro.")
companhias = [p for p in progs.values() if p.tipo == "companhia"]
for col, p in zip(st.columns(len(companhias)), companhias):
    col.toggle(p.nome, value=p.clube_ativo, key=f"clube_{p.id}", on_change=_salvar_clube, args=(p.id,))

# ---------- Saldos ----------
st.subheader("Saldos")
linhas, total = [], 0
for pid, p in progs.items():
    sd = saldos.get(pid)
    mil, fonte = milheiros[pid]
    qtd = sd.pontos if sd else 0
    valor_est = round(qtd * mil / 1000) if mil else None
    total += valor_est or 0
    vence = sd.validade if sd else None
    linhas.append(
        {
            "Programa": p.nome,
            "Saldo": pts(qtd),
            "Atualizado em": data_br(sd.registrado_em) if sd else "—",
            "Validade": data_br(vence) if vence else "—",
            "Vence em até 60 dias": pts(qtd) if pontos_vencendo(vence, hoje, 60) else "",
            "Vence em até 90 dias": pts(qtd) if pontos_vencendo(vence, hoje, 90) else "",
            "Milheiro": brl(mil) if mil else "—",
            "Valor estimado": brl(valor_est) if valor_est is not None else "—",
            "Origem do milheiro": fonte,
        }
    )
st.metric("Valor estimado da carteira", brl(total))
st.dataframe(pd.DataFrame(linhas), hide_index=True)
st.caption(
    "Milheiro das companhias = custo do milheiro Livelo ajustado pela paridade e pela melhor promoção ativa. "
    "A validade vale para o saldo informado inteiro."
)
