"""Ruptura / Zerados (página do app Streamlit): pedidos do ATS expedidos x pedidos com "Entrega Zerada".

Cruza, pela TU, a aba "etl" do ATS (pedidos expedidos = soma de qtde_pedidos por TU, na data de expedição) com a
planilha f_ruptura (STATUS PEDIDO = "Entrega Zerada"). Cada pedido conta uma vez por TU, como o ATS conta.
Endereço: http://localhost:8501/ruptura_zerados
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import menu  # noqa: E402  (só depende do streamlit: o menu sempre aparece, mesmo se o resto falhar)

try:
    import sheets_conexao as etl  # noqa: E402
except Exception as erro_import:
    menu.mostrar("ruptura")
    st.error(f"Esta página não pôde ser carregada: {erro_import}. As outras páginas continuam disponíveis no menu.")
    st.stop()

INTERVALO = 300  # segundos entre leituras das planilhas (5 min)
BRASILIA = timezone(timedelta(hours=-3))
RUPTURA_ID = "1PIG33uI3HwPe9vjMJM__tfIqkbCukQHOZwsoIW_Yugk"   # planilha f_ruptura (1ª aba)
STATUS_ZERADO = "Entrega Zerada"
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
HOJE = datetime.now(BRASILIA).date()


def credencial():
    try:
        return st.secrets["gcp_service_account"]
    except Exception:
        return None


def texto(s):
    # número como texto, sem ".0" e sem espaços (mesma chave nas duas bases)
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)


@st.cache_data(ttl=INTERVALO, show_spinner="Lendo o ATS e a base de rupturas...")
def carregar():
    gc = etl.conectar(credencial())
    # ATS: aba "etl". Usa data_exp_2 (ISO), porque a data_exp é gravada como texto dd/mm e o Sheets em en_US troca dia e mês
    b = gc.open_by_key(etl.SHEET_ID).worksheet("etl").get_all_values(value_render_option="UNFORMATTED_VALUE")
    a = pd.DataFrame(b[1:], columns=b[0])[["TU", "data_exp_2", "qtde_pedidos"]]
    n = pd.to_numeric(a["data_exp_2"], errors="coerce")
    a["DIA"] = pd.to_datetime(n, unit="D", origin="1899-12-30").fillna(
        pd.to_datetime(a["data_exp_2"].where(n.isna()), format="%Y-%m-%d", errors="coerce"))
    a["TU"] = texto(a["TU"])
    a["QP"] = pd.to_numeric(a["qtde_pedidos"], errors="coerce").fillna(0)
    a = a[~a["TU"].isin(["", "nan", "None", "0"]) & a["DIA"].notna()][["TU", "DIA", "QP"]]

    # Ruptura: 1ª aba da f_ruptura (cabeçalho tem colunas repetidas, então pega só as três que importam pelo nome)
    v = gc.open_by_key(RUPTURA_ID).worksheets()[0].get_all_values(value_render_option="UNFORMATTED_VALUE")
    cab = [str(h).strip() for h in v[0]]
    idx = {nome: cab.index(nome) for nome in ["Pedido", "TU", "STATUS PEDIDO"]}
    r = pd.DataFrame({k: [row[i] if len(row) > i else "" for row in v[1:]] for k, i in idx.items()})
    r["PEDIDO"], r["TU"], r["STATUS"] = texto(r["Pedido"]), texto(r["TU"]), r["STATUS PEDIDO"].astype(str).str.strip()
    r = r[~r["PEDIDO"].isin(["", "nan", "None", "0"])][["PEDIDO", "TU", "STATUS"]]
    return a, r, datetime.now(BRASILIA)


def num(n):
    return f"{int(n):,}".replace(",", ".")


def pct(x, casas=1):
    return f"{x:.{casas}%}".replace(".", ",")


st.set_page_config(page_title="Ruptura / Zerados", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
:root { --vermelho:#d40511; --verm-claro:#f0553d; --tinta:#1a1a1a; --tinta-2:#5f5f5f; --card:#ffffff; --verde:#1a9e3a; }
.stApp { background:#ffffff; }
header[data-testid="stHeader"], #MainMenu, footer { display:none; }
.block-container { padding:1rem 1.2rem 2rem; max-width:100%; }
.st-key-cabecalho { background:#fff; border:none; border-radius:10px; padding:14px 22px 10px; }
.st-key-cabecalho label, .st-key-cabecalho label p { color:var(--tinta) !important; font-weight:600; font-size:15px; }
.titulo { display:flex; align-items:center; gap:14px; padding:6px 0; }
.titulo .icone { background:var(--vermelho); color:#fff; font-weight:900; font-size:30px; width:50px; height:50px;
                 border-radius:9px; display:flex; align-items:center; justify-content:center; }
.titulo h1 { margin:0; padding:0; font-size:clamp(18px,1.55vw,28px); white-space:nowrap; font-weight:900; color:var(--tinta); letter-spacing:.5px; line-height:1.1; }
.titulo .sub { font-size:13px; font-weight:700; color:var(--tinta-2); letter-spacing:.4px; }
.titulo .atual { margin-left:auto; align-self:center; text-align:center; background:#f1f3f5; border-radius:8px; padding:8px 20px; line-height:1.25; white-space:nowrap; }
.titulo .atual .rot { display:block; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:var(--tinta-2); font-weight:700; }
.titulo .atual .dt { display:block; font-size:22px; font-weight:800; font-variant-numeric:tabular-nums; color:var(--tinta); }
.cards { display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin:14px 0; }
.card { background:var(--card); border-radius:10px; padding:16px 18px; border:1px solid #e3e5e8; border-left:5px solid #6dbb84;
        display:flex; flex-direction:column; min-height:150px; }
.card .rot { font-size:14px; font-weight:800; color:var(--tinta); letter-spacing:.6px; text-transform:uppercase; }
.card .val { font-size:48px; font-weight:900; color:var(--tinta); line-height:1.25; margin-top:6px; }
.card .det { font-size:16px; font-weight:700; color:var(--tinta-2); margin-top:auto; padding-top:6px; }
.painel { background:var(--card); border-radius:10px; padding:18px 22px; margin-top:14px; }
.painel h3 { margin:0; padding:0; font-size:21px; font-weight:900; color:var(--tinta); }
.painel .desc { font-size:14px; color:var(--tinta-2); margin:2px 0 14px; }
.colunas { display:grid; align-items:end; gap:0; height:260px; padding-top:0; }
.coluna { display:flex; flex-direction:column; align-items:center; justify-content:flex-end; height:100%; }
.coluna .n { font-size:17px; font-weight:800; color:var(--tinta); margin-bottom:3px; text-align:center; line-height:1.1; }
.coluna .b { width:78%; max-width:70px; border-radius:4px 4px 0 0; background:linear-gradient(180deg,var(--verm-claro),var(--vermelho)); }
.dias { display:grid; }
.dias span { text-align:center; font-size:14px; font-weight:700; color:var(--tinta); }
.rolagem { overflow-x:auto; }
.tab-uc { width:auto; border-collapse:collapse; font-size:15px; color:#fff; background:#111; border:1px solid #3a3a3a; }
.tab-uc th { text-align:right; padding:4px 14px; font-size:15px; font-weight:900; color:#fff; background:#000; border:1px solid #3a3a3a; }
.tab-uc td { text-align:right; padding:3px 14px; color:#fff; line-height:1.25; border:1px solid #3a3a3a; font-variant-numeric:tabular-nums; }
.tab-uc th:first-child, .tab-uc td:first-child { text-align:left; }
.tab-uc tr.tot td { font-weight:900; background:#000; }
@media (max-width:1300px) { .cards { grid-template-columns:repeat(2,1fr); } }
@media (max-width:900px) {
  .card .val { font-size:36px; } .titulo { flex-wrap:wrap; } .titulo h1 { white-space:normal; } .titulo .atual { margin-left:0; }
  .painel { padding:14px 12px; } .block-container { padding:.6rem .6rem 2rem; }
}
@media (max-width:520px) { .cards { grid-template-columns:1fr; } }
</style>
""", unsafe_allow_html=True)

