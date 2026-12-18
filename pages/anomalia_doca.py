"""Ocorrências de doca (página do app Streamlit), no mesmo layout do painel do Power BI.

Lê a planilha anomalia_doca_b2c (fAvaria + fChamados), aplica a regra da OCORRÊNCIA FINAL (anomalia_doca.py,
conferida com o Power BI em dez/26) e mostra o indicador: área DOCA, sem CANCPICK, FALTA DE UC - RECOMPRA,
IMPROCEDENTE, RETIRADA DE AVARIA, VALIDAÇÃO e PENDÊNCIA DE UC (TROCA DE TURNO). Relê a planilha a cada 5 min.
Endereço: http://localhost:8501/anomalia_doca
"""
import html
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import menu  # noqa: E402  (só depende do streamlit: o menu sempre aparece, mesmo se o resto falhar)

try:
    import anomalia_doca as an  # noqa: E402
    import sheets_conexao as etl  # noqa: E402
except Exception as erro_import:
    menu.mostrar("ocorrencias")
    st.error(f"Esta página não pôde ser carregada: {erro_import}. As outras páginas continuam disponíveis no menu.")
    st.stop()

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


def tu_texto(s):
    # TU como texto, sem ".0" e sem espaços (mesma chave nas duas bases)
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)


@st.cache_data(ttl=INTERVALO, show_spinner="Lendo a base do ATS...")
def carregar_ats():
    # aba "etl" do ATS (somente leitura): TU e data de expedição de cada TU
    sh = etl.conectar(credencial()).open_by_key(etl.SHEET_ID)
    b = sh.worksheet("etl").get_all_values(value_render_option="UNFORMATTED_VALUE")
    # usa data_exp_2 (data em ISO, gravada como data real): a coluna data_exp é escrita como texto dd/mm/aaaa e o
    # Sheets em en_US troca dia e mês quando o dia é <= 12 (ex: 01/12 vira 12/jan), o que escondia os dias 1 a 11
    d = pd.DataFrame(b[1:], columns=b[0])[["TU", "data_exp_2"]]
    num_ = pd.to_numeric(d["data_exp_2"], errors="coerce")
    d["DATA_EXP"] = pd.to_datetime(num_, unit="D", origin="1899-12-30").fillna(
        pd.to_datetime(d["data_exp_2"].where(num_.isna()), format="%Y-%m-%d", errors="coerce"))
    d["TU"] = tu_texto(d["TU"])
    return d[~d["TU"].isin(["", "nan", "None", "0"])].drop(columns=["data_exp_2"])

ABA_UCS = "f_UCs"   # UCs expedidas (EWM), gravadas na planilha de ocorrências pelo app_ucs_expedidas


def sem_zeros(s):
    # UC como texto, sem ".0" e sem zeros à esquerda (a f_UCs traz 20 dígitos; as ocorrências não)
    return tu_texto(s).str.lstrip("0")


