"""Ocorrências de doca (página do app Streamlit), no mesmo layout do painel do Power BI.

Lê a planilha anomalia_doca_b2c (fAvaria + fChamados), aplica a regra da OCORRÊNCIA FINAL (anomalia_doca.py,
conferida com o Power BI em dez/26) e mostra o indicador: área DOCA, sem CANCPICK, FALTA DE UC - RECOMPRA,
IMPROCEDENTE, RETIRADA DE AVARIA, VALIDAÇÃO e PENDÊNCIA DE UC (TROCA DE TURNO). Relê a planilha a cada 5 min.
Endereço: http://localhost:8501/anomalia_doca
"""
import html
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import anomalia_doca as an  # noqa: E402
import menu  # noqa: E402
import sheets_conexao as etl  # noqa: E402

INTERVALO = 300  # segundos entre leituras da planilha (5 min)
BRASILIA = timezone(timedelta(hours=-3))
# prazo de atendimento por origem (minutos). Suposição: a regra do Power BI ainda não foi informada
PRAZO = {"Avaria": 120, "Chamados": 60}
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def credencial():
    try:
        return st.secrets["gcp_service_account"]
    except Exception:
        return None


@st.cache_data(ttl=INTERVALO, show_spinner="Lendo a planilha de ocorrências...")
def carregar():
    v = an.visao(an.carregar(etl.conectar(credencial())))
    v["SEMANA"] = "W" + v["DATA"].dt.isocalendar().week.astype(str).str.zfill(2)
    v["CATEGORIA"] = v["ORIGEM"].map({"Avaria": "Avaria", "Chamados": "Operações"})
    v["NO PRAZO"] = [pd.notna(t) and t <= pd.Timedelta(minutes=PRAZO[o]) for t, o in zip(v["TEMPO"], v["ORIGEM"])]
    return v, datetime.now(BRASILIA)


def num(n):
    return f"{int(n):,}".replace(",", ".")


def pct(x, casas=1):
    return f"{x:.{casas}%}".replace(".", ",")


def hms(td):
    if pd.isna(td):
        return "-"
    s = int(td.total_seconds())
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


st.set_page_config(page_title="Ocorrências de doca", layout="wide", initial_sidebar_state="collapsed")

