"""Promoções de transferência bonificada e regras de transferência (paridades)."""

from collections import defaultdict
from datetime import date, timedelta

import pandas as pd
import streamlit as st
from sqlmodel import select

from core import db
from core.calc import (
    avaliar_bonus,
    bonus_aplicavel,
    data_br,
    dias_restantes,
    paridade_de_razao,
    pts,
    razao_de_paridade,
    resumo_bonus,
)
from core.models import Promocao, RegraTransferencia
from core.ui import pagina, recarregar

pagina("Promoções", "🎁")
hoje = date.today()
um_ano = hoje - timedelta(days=365)

with db.get_session() as s:
    progs = db.programas(s)
    promos = list(s.exec(select(Promocao).order_by(Promocao.inicio.desc(), Promocao.id.desc())))
    regras = list(s.exec(select(RegraTransferencia).order_by(RegraTransferencia.id)))

nomes = {pid: p.nome for pid, p in progs.items()}
ids = {p.nome: pid for pid, p in progs.items()}
origens = [p.nome for p in progs.values() if p.tipo == "banco"] + [
    p.nome for p in progs.values() if p.tipo == "companhia"
]
companhias = [p.nome for p in progs.values() if p.tipo == "companhia"]


def par(p) -> str:
    return f"{nomes[p.origem_id]} → {nomes[p.destino_id]}"


def bonus_txt(b: float | None) -> str:
    return "—" if b is None else f"{b:g}%"


# ---------- Nova promoção ----------
with st.expander("➕ Nova promoção de transferência", expanded=not promos):
    with st.form("nova_promocao", clear_on_submit=True):
        c = st.columns(4)
        origem = c[0].selectbox("De", origens)
        destino = c[1].selectbox("Para", companhias)
        bonus = c[2].number_input("Bônus (%)", 0.0, 1000.0, step=5.0)
        bonus_clube = c[3].number_input(
            "Bônus para clube (%)", 0.0, 1000.0, value=None, step=5.0, placeholder="não tem"
        )
        c = st.columns(4)
        inicio = c[0].date_input("Início", hoje, format="DD/MM/YYYY")
        fim = c[1].date_input("Fim", hoje + timedelta(days=3), format="DD/MM/YYYY")
        validade = c[2].number_input("Validade do bônus (meses)", 0, 120, value=None, placeholder="—")
        limite = c[3].number_input("Limite de pontos bônus", 0, value=None, step=1000, placeholder="sem limite")
        c = st.columns(2)
        link = c[0].text_input("Link")
        obs = c[1].text_input("Observações")
        if st.form_submit_button("Salvar promoção", type="primary"):
            if origem == destino:
                st.error("Origem e destino precisam ser diferentes.")
            elif fim < inicio:
                st.error("O fim não pode ser antes do início.")
            elif bonus <= 0 and not bonus_clube:
                st.error("Informe o bônus.")
            else:
                with db.get_session() as s:
                    s.add(
                        Promocao(
                            origem_id=ids[origem], destino_id=ids[destino], bonus_pct=bonus,
                            bonus_pct_clube=bonus_clube, inicio=inicio, fim=fim,
                            validade_bonus_meses=validade, limite_bonus=limite,
                            link=link.strip(), observacoes=obs.strip(),
                        )  # fmt: skip
                    )
                    s.commit()
                recarregar("Promoção salva.")

# ---------- Ativas ----------
recentes = [p for p in promos if p.inicio >= um_ano]
historico: dict[tuple[int, int], list[Promocao]] = defaultdict(list)
for p in recentes:
    historico[(p.origem_id, p.destino_id)].append(p)

st.subheader("Promoções ativas")
ativas = sorted((p for p in promos if p.inicio <= hoje <= p.fim), key=lambda p: p.fim)
if not ativas:
    st.info("Nenhuma promoção ativa hoje.")
else:
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Transferência": par(p),
                    "Bônus": bonus_txt(p.bonus_pct),
                    "Bônus clube": bonus_txt(p.bonus_pct_clube),
                    "Para você": bonus_txt(
                        bonus_aplicavel(p.bonus_pct, p.bonus_pct_clube, progs[p.destino_id].clube_ativo)
                    ),
                    "Termina em": data_br(p.fim),
                    "Dias restantes": dias_restantes(p.fim, hoje),
                    "Limite bônus": pts(p.limite_bonus) if p.limite_bonus is not None else "sem limite",
                    "Validade bônus": f"{p.validade_bonus_meses} meses" if p.validade_bonus_meses else "—",
                    "Vs. últimos 12 meses": avaliar_bonus(
                        p.bonus_pct,
                        [q.bonus_pct for q in historico[(p.origem_id, p.destino_id)] if q.id != p.id],
                    ),
                    "Link": p.link or None,
                    "Observações": p.observacoes,
                }
                for p in ativas
            ]
        ),
        hide_index=True,
        column_config={"Link": st.column_config.LinkColumn()},
    )
    st.caption("“Para você” usa o bônus de clube quando o clube do destino está marcado como ativo na Carteira.")