@st.cache_data(ttl=INTERVALO, show_spinner="Lendo as UCs expedidas...")
def carregar_ucs():
    # aba f_UCs da planilha de ocorrências (somente leitura). Devolve pares UC x TU distintos (texto)
    v = etl.conectar(credencial()).open_by_key(an.SHEET_ID).worksheet(ABA_UCS).get_all_values()
    u = pd.DataFrame(v[1:], columns=v[0])
    u["UC_S"], u["TU_S"] = sem_zeros(u["UC"]), sem_zeros(u["TU"])
    return u[(u["TU_S"] != "") & (u["UC_S"] != "")][["UC_S", "TU_S"]].drop_duplicates()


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
:root { --amarelo:#3fb860; --amarelo-esc:#2e9e4e; --cinza:#a3a3a3; --cinza-esc:#7d7d7d; --azul:#2f6fdb; --neutro:#8b97a6; --neutro-esc:#667386; --vermelho:#d40511; --verm-claro:#f0553d;
        --tinta:#1a1a1a; --tinta-2:#5f5f5f; --trilha:transparent; --fundo:#eceef1; --card:#ffffff; --verde:#1a9e3a; }
.stApp { background: #ffffff; }
header[data-testid="stHeader"], #MainMenu, footer { display: none; }
.block-container { padding: 1rem 1.2rem 2rem; max-width: 100%; }
.st-key-cabecalho { background: #ffffff; border: none; border-radius: 10px; padding: 14px 22px 10px; }
/* botões Gráfico / Tabela com o mesmo visual dos botões de navegação */
.st-key-modo_tu button, .st-key-modo_uc button { border-radius:8px; font-weight:700; padding:6px 18px; background:#fff; border:1px solid #c9c9c9; color:#1a1a1a; }
.st-key-modo_tu button:hover, .st-key-modo_uc button:hover { border-color:#d40511; color:#d40511; }
.st-key-modo_tu button[kind="segmented_controlActive"], .st-key-modo_uc button[kind="segmented_controlActive"],
.st-key-modo_tu button[aria-checked="true"], .st-key-modo_uc button[aria-checked="true"] { background:#d40511; border-color:#d40511; color:#fff; }
.st-key-modo_tu button[kind="segmented_controlActive"] *, .st-key-modo_uc button[kind="segmented_controlActive"] *,
.st-key-modo_tu button[aria-checked="true"] *, .st-key-modo_uc button[aria-checked="true"] * { color:#fff; }
.st-key-modo_tu [data-baseweb="button-group"], .st-key-modo_uc [data-baseweb="button-group"] { gap:8px; }
.st-key-cabecalho label,.st-key-cabecalho label p { color: var(--tinta) !important; font-weight: 600; font-size: 15px; }
.titulo { display:flex; align-items:center; gap:14px; }
.titulo .icone { background: var(--vermelho); color:#fff; font-weight:900; font-size:30px; width:50px; height:50px;
                 border-radius:9px; display:flex; align-items:center; justify-content:center; }
.titulo h1 { margin:0; padding:0; font-size:clamp(18px, 1.55vw, 28px); white-space:nowrap; font-weight:900; color:var(--tinta); letter-spacing:.5px; line-height:1.1; }
.titulo .sub { font-size:13px; font-weight:700; color:var(--tinta-2); letter-spacing:.4px; }
.titulo .atual .rot { display:block; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:var(--tinta-2); font-weight:700; }
.titulo .atual .dt { display:block; font-size:22px; font-weight:800; font-variant-numeric:tabular-nums; color:var(--tinta); }
.titulo .atual { margin-left:auto; align-self:center; text-align:center; background:#f1f3f5; color:var(--tinta); font-size:12px;
                 font-weight:800; letter-spacing:.4px; border-radius:8px; padding:8px 20px; line-height:1.25; white-space:nowrap; }
.cards { display:grid; grid-template-columns: repeat(5, 1fr); gap:14px; margin:14px 0; }
.card { background:var(--card); border-radius:10px; padding:16px 18px; border:1px solid #e3e5e8; border-left:5px solid var(--amarelo);
        display:flex; flex-direction:column; min-height:150px;
        }
.card .rot { font-size:14px; font-weight:800; color:var(--tinta); letter-spacing:.6px; text-transform:uppercase; }
.card .val { font-size:48px; font-weight:900; color:var(--tinta); line-height:1.25; margin-top:6px; }
.card .val.verde { color: var(--verde); }
.card .val.azul { color: var(--azul); }
.card .val.cinza { color: #f2b705; }
.card .det { font-size:16px; font-weight:700; color:var(--tinta-2); margin-top:auto; padding-top:6px; }
.card .det .pd { font-size:30px; font-weight:900; color:var(--tinta); margin-right:4px; }
.painel { background:var(--card); border-radius:10px; padding:18px 22px;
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
.coluna .n { font-size:17px; font-weight:800; color:var(--tinta); margin-bottom:3px; }
.coluna .b { width:78%; border-radius:4px 4px 0 0; background:linear-gradient(180deg,var(--verm-claro),var(--vermelho)); }
.dias { display:flex; gap:8px; overflow:hidden; }
.dias span { flex:1 0 34px; max-width:56px; text-align:center; font-size:14px; font-weight:700; color:var(--tinta); }
.linha { display:grid; grid-template-columns: 190px 1fr 70px 80px; align-items:center; gap:10px; margin:9px 0; }
.linha .nome { font-size:14px; font-weight:800; color:var(--tinta); white-space:nowrap; overflow:hidden;
               text-overflow:ellipsis; }
.linha .trilha { background:var(--trilha); height:12px; border-radius:6px; overflow:hidden; }
.linha .barra { height:100%; border-radius:6px; background:linear-gradient(90deg,var(--vermelho),var(--verm-claro)); }
.linha .barra.am { background:linear-gradient(90deg,var(--vermelho),var(--verm-claro)); }
.linha.ats .barra { background:linear-gradient(90deg,var(--vermelho),var(--verm-claro)); }
.linha .q { font-size:19px; font-weight:900; color:var(--tinta); text-align:right; }
.linha .p { font-size:19px; font-weight:800; color:var(--tinta); text-align:right; }
.bloco { border-radius:10px; padding:14px 18px; margin-bottom:12px; border:1px solid #e3e5e8; border-left:5px solid; }
.bloco.auto { background:var(--card); border-left-color:var(--azul); }
.bloco.man { background:var(--card); border-left-color:#f2b705; }
.bloco .t { font-size:14px; font-weight:800; letter-spacing:.6px; color:var(--tinta); }
.bloco .v { display:flex; justify-content:space-between; align-items:baseline; }
.bloco .v b { font-size:42px; font-weight:900; color:var(--tinta); }
.bloco .v span { font-size:32px; font-weight:900; color:var(--tinta); }
.bloco .trilha { background:var(--trilha); height:9px; border-radius:5px; margin:8px 0 4px; overflow:hidden; }
.bloco .trilha div { height:100%; border-radius:5px; }
.bloco .d { font-size:13px; color:var(--tinta-2); }
.rodape { font-size:12px; color:var(--tinta-2); margin-top:10px; }
.rolagem { overflow-x:auto; }
@media (max-width: 1300px) { .cards { grid-template-columns: repeat(3, 1fr); } }
@media (max-width: 900px) {
  .cards { grid-template-columns: repeat(2, 1fr); }
  .card .val { font-size:36px; }
  .titulo { flex-wrap:wrap; }
  .titulo h1 { white-space:normal; }
  .titulo .atual { margin-left:0; }
  .painel { padding:14px 12px; }
  .block-container { padding: .6rem .6rem 2rem; }
}
@media (max-width: 520px) { .cards { grid-template-columns: 1fr; } }
</style>
""", unsafe_allow_html=True)

try:
    dados, lido_em = carregar()
except Exception as erro:
    menu.mostrar("ocorrencias")   # mantém a navegação para as outras páginas
    st.error(f"Não foi possível ler a planilha de ocorrências: {erro}")
    st.stop()

# navegação entre as páginas (o menu lateral do Streamlit fica escondido)
menu.mostrar("ocorrencias", lido_em)

# ===== Cabeçalho verde com os filtros =====
meses_disp = sorted(dados["DATA"].dt.to_period("M").unique())
with st.container(key="cabecalho"):
    c0, c1, c4, c6 = st.columns([3.2, 1, 1.3, 1.1], vertical_alignment="center")
    c0.markdown('<div class="titulo"><div class="icone">!</div><div><h1>ONE PAGE OCORRENCIAS EM DOCA</h1></div>'
                '</div>', unsafe_allow_html=True)
    rotulos_mes = [f"{MESES[p.month - 1]}/{p.year}" for p in meses_disp]
    mes_idx = c1.selectbox("Mês", range(len(meses_disp)), index=len(meses_disp) - 1,
                           format_func=lambda i: rotulos_mes[i])
    mes = meses_disp[mes_idx]
    no_mes = dados[dados["DATA"].dt.to_period("M") == mes]
    data_sel = "Todos"   # filtro de data removido
    turno_sel = "Todos"   # filtro de turno removido
    status_sel = c4.selectbox("Status", ["Todos"] + sorted(no_mes["SITUAÇÃO"].unique()))
    with c6:
        st.markdown('<p style="font-weight:600;font-size:15px;margin:0 0 2px;color:#1a1a1a">Categoria</p>',
                    unsafe_allow_html=True)
        cat_av = st.checkbox("Avaria")
        cat_op = st.checkbox("Operações")

v = no_mes
if data_sel != "Todos":
    v = v[v["DATA"].dt.date == data_sel]
for col, sel in [("TURNO", turno_sel), ("SITUAÇÃO", status_sel)]:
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
    ("Automação", num(auto), "azul", f"{pct(auto / total)} do total de ocorrências"),
    ("Manual", num(manual), "cinza", f"{pct(manual / total)} do total de ocorrências"),
    ("% de atendimento", pct(no_prazo / total), "verde", f"{num(no_prazo)} ocorrências dentro do prazo"),
    ("Tempo médio", hms(tempo_medio), "verde", f'Tempo médio de tratativa<br>Meta: até {PRAZO["Avaria"] // 60}h avaria · {PRAZO["Chamados"] // 60}h operações'),
]
BORDA = {"Total de ocorrências": "var(--vermelho)", "Automação": "var(--azul)", "Manual": "#f2b705",
         "% de atendimento": "var(--verde)", "Tempo médio": "var(--cinza-esc)"}
PCT_KPI = {"Total de ocorrências": pct(1), "Automação": pct(auto / total), "Manual": pct(manual / total)}
linhas_kpi = "".join(
    f'<tr><td style="border-left:5px solid {BORDA[r]}"><b>{r}</b>'
    + (f'<div class="d">{d}</div>' if r == "Tempo médio" else "")
    + f'</td><td class="v">{val}</td><td class="v">{PCT_KPI.get(r, "")}</td></tr>' for r, val, c, d in cartoes)
# ===== Marcador do dia atual (faixa leve, linha tracejada e rótulo "HOJE"), igual ao One Page Expedição =====
HOJE = datetime.now(BRASILIA).date()


DIAS_SEM = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def rotulo_dia(d):
    # "16 ter" (dia e dia da semana abreviado)
    d = d.date() if hasattr(d, "date") else d
    return f'{d.day:02d} {DIAS_SEM[d.weekday()]}'


def rotulo_mes(datas):
    # mês abreviado, uma vez só, centralizado embaixo do gráfico (se houver mais de um mês, "dez · jan")
    meses = []
    for d in datas:
        m = MESES[d.month - 1].lower()
        if m not in meses:
            meses.append(m)
    return ('<div style="text-align:center;font-size:15px;font-weight:800;color:var(--tinta-2);margin-top:2px;'
            f'text-transform:uppercase;letter-spacing:.06em">{" · ".join(meses)}</div>')


def marca_hoje(dia):
    # devolve (estilo da coluna, html do marcador, estilo do número no alto); vazios quando não é o dia atual
    dia = dia.date() if hasattr(dia, "date") else dia
    if dia != HOJE:
        return "", "", ""
    # "HOJE" no topo e linha tracejada curta até logo acima do número da coluna (sem cruzar texto nem barra)
    tag = ('<div style="flex:1;display:flex;flex-direction:column;align-items:center;min-height:0;width:100%">'
           '<div style="font-size:11px;font-weight:800;letter-spacing:.06em;color:#667386">HOJE</div>'
           '<div style="flex:1;border-left:2px dashed #9aa0a6;margin:3px 0 4px"></div></div>')
    return "", tag, ""

# ===== Ocorrências por data =====
esq = st   # painel na largura toda (o Automação x Manual já aparece nos KPIs do topo)
por_dia = v.groupby("DATA").size()
maximo = por_dia.max()
n_d = len(por_dia)
# colunas distribuídas por toda a largura do painel (mesmo critério do gráfico de TUs)
colunas = "".join(
    f'<div class="coluna" style="max-width:none;{h[0]}">{h[1]}<div class="n" style="{h[2]}">{n}</div>'
    f'<div class="b" style="height:{max(n / maximo * 85, 1.5):.1f}%;position:relative;z-index:1"></div></div>'
    for d, n in por_dia.items() for h in [marca_hoje(d)])
dias = "".join(f'<span style="max-width:none;{"font-weight:900;" if marca_hoje(d)[1] else ""}">{rotulo_dia(d)}</span>'
               for d in por_dia.index)
esq.markdown(f"""<style>.kpi-grid {{ display:grid; grid-template-columns:3.2fr 1fr; gap:16px; align-items:stretch; margin-top:14px; }}
.kpi-grid .painel {{ min-height:0; }}
.tab-kpi {{ width:100%; border-collapse:collapse; font-size:14px; color:#fff; background:#111; border:1px solid #3a3a3a; }}
.tab-kpi td, .tab-kpi th {{ padding:6px 12px; border:1px solid #3a3a3a; text-align:left; color:#fff; line-height:1.25; }}
.tab-kpi th {{ background:#000; font-weight:900; }}
.tab-kpi td.v {{ text-align:right; font-size:20px; font-weight:900; white-space:nowrap; }}
.tab-kpi td.d {{ font-size:12px; color:#cfcfcf; }}
@media (max-width: 900px) {{ .kpi-grid {{ grid-template-columns:1fr; }} }}</style>
<div class="kpi-grid"><div class="painel"><div class="cab"><div><h3>Ocorrências por data</h3>
</div></div>
<div class="rolagem"><div style="min-width:{n_d * 44}px"><div class="colunas" style="display:grid;grid-template-columns:repeat({n_d},1fr);gap:0;overflow:visible">{colunas}</div>
<div class="dias" style="display:grid;grid-template-columns:repeat({n_d},1fr);gap:0">{dias}</div>{rotulo_mes(por_dia.index)}</div></div></div>
<div class="painel"><div class="cab"><div><h3>Resumo</h3></div></div><div class="rolagem"><table class="tab-kpi"><tr><th>Indicador</th><th>Valor</th><th>%</th></tr>{linhas_kpi}</table></div></div></div>""", unsafe_allow_html=True)

st.write("")

# ===== Ocorrências por tipo | por turno =====
esq2, dir2 = st.columns([1.35, 1], gap="medium")


def barras_em_pe(serie):
    # colunas em pé, mesmo visual do "Ocorrências por data": total e % no alto, nome da categoria embaixo
    m = serie.max()
    k = len(serie)
    cols = "".join(
        f'<div class="coluna" style="max-width:none"><div class="n">{num(n)}'
        f'<div style="font-size:17px;font-weight:900;color:var(--tinta);line-height:1.1">{pct(n / total)}</div></div>'
        f'<div class="b" style="height:{max(n / m * 86, 1.5):.1f}%;max-width:70px"></div></div>'
        for n in serie.values)
    nomes = "".join(
        f'<span title="{html.escape(str(nm))}" style="text-align:center;font-size:14px;font-weight:800;line-height:1.15;'
        f'color:var(--tinta);padding:6px 3px 0;overflow-wrap:anywhere">{html.escape(str(nm))}</span>'
        for nm in serie.index)
    return (f'<div class="rolagem"><div style="min-width:{k * 78}px"><div class="colunas" style="display:grid;grid-template-columns:repeat({k},1fr);gap:0;overflow:visible;height:210px">{cols}</div>'
            f'<div style="display:grid;grid-template-columns:repeat({k},1fr)">{nomes}</div></div></div>')


tipos = v["OCORRÊNCIA FINAL"].value_counts()
esq2.markdown(f"""<div class="painel"><div class="cab"><div><h3>Ocorrências por tipo</h3></div></div>
{barras_em_pe(tipos)}</div>""", unsafe_allow_html=True)

turnos = v["TURNO"].replace("", "Sem turno").value_counts()
# ordem cronológica dos turnos (T1, T2, T3) e "Sem turno" por último
turnos = turnos.reindex(sorted(turnos.index, key=lambda x: (x == "Sem turno", x)))
dir2.markdown(f"""<div class="painel"><div class="cab"><div><h3>Ocorrências por turno</h3></div></div>
{barras_em_pe(turnos)}</div>""", unsafe_allow_html=True)

def montar_grafico(por_dia, nome):
    # colunas empilhadas por dia (verde = sem ocorrência, vermelho = com ocorrência) + linha da variação %
    # por_dia: índice = data; colunas "size" (expedidas) e "sum" (com ocorrência)
    if not len(por_dia):
        return ""
    n_g = len(por_dia)
    max_tu = int(por_dia["size"].max())
    pcts = [float(r["sum"]) / float(r["size"]) for _, r in por_dia.iterrows()]
    pmax = max(pcts) or 1
    ALT = 380
    # rótulo de dados dentro de cada parte da coluna (só quando a parte tem altura para o texto)
    ROTULO = "display:flex;align-items:center;justify-content:center;color:#fff;font-size:14px;font-weight:800"
    rot = lambda valor, maximo, alt: int(valor) if valor / maximo * 0.60 * alt >= 18 else ""
    cols_tu = "".join(
        f'<div class="coluna" style="max-width:none;{h[0]}">{h[1]}<div class="n" style="{h[2]}">{int(r["size"])}</div>'
        f'<div class="b" style="height:{max(r["size"] / max_tu * 60, 1.5):.1f}%;display:flex;flex-direction:column;position:relative;z-index:1;'
        f'overflow:hidden;background:none">'
        f'<div style="flex:{int(r["sum"])};background:linear-gradient(180deg,var(--verm-claro),var(--vermelho));{ROTULO}">{rot(r["sum"], max_tu, ALT)}</div>'
        f'<div style="flex:{int(r["size"] - r["sum"])};background:#6dbb84;{ROTULO}color:#0b0b0b">{rot(r["size"] - r["sum"], max_tu, ALT)}</div></div></div>'
        for dia_g, r in por_dia.iterrows() for h in [marca_hoje(dia_g)])
    ys = [6 + (1 - p / pmax) * 20 for p in pcts]            # % da altura do gráfico (faixa de cima)
    linha_svg = (f'<svg viewBox="0 0 {n_g} 100" preserveAspectRatio="none" style="position:absolute;left:0;top:0;'
                 f'width:100%;height:{ALT}px;pointer-events:none"><polyline fill="none" stroke="#a9a9a9" stroke-width="3" '
                 f'vector-effect="non-scaling-stroke" stroke-linejoin="round" points="'
                 + " ".join(f"{i + .5:.2f},{y:.2f}" for i, y in enumerate(ys)) + '"/></svg>')
    etiquetas = "".join(
        f'<div style="position:absolute;left:{(i + .5) / n_g:.2%};top:{y:.1f}%;transform:translate(-50%,-50%);'
        f'background:#7d7d7d;color:#fff;font-size:13px;font-weight:800;border-radius:5px;padding:2px 6px;'
        f'white-space:nowrap">{pct(p)}</div>' for i, (p, y) in enumerate(zip(pcts, ys)))
    dias_tu = "".join(f'<span style="max-width:none;text-align:center;font-size:14px;font-weight:700;'
                      f'color:var(--tinta);{"font-weight:900;" if marca_hoje(d)[1] else ""}">{rotulo_dia(d)}</span>' for d in por_dia.index)
    quad = ('<span><i style="display:inline-block;width:14px;height:14px;border-radius:3px;background:{c};'
            'vertical-align:-2px;margin-right:7px"></i>{t}</span>')
    leg_tu = ('<div style="display:flex;gap:22px;margin-top:12px;font-size:15px;font-weight:800;color:var(--tinta)">'
              + quad.format(c="#6dbb84", t=f"{nome} expedidas (sem ocorrência)")
              + quad.format(c="var(--vermelho)", t=f"{nome} com ocorrência")
              + '<span><i style="display:inline-block;width:20px;height:0;border-top:3px solid #a9a9a9;'
                'vertical-align:3px;margin-right:7px"></i>Variação % com ocorrência</span></div>')
    return (f'<div class="rolagem"><div style="min-width:{n_g * 52}px"><div style="position:relative;margin-top:14px"><div class="colunas" style="display:grid;'
               f'grid-template-columns:repeat({n_g},1fr);gap:0;height:{ALT}px;padding-top:0;overflow:visible">{cols_tu}</div>'
               f'{linha_svg}{etiquetas}</div>'
               f'<div style="display:grid;grid-template-columns:repeat({n_g},1fr)">{dias_tu}</div>{rotulo_mes(por_dia.index)}</div></div>{leg_tu}')


# ===== ONE PAGE OCORRENCIAS (TUs do ATS com anomalia, antes dos registros) =====
try:
    ats = carregar_ats()
    ats = ats[ats["DATA_EXP"].dt.to_period("M") == mes]
    if data_sel != "Todos":
        ats = ats[ats["DATA_EXP"].dt.date == data_sel]
    tus_oc = set(tu_texto(v["TU"]))
    ats = ats.assign(DIA=ats["DATA_EXP"].dt.date, COM=ats["TU"].isin(tus_oc))
    por_dia_ats = ats.drop_duplicates(["DIA", "TU"]).groupby("DIA")["COM"].agg(["sum", "size"])
    tus_mes = set(ats["TU"])
    com_mes = len(tus_mes & tus_oc)

    # gráfico por dia, mesmo visual do "Ocorrências por data": altura da coluna = TUs expedidas (verde);
    # parte vermelha (no topo) = TUs com ocorrência; linha cinza = variação da % de TUs com ocorrência
    # botão acima do painel: alterna entre o gráfico e a tabela
    modo_tu = st.segmented_control("Visualização das TUs", ["Gráfico", "Tabela"], default="Gráfico",
                                   key="modo_tu", label_visibility="collapsed")
    if modo_tu == "Tabela":
        lin_tu = "".join(
            f'<tr><td>{d:%d/%m/%Y}</td><td>{num(r["size"])}</td><td>{num(r["sum"])}</td><td>{pct(r["sum"] / r["size"])}</td></tr>'
            for d, r in por_dia_ats.iterrows())
        tot_t, com_t = int(por_dia_ats["size"].sum()), int(por_dia_ats["sum"].sum())
        lin_tu += (f'<tr class="tot"><td>Total</td><td>{num(tot_t)}</td><td>{num(com_t)}</td>'
                   f'<td>{pct(com_t / tot_t) if tot_t else "-"}</td></tr>')
        grafico = (f'<div class="rolagem"><table class="tab-uc"><tr><th>Data EXP</th><th>TUs expedidas</th>'
                   f'<th>Com ocorrência</th><th>%</th></tr>{lin_tu}</table></div>')
    else:
        grafico = montar_grafico(por_dia_ats, "TUs")
    p_mes = com_mes / len(tus_mes) if tus_mes else 0
    # painel do gráfico e KPIs lado a lado, na mesma altura (grid com os dois esticados)
    st.markdown(f"""<style>
.ats-grid {{ display:grid; grid-template-columns: 3.2fr 1fr; gap:16px; margin-top:14px; align-items:stretch; }}
.ats-grid .painel {{ min-height:0; }}
.kpis-ats {{ display:grid; grid-auto-rows:1fr; gap:14px; align-self:start; }}
.kpis-ats .card {{ min-height:0; }}
.tab-uc {{ width:auto; border-collapse:collapse; font-size:15px; color:#fff; background:#111; border:1px solid #3a3a3a; }}
.tab-uc th {{ text-align:right; padding:4px 14px; font-size:15px; font-weight:900; color:#fff; background:#000; border:1px solid #3a3a3a; }}
.tab-uc td {{ text-align:right; padding:3px 14px; color:#fff; line-height:1.25; border:1px solid #3a3a3a; font-variant-numeric:tabular-nums; }}
.tab-uc th:first-child, .tab-uc td:first-child {{ text-align:left; }}
.tab-uc tr.tot td {{ font-weight:900; background:#000; }}
@media (max-width: 900px) {{ .ats-grid {{ grid-template-columns: 1fr; }} }}</style>
<div class="ats-grid">
<div class="painel"><div class="cab"><div><h3>QTD Tus expedidas vs com Ocorrencias</h3></div></div>{grafico}</div>
<div class="painel"><div class="cab"><div><h3>TUs expedidas x Com ocorrência</h3></div></div>
<div class="kpis-ats" style="padding-top:14px">
<div class="card" style="border-left-color:#6dbb84"><div class="rot">TUs expedidas</div><div class="val">{num(len(tus_mes))}</div>
<div class="det">Total do ATS no período</div></div>
<div class="card" style="border-left-color:var(--vermelho)"><div class="rot">TUs com ocorrência</div><div class="val">{num(com_mes)}</div>
<div class="det"><span class="pd">{pct(p_mes)}</span> das TUs expedidas</div></div></div></div></div>""", unsafe_allow_html=True)
    # ===== UCs expedidas vs com ocorrência (tabela por data de expedição) =====
    try:
        ucs = carregar_ucs()
        base_uc = ucs.merge(ats[["TU", "DIA"]].drop_duplicates("TU"), left_on="TU_S", right_on="TU")
        base_uc = base_uc.sort_values("DIA").drop_duplicates("UC_S")      # cada UC conta uma vez, no 1º dia
        # ocorrências de qualquer data (a da UC pode cair no mês anterior à expedição), com os demais filtros
        v_uc = dados
        for col_f, sel_f in [("TURNO", turno_sel), ("SITUAÇÃO", status_sel)]:
            if sel_f != "Todos":
                v_uc = v_uc[v_uc[col_f] == sel_f]
        if cats:
            v_uc = v_uc[v_uc["CATEGORIA"].isin(cats)]
        base_uc["COM"] = base_uc["UC_S"].isin(set(sem_zeros(v_uc["UC"])))
        uc_dia = base_uc.groupby("DIA")["COM"].agg(["size", "sum"])
        linhas_uc = "".join(
            f'<tr><td>{d:%d/%m/%Y}</td><td>{num(r["size"])}</td><td>{num(r["sum"])}</td><td>{pct(r["sum"] / r["size"])}</td></tr>'
            for d, r in uc_dia.iterrows())
        tot_uc, com_uc = len(base_uc), int(base_uc["COM"].sum())
        linhas_uc += (f'<tr class="tot"><td>Total</td><td>{num(tot_uc)}</td><td>{num(com_uc)}</td>'
                      f'<td>{pct(com_uc / tot_uc) if tot_uc else "-"}</td></tr>')
        # botão acima do painel: alterna entre o gráfico (igual ao das TUs) e a tabela
        modo_uc = st.segmented_control("Visualização das UCs", ["Gráfico", "Tabela"], default="Gráfico",
                                       key="modo_uc", label_visibility="collapsed")
        if modo_uc == "Tabela":
            conteudo_uc = (f'<div class="rolagem"><table class="tab-uc"><tr><th>Data EXP</th><th>UCs expedidas</th>'
                           f'<th>Com ocorrência</th><th>%</th></tr>{linhas_uc}</table></div>')
        else:
            conteudo_uc = montar_grafico(uc_dia, "UCs")
        st.markdown(f"""<style>
.tab-uc {{ width:auto; border-collapse:collapse; font-size:15px; color:#fff; background:#111; border:1px solid #3a3a3a; }}
.tab-uc th {{ text-align:right; padding:4px 14px; font-size:15px; font-weight:900; color:#fff; background:#000; border:1px solid #3a3a3a; }}
.tab-uc td {{ text-align:right; padding:3px 14px; color:#fff; line-height:1.25; border:1px solid #3a3a3a; font-variant-numeric:tabular-nums; }}
.tab-uc th:first-child, .tab-uc td:first-child {{ text-align:left; }}
.tab-uc tr.tot td {{ font-weight:900; background:#000; }}</style>
<div class="ats-grid">
<div class="painel"><div class="cab"><div><h3>UCs expedidas vs com Ocorrência</h3></div></div>
{conteudo_uc}</div>
<div class="painel"><div class="cab"><div><h3>UCs expedidas x Com ocorrência</h3></div></div>
<div class="kpis-ats" style="padding-top:14px">
<div class="card" style="border-left-color:#6dbb84"><div class="rot">UCs expedidas</div><div class="val">{num(tot_uc)}</div>
<div class="det">Total do ATS no período</div></div>
<div class="card" style="border-left-color:var(--vermelho)"><div class="rot">UCs com ocorrência</div><div class="val">{num(com_uc)}</div>
<div class="det"><span class="pd">{pct(com_uc / tot_uc) if tot_uc else "-"}</span> das UCs expedidas</div></div></div></div></div>""",
                    unsafe_allow_html=True)
    except Exception as erro_uc:
        st.info(f"UCs expedidas indisponíveis: {erro_uc}")
except Exception as erro:
    st.warning(f"Base do ATS indisponível: {erro}")

# ===== Analítico (tabela preta, com o download sempre visível) =====
cols = ["DATA E HORA", "OCORRÊNCIA FINAL", "N° LOCAL", "TURNO", "CATEGORIA", "TIPO", "STATUS", "SITUAÇÃO",
        "UC", "TU", "LM", "QUANTIDADE", "TRANSPORTADORA", "COLABORADOR", "AUTOMAÇÃO"]
tab = v[cols].copy()
tab.insert(5, "TEMPO", v["TEMPO"].map(hms))
tab["DATA E HORA"] = tab["DATA E HORA"].dt.strftime("%d/%m/%Y %H:%M")
st.write("")
st.markdown(f'<div class="painel" style="min-height:0"><div class="cab"><div><h3>Analítico ({num(total)})</h3></div></div></div>',
            unsafe_allow_html=True)
st.download_button("Baixar analítico (CSV)", tab.to_csv(index=False, sep=";").encode("utf-8-sig"),
                   file_name=f"ocorrencias_doca_{mes}.csv", mime="text/csv")
cab_an = "".join(f"<th>{html.escape(c)}</th>" for c in tab.columns)
lin_an = "".join("<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in r) + "</tr>"
                 for r in tab.itertuples(index=False))
st.markdown(f"""<style>
.an-wrap {{ max-height:520px; overflow:auto; border:1px solid #3a3a3a; }}
.tab-an {{ border-collapse:collapse; font-size:13px; color:#fff; background:#111; width:max-content; min-width:100%; }}
.tab-an th {{ position:sticky; top:0; background:#000; color:#fff; font-weight:900; text-align:left; padding:5px 12px;
             border:1px solid #3a3a3a; white-space:nowrap; z-index:1; }}
.tab-an td {{ padding:3px 12px; color:#fff; border:1px solid #3a3a3a; white-space:nowrap; line-height:1.25; }}
</style><div class="an-wrap"><table class="tab-an"><tr>{cab_an}</tr>{lin_an}</table></div>""", unsafe_allow_html=True)
