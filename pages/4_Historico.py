"""Histórico de cotações: evolução de preço e pontos, menor preço por mês de viagem, exportação."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sqlmodel import select

from core import db
from core.calc import brl, data_br, pts
from core.models import Cotacao
from core.ui import pagina

DINHEIRO = "Dinheiro"
# Paleta categórica validada (daltonismo e contraste), na ordem fixa dos programas.
PALETA = {
    "light": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"],
    "dark": ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"],
}

pagina("Histórico", "📈")

with db.get_session() as s:
    progs = db.programas(s)
    cotacoes = list(s.exec(select(Cotacao).order_by(Cotacao.data_pesquisa, Cotacao.id)))

if not cotacoes:
    st.info("Nenhuma cotação registrada ainda. Cadastre na página Comparar.")
    st.stop()

cores = PALETA["dark" if st.context.theme.type == "dark" else "light"]
companhias_prog = [p for p in progs.values() if p.tipo == "companhia"]
# cor segue o programa (ordem de cadastro), nunca a posição no filtro
cor_programa = {p.nome: cores[i % len(cores)] for i, p in enumerate(companhias_prog)}

df = pd.DataFrame(
    [
        {
            "id": x.id,
            "pesquisa": x.data_pesquisa,
            "rota": f"{x.origem} → {x.destino}",
            "ida": x.data_ida,
            "volta": x.data_volta,
            "mes": x.data_ida.replace(day=1),
            "companhia": x.companhia or "(sem companhia)",
            "tipo": DINHEIRO if x.programa_id is None else "Pontos",
            "programa": progs[x.programa_id].nome if x.programa_id else DINHEIRO,
            "pax": x.passageiros,
            "preco_pp": round(x.preco_dinheiro_centavos / x.passageiros) if x.preco_dinheiro_centavos else None,
            "pontos_pp": round(x.pontos / x.passageiros) if x.pontos else None,
            "taxas_pp": round(x.taxas_centavos / x.passageiros),
            "bagagem": x.bagagem,
            "link": x.link,
            "notas": x.notas,
        }
        for x in cotacoes
    ]
)

# ---------- Filtros (uma linha) ----------
c = st.columns(4)
rotas = sorted(df["rota"].unique())
rota = c[0].selectbox("Rota", rotas, index=rotas.index(df["rota"].iloc[-1]))
meses = sorted(df.loc[df["rota"] == rota, "mes"].unique())
mes = c[1].selectbox("Mês de viagem", [None, *meses], format_func=lambda m: "Todos" if m is None else m.strftime("%m/%Y"))
companhias = sorted(df.loc[df["rota"] == rota, "companhia"].unique())
filtro_cias = c[2].multiselect("Companhia", companhias, placeholder="Todas")
tipo = c[3].radio("Pagamento", ["Todos", DINHEIRO, "Pontos"], horizontal=True)

f = df[df["rota"] == rota]
if mes is not None:
    f = f[f["mes"] == mes]
if filtro_cias:
    f = f[f["companhia"].isin(filtro_cias)]
if tipo != "Todos":
    f = f[f["tipo"] == tipo]

if f.empty:
    st.info("Nenhuma cotação com esses filtros.")
    st.stop()

st.caption(f"{len(f)} cotação(ões) · valores por passageiro")


def _layout(fig: go.Figure, titulo_y: str, prefixo: str = "") -> go.Figure:
    fig.update_layout(
        separators=",.",  # vírgula decimal, ponto de milhar
        hovermode="closest",
        margin=dict(t=10, b=10),
        legend=dict(orientation="h", y=1.1, x=0),
        xaxis=dict(title="Data da pesquisa", tickformat="%d/%m/%Y", showgrid=False),
        yaxis=dict(title=titulo_y, tickprefix=prefixo, tickformat=",.0f", rangemode="tozero"),
    )
    return fig


def _hover(d: pd.DataFrame, valor: str) -> list[list[str]]:
    return [
        [valor_txt, r.companhia, data_br(r.ida), data_br(r.pesquisa)]
        for valor_txt, r in zip(d[valor], d.itertuples())
    ]


HOVER = "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>Ida %{customdata[2]}<br>Pesquisa %{customdata[3]}<extra></extra>"

# ---------- Gráfico de preço ----------
din = f[f["preco_pp"].notna()].copy()
if not din.empty:
    st.subheader("Preço em dinheiro (R$ por passageiro)")
    din["preco_txt"] = din["preco_pp"].map(lambda v: brl(int(v)))
    menor = din.loc[din.groupby("pesquisa")["preco_pp"].idxmin()]
    fig = go.Figure()
    fig.add_scatter(
        x=din["pesquisa"], y=din["preco_pp"] / 100, mode="markers", name="Cotações",
        marker=dict(size=8, color=cores[0], opacity=0.35), customdata=_hover(din, "preco_txt"), hovertemplate=HOVER,
    )  # fmt: skip
    fig.add_scatter(
        x=menor["pesquisa"], y=menor["preco_pp"] / 100, mode="lines+markers", name="Menor do dia",
        line=dict(width=2, color=cores[0]), marker=dict(size=8, color=cores[0]),
        customdata=_hover(menor, "preco_txt"), hovertemplate=HOVER,
    )  # fmt: skip
    st.plotly_chart(_layout(fig, "R$ por passageiro", "R$ "), theme="streamlit")

# ---------- Gráfico de pontos ----------
pon = f[f["pontos_pp"].notna()].copy()
if not pon.empty:
    st.subheader("Pontos por passageiro")
    pon["pontos_txt"] = [f"{pts(int(p))} pts + {brl(t)}" for p, t in zip(pon["pontos_pp"], pon["taxas_pp"])]
    fig = go.Figure()
    for nome in cor_programa:  # ordem fixa: a cor não muda quando um programa some do filtro
        d = pon[pon["programa"] == nome]
        if d.empty:
            continue
        menor = d.loc[d.groupby("pesquisa")["pontos_pp"].idxmin()]
        fig.add_scatter(
            x=menor["pesquisa"], y=menor["pontos_pp"], mode="lines+markers", name=nome,
            line=dict(width=2, color=cor_programa[nome]), marker=dict(size=8, color=cor_programa[nome]),
            customdata=_hover(menor, "pontos_txt"), hovertemplate=HOVER,
        )  # fmt: skip
    st.plotly_chart(_layout(fig, "Pontos por passageiro (menor do dia)"), theme="streamlit")

# ---------- Menor preço por mês de viagem ----------
st.subheader("Menor preço já visto por mês de viagem")
linhas = []
for m, g in f.groupby("mes"):
    linha = {"Mês de viagem": m.strftime("%m/%Y")}
    gd, gp = g[g["preco_pp"].notna()], g[g["pontos_pp"].notna()]
    if not gd.empty:
        r = gd.loc[gd["preco_pp"].idxmin()]
        linha |= {
            "Menor em dinheiro/pax": brl(int(r["preco_pp"])),
            "Companhia": r["companhia"],
            "Ida": data_br(r["ida"]),
            "Pesquisado em": data_br(r["pesquisa"]),
        }
    if not gp.empty:
        r = gp.loc[gp["pontos_pp"].idxmin()]
        linha |= {
            "Menos pontos/pax": f"{pts(int(r['pontos_pp']))} + {brl(int(r['taxas_pp']))}",
            "Programa": r["programa"],
        }
    linhas.append(linha)
st.dataframe(pd.DataFrame(linhas).fillna("—"), hide_index=True)

# ---------- Tabela e exportação ----------
export = pd.DataFrame(
    {
        "Pesquisa": f["pesquisa"].map(data_br),
        "Rota": f["rota"],
        "Ida": f["ida"].map(data_br),
        "Volta": f["volta"].map(lambda d: data_br(d) if d else ""),
        "Companhia": f["companhia"],
        "Pagamento": f["programa"],
        "Passageiros": f["pax"],
        "Preço/pax (R$)": f["preco_pp"] / 100,
        "Pontos/pax": f["pontos_pp"].astype("Int64"),
        "Taxas/pax (R$)": f["taxas_pp"] / 100,
        "Bagagem": f["bagagem"].map({True: "sim", False: "não"}),
        "Link": f["link"],
        "Notas": f["notas"],
    }
)
with st.expander("Ver cotações filtradas"):
    st.dataframe(export, hide_index=True, column_config={"Link": st.column_config.LinkColumn()})
# ; e vírgula decimal abrem direto no Excel/LibreOffice em português
csv = export.to_csv(index=False, sep=";", decimal=",", float_format="%.2f").encode("utf-8-sig")
st.download_button("⬇️ Exportar CSV", csv, file_name=f"cotacoes_{rota.replace(' → ', '-')}.csv", mime="text/csv")
