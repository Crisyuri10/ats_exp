"""
Resumo "TUs expedidas vs com Ocorrência" por Data EXP, gravado na aba resumo_TUs da planilha de ocorrências.

Fica no projeto do painel (app.py), que atualiza a cada 2 minutos, porque as duas bases são online e não dependem
do SAP: as TUs vêm da aba "etl" do ATS e as ocorrências de fChamados/fAvaria (regras do anomalia_doca.py).
Só a aba resumo_TUs é escrita; as demais são apenas lidas.
"""
import gspread
import pandas as pd

import anomalia_doca as an
import sheets_conexao as etl

ABA = "resumo_TUs"


def _sem_zeros(s):
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.lstrip("0")


def calcular(gc):
    # TUs do ATS por Data EXP (data_exp_2 vem em ISO; evita a troca dia/mês da coluna data_exp)
    b = gc.open_by_key(etl.SHEET_ID).worksheet("etl").get_all_values(value_render_option="UNFORMATTED_VALUE")
    ats = pd.DataFrame(b[1:], columns=b[0])[["TU", "data_exp_2"]]
    num = pd.to_numeric(ats["data_exp_2"], errors="coerce")
    ats["DIA"] = pd.to_datetime(num, unit="D", origin="1899-12-30").fillna(
        pd.to_datetime(ats["data_exp_2"].where(num.isna()), format="%Y-%m-%d", errors="coerce"))
    ats["TU_S"] = _sem_zeros(ats["TU"])
    ats = ats[ats["TU_S"] != ""].dropna(subset=["DIA"]).drop_duplicates("TU_S")

    # ocorrências (regras do painel), de qualquer data
    oc = an.visao(an.carregar(gc))
    ats["COM"] = ats["TU_S"].isin(set(_sem_zeros(oc["TU"])))
    return ats.groupby("DIA")["COM"].agg(["size", "sum"])


def gravar(gc, por_dia):
    sh = gc.open_by_key(an.SHEET_ID)
    try:
        ws = sh.worksheet(ABA)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(ABA, rows=100, cols=6)
    linhas = [[d.strftime("%d/%m/%Y"), int(r["size"]), int(r["sum"]), r["sum"] / r["size"]]
              for d, r in por_dia.iterrows()]
    dados = [["Data EXP", "TUs expedidas", "Com ocorrência", "%"]] + linhas
    ws.clear()
    n = len(dados)
    if ws.row_count < n:
        ws.resize(rows=n, cols=max(ws.col_count, 4))
    ws.format(f"A1:F{max(ws.row_count, n)}", {"backgroundColor": {"red": 1, "green": 1, "blue": 1},
                                              "textFormat": {"bold": False, "foregroundColor": {"red": 0, "green": 0, "blue": 0}}})
    ws.update(range_name="A1", values=dados, value_input_option="RAW")
    ws.format(f"D2:D{n}", {"numberFormat": {"type": "PERCENT", "pattern": "0.0%"}})
    ws.format(f"B2:C{n}", {"numberFormat": {"type": "NUMBER", "pattern": "#,##0"}})
    ws.format("A1:D1", {"textFormat": {"bold": True}})
    ws.format(f"B1:D{n}", {"horizontalAlignment": "RIGHT"})
    ws.freeze(rows=1)
    return int(por_dia["size"].sum()), int(por_dia["sum"].sum())


def atualizar(gc):
    """Calcula e grava. Devolve (TUs expedidas, TUs com ocorrência)."""
    return gravar(gc, calcular(gc))


if __name__ == "__main__":
    print("gravado (TUs):", atualizar(etl.conectar(None)))