# ===== Estilo (tema claro fixo, como o painel do Power BI) =====
st.markdown("""
<style>
:root { --amarelo:#3fb860; --amarelo-esc:#2e9e4e; --cinza:#a3a3a3; --cinza-esc:#7d7d7d; --vermelho:#d40511; --verm-claro:#f0553d;
        --tinta:#1a1a1a; --tinta-2:#5f5f5f; --trilha:#e6e6e6; --fundo:#eceef1; --card:#ffffff; --verde:#1a9e3a; }
.stApp { background: var(--fundo); }
header[data-testid="stHeader"], #MainMenu, footer { display: none; }
.block-container { padding: 1rem 1.2rem 2rem; max-width: 100%; }
.st-key-cabecalho { background: var(--amarelo); border-radius: 10px; padding: 14px 22px 10px;
                    border-bottom: 5px solid var(--vermelho); }
.st-key-cabecalho label, .st-key-cabecalho label p { color: var(--tinta) !important; font-weight: 600; font-size: 15px; }
.titulo { display:flex; align-items:center; gap:14px; }
.titulo .icone { background: var(--vermelho); color:#fff; font-weight:900; font-size:30px; width:50px; height:50px;
                 border-radius:9px; display:flex; align-items:center; justify-content:center; }
.titulo h1 { margin:0; padding:0; font-size:clamp(22px, 2.1vw, 34px); white-space:nowrap; font-weight:900; color:var(--tinta); letter-spacing:.5px; line-height:1.1; }
.titulo .sub { font-size:13px; font-weight:700; color:#0f4d22; letter-spacing:.4px; }
.titulo .atual { display:inline-block; margin-top:5px; background:var(--card); color:var(--tinta); font-size:12px;
                 font-weight:800; letter-spacing:.4px; border-radius:6px; padding:2px 9px; }
.cards { display:grid; grid-template-columns: repeat(5, 1fr); gap:14px; margin:14px 0; }
.card { background:var(--card); border-radius:10px; padding:16px 18px; border-left:5px solid var(--amarelo);
        box-shadow:0 1px 3px rgba(0,0,0,.06); }
.card .rot { font-size:14px; font-weight:800; color:var(--tinta); letter-spacing:.6px; text-transform:uppercase; }
.card .val { font-size:40px; font-weight:900; color:var(--tinta); line-height:1.25; margin-top:6px; }
.card .val.verde { color: var(--verde); }
.card .det { font-size:13px; color:var(--tinta-2); }
.painel { background:var(--card); border-radius:10px; padding:18px 22px; box-shadow:0 1px 3px rgba(0,0,0,.06);
          min-height:420px; }
.titulo { padding: 6px 0; }
.painel .cab { display:flex; justify-content:space-between; align-items:flex-start; }
.painel h3 { margin:0; padding:0; font-size:21px; font-weight:900; color:var(--tinta); }
.painel .desc { font-size:14px; color:var(--tinta-2); margin:2px 0 14px; }
.selo { background:#dcf3e2; color:#17692f; font-size:12px; font-weight:800; border-radius:12px; padding:3px 10px;
        white-space:nowrap; }
.colunas { display:flex; align-items:flex-end; gap:8px; height:230px; border-bottom:1px solid var(--trilha);
           padding-top:24px; overflow-x:auto; }
.coluna { flex:1 0 34px; max-width:56px; display:flex; flex-direction:column; align-items:center; justify-content:flex-end;
          height:100%; }
.coluna .n { font-size:13px; font-weight:800; color:var(--tinta); margin-bottom:3px; }
.coluna .b { width:78%; border-radius:4px 4px 0 0; background:linear-gradient(180deg,var(--cinza),var(--cinza-esc)); }
.dias { display:flex; gap:8px; overflow:hidden; }
.dias span { flex:1 0 34px; max-width:56px; text-align:center; font-size:12px; font-weight:700; color:var(--tinta); }
.linha { display:grid; grid-template-columns: 190px 1fr 58px 58px; align-items:center; gap:10px; margin:9px 0; }
.linha .nome { font-size:14px; font-weight:800; color:var(--tinta); white-space:nowrap; overflow:hidden;
               text-overflow:ellipsis; }
.linha .trilha { background:var(--trilha); height:12px; border-radius:6px; overflow:hidden; }
.linha .barra { height:100%; border-radius:6px; background:linear-gradient(90deg,var(--vermelho),var(--verm-claro)); }
.linha .barra.am { background:linear-gradient(90deg,var(--cinza),var(--cinza-esc)); }
.linha .q { font-size:15px; font-weight:900; color:var(--tinta); text-align:right; }
.linha .p { font-size:14px; color:var(--tinta-2); text-align:right; }
.bloco { border-radius:9px; padding:14px 18px; margin-bottom:12px; border-left:5px solid; }
.bloco.auto { background:#fff6f5; border-color:var(--vermelho); }
.bloco.man { background:#f4f4f4; border-color:var(--cinza-esc); }
.bloco .t { font-size:14px; font-weight:800; letter-spacing:.6px; color:var(--tinta); }
.bloco .v { display:flex; justify-content:space-between; align-items:baseline; }
.bloco .v b { font-size:34px; font-weight:900; color:var(--tinta); }
.bloco .v span { font-size:24px; font-weight:900; color:var(--tinta); }
.bloco .trilha { background:var(--trilha); height:9px; border-radius:5px; margin:8px 0 4px; overflow:hidden; }
.bloco .trilha div { height:100%; border-radius:5px; }
.bloco .d { font-size:13px; color:var(--tinta-2); }
.rodape { font-size:12px; color:var(--tinta-2); margin-top:10px; }
@media (max-width: 900px) { .cards { grid-template-columns: repeat(2, 1fr); } .linha { grid-template-columns: 120px 1fr 48px 52px; } }
</style>
""", unsafe_allow_html=True)

try:
    dados, lido_em = carregar()
except Exception as erro:
    st.error(f"Não foi possível ler a planilha de ocorrências: {erro}")
    st.stop()