proximas = [p for p in promos if p.inicio > hoje]
if proximas:
    st.caption(
        "Agendadas: "
        + "; ".join(f"{par(p)} {bonus_txt(p.bonus_pct)} a partir de {data_br(p.inicio)}" for p in proximas)
    )

# ---------- Histórico 12 meses ----------
st.subheader("Histórico de bônus · últimos 12 meses")
if not historico:
    st.info("Sem promoções com início nos últimos 12 meses.")
else:
    linhas = []
    for (o, d), lista in sorted(historico.items(), key=lambda kv: (nomes[kv[0][0]], nomes[kv[0][1]])):
        media, maximo = resumo_bonus([p.bonus_pct for p in lista])
        clubes = [p.bonus_pct_clube for p in lista if p.bonus_pct_clube is not None]
        linhas.append(
            {
                "Transferência": f"{nomes[o]} → {nomes[d]}",
                "Promoções": len(lista),
                "Média": f"{media:.0f}%",
                "Máximo": f"{maximo:g}%",
                "Máximo clube": bonus_txt(max(clubes)) if clubes else "—",
                "Última": f"{bonus_txt(lista[0].bonus_pct)} em {data_br(lista[0].inicio)}",
            }
        )
    st.dataframe(pd.DataFrame(linhas), hide_index=True)

if promos:
    with st.expander("🗑️ Excluir promoção cadastrada errada"):
        alvo = st.selectbox(
            "Promoção",
            promos,
            format_func=lambda p: f"{par(p)} · {bonus_txt(p.bonus_pct)} · {data_br(p.inicio)} a {data_br(p.fim)}",
        )
        if st.button("Excluir", type="secondary"):
            with db.get_session() as s:
                s.delete(s.get(Promocao, alvo.id))
                s.commit()
            recarregar("Promoção excluída.")

# ---------- Regras de transferência ----------
st.subheader("Regras de transferência (paridades)")
st.caption(
    "Ex.: Livelo → Iberia 3,5:1 = 3,5 pontos Livelo viram 1 Avios. "
    "Mínimo e múltiplo são em pontos de origem. Adicione linhas no fim da tabela ou apague com a lixeira."
)
original = pd.DataFrame(
    [
        {
            "id": r.id,
            "De": nomes[r.origem_id],
            "Para": nomes[r.destino_id],
            "Pontos de origem": razao_de_paridade(r.paridade)[0],
            "Pontos no destino": razao_de_paridade(r.paridade)[1],
            "Mínimo": r.minimo,
            "Múltiplo": r.multiplo,
        }
        for r in regras
    ],
    columns=["id", "De", "Para", "Pontos de origem", "Pontos no destino", "Mínimo", "Múltiplo"],
)
chave = "editor_regras"
nome_col = st.column_config.SelectboxColumn(options=list(ids), required=True)
razao_col = st.column_config.NumberColumn(min_value=0.0001, step=0.5, required=True)
editado = st.data_editor(
    original,
    key=chave,
    num_rows="dynamic",
    hide_index=True,
    disabled=["id"],
    column_order=["De", "Para", "Pontos de origem", "Pontos no destino", "Mínimo", "Múltiplo"],
    column_config={
        "De": nome_col, "Para": nome_col, "Pontos de origem": razao_col, "Pontos no destino": razao_col,
        "Mínimo": st.column_config.NumberColumn(min_value=0, step=1, default=0),
        "Múltiplo": st.column_config.NumberColumn(min_value=1, step=1, default=1),
    },  # fmt: skip
)
if st.button("Salvar regras"):
    erros = [
        f"Linha {i + 1}: preencha De, Para e a razão (De ≠ Para)."
        for i, r in editado.iterrows()
        if any(pd.isna(r[c]) for c in ["De", "Para", "Pontos de origem", "Pontos no destino"])
        or r["De"] == r["Para"]
        or r["Pontos de origem"] <= 0
        or r["Pontos no destino"] <= 0
    ]
    if erros:
        for e in erros:
            st.error(e)
    else:
        with db.get_session() as s:
            for rid in set(original["id"]) - set(editado["id"].dropna()):
                s.delete(s.get(RegraTransferencia, int(rid)))
            for _, r in editado.iterrows():
                regra = RegraTransferencia() if pd.isna(r["id"]) else s.get(RegraTransferencia, int(r["id"]))
                regra.origem_id, regra.destino_id = ids[r["De"]], ids[r["Para"]]
                regra.paridade = paridade_de_razao(r["Pontos de origem"], r["Pontos no destino"])
                regra.minimo = 0 if pd.isna(r["Mínimo"]) else int(r["Mínimo"])
                regra.multiplo = 1 if pd.isna(r["Múltiplo"]) else max(1, int(r["Múltiplo"]))
                s.add(regra)
            s.commit()
        del st.session_state[chave]  # senão o editor reaplica as edições sobre os dados novos
        recarregar("Regras salvas.")