try:
    ats, rup, lido_em = carregar()
except Exception as erro:
    menu.mostrar("ruptura")   # mantém a navegação para as outras páginas
    st.error(f"Não foi possível ler as planilhas: {erro}")
    st.stop()

menu.mostrar("ruptura", lido_em)

# ===== Cabeçalho com os filtros =====
meses_disp = sorted(ats["DIA"].dt.to_period("M").unique())
with st.container(key="cabecalho"):
    st.markdown('<div class="titulo"><div class="icone">!</div><div><h1>RUPTURA / ZERADOS</h1></div></div>',
                unsafe_allow_html=True)

mes = meses_disp[-1]
ats_mes = ats[ats["DIA"].dt.to_period("M") == mes]
a = ats_mes
dia_tu = a.drop_duplicates("TU")[["TU", "DIA"]]
r = rup[rup["TU"].isin(set(a["TU"]))]
zer = r[r["STATUS"] == STATUS_ZERADO].drop_duplicates(["PEDIDO", "TU"])          # pedido x TU, como o ATS conta
zer = zer.merge(dia_tu, on="TU")

ped_exp = int(a["QP"].sum())
n_zer = len(zer)
n_zer_dist = int(zer["PEDIDO"].nunique())
if not ped_exp:
    st.info("Nenhum pedido expedido no período selecionado.")
    st.stop()

# ===== por dia de expedição =====
ped_dia = a.groupby(a["DIA"].dt.date)["QP"].sum().astype(int)
zer_dia = zer.groupby(zer["DIA"].dt.date).size().reindex(ped_dia.index, fill_value=0)
resumo = pd.DataFrame({"exp": ped_dia, "zer": zer_dia})
resumo["pct"] = resumo["zer"] / resumo["exp"]

# ===== tabela =====
linhas = "".join(
    f'<tr><td>{d:%d/%m/%Y}</td><td>{num(x.exp)}</td><td>{num(x.zer)}</td><td>{pct(x.pct)}</td></tr>' for d, x in zip(resumo.index, resumo.itertuples()))
linhas += (f'<tr class="tot"><td>Total</td><td>{num(ped_exp)}</td><td>{num(n_zer)}</td><td>{pct(n_zer / ped_exp)}</td></tr>')
st.markdown(f"""<div class="painel"><h3>Resumo</h3>
<div class="rolagem"><table class="tab-uc"><tr><th>Data EXP</th><th>Pedidos Expedidos</th><th>Zerados</th><th>%</th></tr>{linhas}</table></div></div>""",
            unsafe_allow_html=True)