# navegação entre as páginas (o menu lateral do Streamlit fica escondido)
menu.mostrar("ocorrencias")

# ===== Cabeçalho verde com os filtros =====
meses_disp = sorted(dados["DATA"].dt.to_period("M").unique())
with st.container(key="cabecalho"):
    c0, c1, c2, c3, c4, c5, c6 = st.columns([3.2, 1, 1.1, 1, 1.3, 1, 1.1], vertical_alignment="center")
    c0.markdown('<div class="titulo"><div class="icone">!</div><div><h1>OCORRÊNCIAS DE DOCA</h1>'
                '<div class="sub">GESTÃO OPERACIONAL · MONITORAMENTO DE OCORRÊNCIAS</div>'
                f'<div class="atual">ÚLTIMA ATUALIZAÇÃO: {lido_em:%d/%m/%Y %H:%M}</div></div></div>',
                unsafe_allow_html=True)
    rotulos_mes = [f"{MESES[p.month - 1]}/{p.year}" for p in meses_disp]
    mes_idx = c1.selectbox("Mês", range(len(meses_disp)), index=len(meses_disp) - 1,
                           format_func=lambda i: rotulos_mes[i])
    mes = meses_disp[mes_idx]
    no_mes = dados[dados["DATA"].dt.to_period("M") == mes]
    datas = sorted(no_mes["DATA"].dt.date.unique())
    data_sel = c2.selectbox("Data", ["Todos"] + datas,
                            format_func=lambda d: d if d == "Todos" else d.strftime("%d/%m/%Y"))
    turno_sel = c3.selectbox("Turno", ["Todos"] + sorted(t for t in no_mes["TURNO"].unique() if t))
    status_sel = c4.selectbox("Status", ["Todos"] + sorted(no_mes["SITUAÇÃO"].unique()))
    semana_sel = c5.selectbox("Week", ["Todos"] + sorted(no_mes["SEMANA"].unique()))
    with c6:
        st.markdown('<p style="font-weight:600;font-size:15px;margin:0 0 2px;color:#1a1a1a">Categoria</p>',
                    unsafe_allow_html=True)
        cat_av = st.checkbox("Avaria")
        cat_op = st.checkbox("Operações")

v = no_mes
if data_sel != "Todos":
    v = v[v["DATA"].dt.date == data_sel]
for col, sel in [("TURNO", turno_sel), ("SITUAÇÃO", status_sel), ("SEMANA", semana_sel)]:
    if sel != "Todos":
        v = v[v[col] == sel]
cats = [c for c, marcado in [("Avaria", cat_av), ("Operações", cat_op)] if marcado]
if cats:
    v = v[v["CATEGORIA"].isin(cats)]

if v.empty:
    st.info("Nenhuma ocorrência com esses filtros.")
    st.stop()

# ===== Cartões =====
total = len(v)
auto = int((v["AUTOMAÇÃO"].map(an.norm) == "SIM").sum())
manual = total - auto
no_prazo = int(v["NO PRAZO"].sum())
tempo_medio = v["TEMPO"].mean()
cartoes = [
    ("Total de ocorrências", num(total), "", "Registros no período selecionado"),
    ("Automação", num(auto), "", f"{pct(auto / total)} do total de ocorrências"),
    ("Manual", num(manual), "", f"{pct(manual / total)} do total de ocorrências"),
    ("% de atendimento", pct(no_prazo / total), "verde", f"{num(no_prazo)} ocorrências dentro do prazo"),
    ("Tempo médio", hms(tempo_medio), "verde", "Tempo médio de tratativa"),
]
st.markdown('<div class="cards">' + "".join(
    f'<div class="card"><div class="rot">{r}</div><div class="val {c}">{val}</div><div class="det">{d}</div></div>'
    for r, val, c, d in cartoes) + "</div>", unsafe_allow_html=True)

# ===== Ocorrências por data | Automação x Manual =====
esq, dir_ = st.columns([1.35, 1], gap="medium")
por_dia = v.groupby("DATA").size()
maximo = por_dia.max()
colunas = "".join(f'<div class="coluna"><div class="n">{n}</div><div class="b" style="height:{max(n / maximo * 85, 1.5):.1f}%"></div></div>'
                  for n in por_dia)
