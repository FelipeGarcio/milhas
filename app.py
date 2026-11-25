"""Página Comparar: cotações de uma rota ranqueadas por custo efetivo por passageiro."""

from datetime import date, datetime

import pandas as pd
import streamlit as st
from sqlmodel import select

from core import db
from core.calc import (
    brl,
    centavos,
    custo_efetivo,
    data_br,
    economia,
    livelo_a_transferir,
    pct_br,
    pts,
    valor_por_milheiro,
)
from core.models import Cotacao, RegraTransferencia
from core.ui import pagina, recarregar

DINHEIRO = "Dinheiro"

def comparar() -> None:
    pagina("Comparar", "✈️")
    hoje = date.today()

    with db.get_session() as s:
        progs = db.programas(s)
        livelo = db.programa_por_nome(s, "Livelo")
        cotacoes = list(s.exec(select(Cotacao).order_by(Cotacao.id)))
        regras = {
            r.destino_id: r
            for r in s.exec(select(RegraTransferencia).where(RegraTransferencia.origem_id == livelo.id))
        }
        saldos = {pid: sd.pontos for pid, sd in db.saldos_atuais(s).items()}
        bonus_atual = {pid: db.melhor_bonus(s, pid, hoje) for pid in progs}
        milheiro_calculado = {pid: db.milheiro_programa(s, pid, hoje) for pid in progs}

    companhias = {p.nome: p.id for p in progs.values() if p.tipo == "companhia"}
    ultima = cotacoes[-1] if cotacoes else None

    # ---------- Nova cotação ----------
    with st.expander("➕ Nova cotação", expanded=not cotacoes):
        tipo = st.radio("Pagamento", [DINHEIRO, "Pontos"], horizontal=True)
        with st.form("nova_cotacao", clear_on_submit=True):
            c = st.columns(4)
            origem = c[0].text_input("Origem (IATA)", ultima.origem if ultima else "MGF", max_chars=3)
            destino = c[1].text_input("Destino (IATA)", ultima.destino if ultima else "LHR", max_chars=3)
            ida = c[2].date_input("Ida", ultima.data_ida if ultima else hoje, format="DD/MM/YYYY")
            volta = c[3].date_input("Volta (opcional)", None, format="DD/MM/YYYY")
            c = st.columns(4)
            companhia = c[0].text_input("Companhia")
            pax = c[1].number_input("Passageiros", 1, 9, 1)
            link = c[2].text_input("Link")
            bagagem = c[3].checkbox("Bagagem despachada")
            c = st.columns(4)
            if tipo == "Pontos":
                programa = c[0].selectbox("Programa", list(companhias))
                pontos = c[1].number_input("Pontos (total)", 0, step=1000)
                taxas = c[2].number_input("Taxas (R$, total)", 0.0, step=10.0, format="%.2f")
            else:
                preco = c[0].number_input("Preço (R$, total)", 0.0, step=10.0, format="%.2f")
            notas = c[3].text_input("Notas")
            if st.form_submit_button("Salvar cotação", type="primary"):
                origem, destino = origem.strip().upper(), destino.strip().upper()
                if len(origem) != 3 or len(destino) != 3:
                    st.error("Use códigos IATA de 3 letras.")
                elif volta and volta < ida:
                    st.error("A volta não pode ser antes da ida.")
                elif tipo == "Pontos" and pontos <= 0:
                    st.error("Informe os pontos.")
                elif tipo == DINHEIRO and preco <= 0:
                    st.error("Informe o preço.")
                else:
                    nova = Cotacao(
                        origem=origem, destino=destino, data_ida=ida, data_volta=volta,
                        companhia=companhia.strip(), passageiros=pax, bagagem=bagagem,
                        link=link.strip(), notas=notas.strip(),
                    )  # fmt: skip
                    if tipo == "Pontos":
                        nova.programa_id = companhias[programa]
                        nova.pontos, nova.taxas_centavos = pontos, centavos(taxas)
                    else:
                        nova.preco_dinheiro_centavos = centavos(preco)
                    with db.get_session() as s:
                        s.add(nova)
                        s.commit()
                    recarregar("Cotação salva.")

    if not cotacoes:
        st.info("Cadastre a primeira cotação acima.")
        st.stop()

    # ---------- Filtro ----------
    rotas = sorted({(x.origem, x.destino) for x in cotacoes})
    c = st.columns([2, 2, 1])
    rota = c[0].selectbox(
        "Rota", rotas, index=rotas.index((ultima.origem, ultima.destino)),
        format_func=lambda r: f"{r[0]} → {r[1]}",
    )  # fmt: skip
    da_rota = [x for x in cotacoes if (x.origem, x.destino) == rota]
    ref_ida = c[1].date_input("Data de ida", da_rota[-1].data_ida, format="DD/MM/YYYY")
    janela = c[2].number_input("Janela (± dias)", 0, 60, 3)
    na_janela = [x for x in da_rota if abs((x.data_ida - ref_ida).days) <= janela]


    # ---------- Milheiro de cada programa ----------
    pids = sorted({x.programa_id for x in na_janela if x.programa_id})
    milheiro: dict[int, int | None] = {}
    if pids:
        with st.expander("Milheiro usado no cálculo (R$ por 1.000 pontos) — edite para sobrescrever", True):
            for col, pid in zip(st.columns(len(pids)), pids):
                v, fonte = milheiro_calculado[pid]
                # a key inclui o valor calculado para a sobrescrita não sobreviver a uma mudança de dados
                r = col.number_input(
                    progs[pid].nome, 0.0, value=(v or 0) / 100, step=0.5, format="%.2f", key=f"mil_{pid}_{v}"
                )
                milheiro[pid] = centavos(r) or None
                col.caption(fonte)

    # ---------- Ranking ----------
    precos_dinheiro = [
        round(x.preco_dinheiro_centavos / x.passageiros)
        for x in na_janela
        if x.programa_id is None and x.preco_dinheiro_centavos
    ]
    ref_dinheiro = min(precos_dinheiro, default=None)
    saldo_livelo = saldos.get(livelo.id, 0)


    def simnao(b: bool | None) -> str:
        return "—" if b is None else ("✅" if b else "❌")


    linhas = []
    for x in na_janela:
        pax = x.passageiros
        linha = {
            "Pagamento": DINHEIRO, "Companhia": x.companhia, "Ida": data_br(x.data_ida),
            "Volta": data_br(x.data_volta) if x.data_volta else "", "Pax": pax,
            "Bagagem": "✓" if x.bagagem else "", "Pontos/pax": "", "Taxas/pax": "",
            "Custo efetivo/pax": "—", "Milheiro usado": "", "Valor do milheiro": "",
            "Economia vs dinheiro": "", "Livelo a transferir (1 pax)": "", "Cobre 1 pax": "", "Cobre 2 pax": "",
            "_custo": None, "_compensa": None,
        }  # fmt: skip
        if x.programa_id is None:
            if x.preco_dinheiro_centavos:
                linha["_custo"] = round(x.preco_dinheiro_centavos / pax)
                linha["Custo efetivo/pax"] = brl(linha["_custo"])
            linhas.append(linha)
            continue

        pid = x.programa_id
        pp, taxas_pp = round((x.pontos or 0) / pax), round(x.taxas_centavos / pax)
        mil = milheiro.get(pid)
        linha |= {"Pagamento": progs[pid].nome, "Pontos/pax": pts(pp), "Taxas/pax": brl(taxas_pp)}
        if mil:
            linha["_custo"] = custo_efetivo(pp, mil, taxas_pp)
            linha["Custo efetivo/pax"] = brl(linha["_custo"])
            linha["Milheiro usado"] = brl(mil)
        if ref_dinheiro and pp > 0:
            vpm = valor_por_milheiro(ref_dinheiro, taxas_pp, pp)
            linha["Valor do milheiro"] = brl(vpm)
            if mil:
                linha["_compensa"] = vpm > mil
        if ref_dinheiro and linha["_custo"] is not None:
            valor, pct = economia(ref_dinheiro, linha["_custo"])
            linha["Economia vs dinheiro"] = f"{brl(valor)} ({pct_br(pct)})"
        if regra := regras.get(pid):
            bonus, saldo_dest = bonus_atual[pid], saldos.get(pid, 0)
            # shortcut: ignora limite_bonus da promoção; vale revisar em transferências muito grandes
            n1, n2 = (
                livelo_a_transferir(pp * k, saldo_dest, regra.paridade, bonus, regra.minimo, regra.multiplo)
                for k in (1, 2)
            )
            linha["Livelo a transferir (1 pax)"] = pts(n1)
            linha["Cobre 1 pax"], linha["Cobre 2 pax"] = simnao(n1 <= saldo_livelo), simnao(n2 <= saldo_livelo)
        else:
            linha["Livelo a transferir (1 pax)"] = "sem regra"
        linhas.append(linha)

    st.subheader(f"Ranking · ida entre {data_br(ref_ida)} ± {janela} dia(s)")
    if not linhas:
        st.info("Nenhuma cotação nesta janela de datas.")
    else:
        linhas.sort(key=lambda r: (r["_custo"] is None, r["_custo"] or 0))
        df = pd.DataFrame(linhas)
        compensa = df.pop("_compensa").tolist()
        df.pop("_custo")
        cor = {True: "color: #1a7f37; font-weight: bold", False: "color: #cf222e; font-weight: bold", None: ""}
        estilo = df.style.apply(lambda col: [cor[v] for v in compensa], subset=["Valor do milheiro"])
        st.dataframe(estilo, hide_index=True)
        ref_txt = brl(ref_dinheiro) if ref_dinheiro else "nenhuma cotação em dinheiro na janela"
        st.caption(
            f"Referência em dinheiro (menor preço/pax na janela): {ref_txt}. "
            f"Saldo Livelo: {pts(saldo_livelo)}. Valor do milheiro em verde = usar pontos compensa. "
            "Livelo a transferir já desconta o saldo que você tem no programa de destino."
        )

    # ---------- Editar cotações salvas ----------
    st.subheader(f"Cotações salvas · {rota[0]} → {rota[1]}")
    nomes = {pid: p.nome for pid, p in progs.items()}
    original = pd.DataFrame(
        [
            {
                "id": x.id, "Pesquisa": x.data_pesquisa, "Origem": x.origem, "Destino": x.destino,
                "Ida": x.data_ida, "Volta": x.data_volta, "Companhia": x.companhia,
                "Programa": nomes.get(x.programa_id, DINHEIRO), "Pontos": x.pontos,
                "Taxas (R$)": x.taxas_centavos / 100,
                "Preço (R$)": None if x.preco_dinheiro_centavos is None else x.preco_dinheiro_centavos / 100,
                "Pax": x.passageiros, "Bagagem": x.bagagem, "Link": x.link, "Notas": x.notas,
            }  # fmt: skip
            for x in reversed(da_rota)
        ]
    ).set_index("id")
    data_col = st.column_config.DateColumn(format="DD/MM/YYYY")
    reais_col = st.column_config.NumberColumn(min_value=0.0, format="localized")
    chave = f"editor_{rota[0]}_{rota[1]}"
    editado = st.data_editor(
        original,
        key=chave,
        num_rows="delete",
        column_config={
            "Pesquisa": data_col, "Ida": data_col, "Volta": data_col,
            "Programa": st.column_config.SelectboxColumn(options=[DINHEIRO, *companhias], required=True),
            "Pontos": st.column_config.NumberColumn(min_value=0, step=1, format="localized"),
            "Taxas (R$)": reais_col, "Preço (R$)": reais_col,
            "Pax": st.column_config.NumberColumn(min_value=1, max_value=9, step=1, required=True),
            "Link": st.column_config.LinkColumn(),
        },  # fmt: skip
    )
    st.caption("Edite as células ou selecione linhas e apague (lixeira). Depois clique em salvar.")


    def _vazio(v) -> bool:
        return v is None or (not isinstance(v, str) and pd.isna(v))


    def _data(v) -> date | None:
        if _vazio(v):
            return None
        return v.date() if isinstance(v, datetime) else v


    if st.button("Salvar alterações"):
        erros = []
        for cid, r in editado.iterrows():
            dinheiro = r["Programa"] == DINHEIRO
            if dinheiro and (_vazio(r["Preço (R$)"]) or r["Preço (R$)"] <= 0):
                erros.append(f"Cotação {cid}: em dinheiro precisa de preço.")
            if not dinheiro and (_vazio(r["Pontos"]) or r["Pontos"] <= 0):
                erros.append(f"Cotação {cid}: em pontos precisa de pontos.")
            if _vazio(r["Ida"]):
                erros.append(f"Cotação {cid}: data de ida obrigatória.")
        if erros:
            for e in erros:
                st.error(e)
        else:
            with db.get_session() as s:
                for cid in set(original.index) - set(editado.index):
                    s.delete(s.get(Cotacao, int(cid)))
                for cid, r in editado.iterrows():
                    x = s.get(Cotacao, int(cid))
                    dinheiro = r["Programa"] == DINHEIRO
                    x.data_pesquisa = _data(r["Pesquisa"]) or x.data_pesquisa
                    x.origem, x.destino = r["Origem"].strip().upper(), r["Destino"].strip().upper()
                    x.data_ida, x.data_volta = _data(r["Ida"]), _data(r["Volta"])
                    x.companhia, x.link, x.notas = r["Companhia"] or "", r["Link"] or "", r["Notas"] or ""
                    x.programa_id = None if dinheiro else companhias[r["Programa"]]
                    x.pontos = None if dinheiro else int(r["Pontos"])
                    x.taxas_centavos = 0 if _vazio(r["Taxas (R$)"]) else centavos(r["Taxas (R$)"])
                    x.preco_dinheiro_centavos = None if _vazio(r["Preço (R$)"]) else centavos(r["Preço (R$)"])
                    x.passageiros, x.bagagem = int(r["Pax"]), bool(r["Bagagem"])
                s.commit()
            del st.session_state[chave]  # senão o editor reaplica as edições (e exclusões) sobre os dados novos
            recarregar("Alterações salvas.")


# Títulos em português no menu (sem isso o Streamlit usa os nomes dos arquivos: "app", "Promocoes"...)
st.navigation(
    [
        st.Page(comparar, title="Comparar", icon="✈️", default=True),
        st.Page("pages/2_Promocoes.py", title="Promoções", icon="🎁"),
        st.Page("pages/3_Carteira.py", title="Carteira", icon="👛"),
        st.Page("pages/4_Historico.py", title="Histórico", icon="📈"),
    ]
).run()