dias = "".join(f"<span>{d:%d/%m}</span>" for d in por_dia.index)
esq.markdown(f"""<div class="painel"><div class="cab"><div><h3>Ocorrências por data</h3>
<div class="desc">Evolução diária conforme o período selecionado</div></div><span class="selo">{len(por_dia)} DIAS</span></div>
<div class="colunas">{colunas}</div><div class="dias">{dias}</div></div>""", unsafe_allow_html=True)

dir_.markdown(f"""<div class="painel"><div class="cab"><div><h3>Automação x Manual</h3>
<div class="desc">Comparativo de origem das ocorrências</div></div><span class="selo">DISTRIBUIÇÃO</span></div>
<div class="bloco auto"><div class="t">AUTOMAÇÃO</div><div class="v"><b>{num(auto)}</b><span>{pct(auto / total)}</span></div>
<div class="trilha"><div style="width:{auto / total:.1%};background:var(--vermelho)"></div></div>
<div class="d">Participação nas ocorrências</div></div>
<div class="bloco man"><div class="t">MANUAL</div><div class="v"><b>{num(manual)}</b><span>{pct(manual / total)}</span></div>
<div class="trilha"><div style="width:{manual / total:.1%};background:var(--cinza-esc)"></div></div>
<div class="d">Participação nas ocorrências</div></div></div>""", unsafe_allow_html=True)

st.write("")

# ===== Ocorrências por tipo | por turno =====
esq2, dir2 = st.columns([1.35, 1], gap="medium")


def linhas(serie, classe=""):
    m = serie.max()
    return "".join(
        f'<div class="linha"><div class="nome" title="{html.escape(k)}">{html.escape(k)}</div>'
        f'<div class="trilha"><div class="barra {classe}" style="width:{n / m:.1%}"></div></div>'
        f'<div class="q">{num(n)}</div><div class="p">{pct(n / total)}</div></div>'
        for k, n in serie.items())


tipos = v["OCORRÊNCIA FINAL"].value_counts()
esq2.markdown(f"""<div class="painel"><div class="cab"><div><h3>Ocorrências por tipo</h3>
<div class="desc">Todas as categorias, ordenadas por quantidade</div></div><span class="selo">{len(tipos)} TIPOS</span></div>
{linhas(tipos)}</div>""", unsafe_allow_html=True)

turnos = v["TURNO"].replace("", "Sem turno").value_counts()
dir2.markdown(f"""<div class="painel"><div class="cab"><div><h3>Ocorrências por turno</h3>
<div class="desc">Participação de cada turno no total de ocorrências</div></div><span class="selo">DISTRIBUIÇÃO</span></div>
<div style="padding-top:28px">{linhas(turnos, "am")}</div></div>""", unsafe_allow_html=True)

st.markdown(f'<div class="rodape">Atualizado às {lido_em:%H:%M} (relê a planilha a cada {INTERVALO // 60} min) · '
            f'Prazo de atendimento considerado: até {PRAZO["Avaria"] // 60}h para avaria e até '
            f'{PRAZO["Chamados"] // 60}h para operações · Turno da avaria calculado pela hora do registro.</div>',
            unsafe_allow_html=True)

# ===== Registros =====
with st.expander(f"Registros ({num(total)})"):
    cols = ["DATA E HORA", "OCORRÊNCIA FINAL", "N° LOCAL", "TURNO", "CATEGORIA", "TIPO", "STATUS", "SITUAÇÃO",
            "UC", "TU", "LM", "QUANTIDADE", "COLABORADOR", "AUTOMAÇÃO"]
    tab = v[cols].copy()
    tab.insert(5, "TEMPO", v["TEMPO"].map(hms))
    st.dataframe(tab, width="stretch", hide_index=True,
                 column_config={"DATA E HORA": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm")})
    st.download_button("Baixar registros (CSV)", tab.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       file_name=f"ocorrencias_doca_{mes}.csv", mime="text/csv")
