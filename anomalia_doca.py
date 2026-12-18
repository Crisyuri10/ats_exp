"""Anomalias em doca B2C: junta fAvaria + fChamados e classifica a OCORRÊNCIA FINAL.

Replica a coluna calculada "OCORRENCIA FINAL" do Power BI (Base Consolidada = UNION das duas abas).
Mapeamento usado (o DAX lê [OCORRENCIA] e [DESC - OCORRENCIA]):
  - tipo   = "Tipo de Divergência" (chamados) / "RO (Security)" (avaria)  -> o que foi reportado
  - status = "Status Ocorrência" (chamados) / "OCORRÊNCIA" (avaria)        -> o que a tratativa encontrou
O final da regra veio cortado: quando nenhuma condição se aplica, a ocorrência final é o próprio tipo.

Uso: base = carregar(gc)  (gc = cliente gspread, ex: sheets_conexao.conectar())
"""
import unicodedata

import pandas as pd

SHEET_ID = "12Ic30lrEYKoTLx_5GRatXcp-gLl-UUf8EPMexTxp09M"
AREAS = ["DOCA"]  # filtro de área do indicador (o Power BI considera só DOCA)
EXCLUIR = {"CANCPICK", "FALTA DE UC - RECOMPRA", "IMPROCEDENTE", "RETIRADA DE AVARIA", "VALIDACAO",
           "PENDENCIA DE UC (TROCA DE TURNO)"}


def norm(s):
    # maiúsculo, sem acento e sem espaço nas pontas (mesma normalização do DAX)
    s = str(s).upper()
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return s.strip()


def ocorrencia_final(tipo_bruto, status_bruto):
    t, s = norm(tipo_bruto), norm(status_bruto)
    falta_uc = "FALTA UC" in t or "FALTA DE UC" in t
    grupo_uc = t in {"FALTA DE UC EM DOCA", "PENDENCIA DE UC (TROCA DE TURNO)"}
    if t == "":
        return "NÃO MAPEADO"
    if falta_uc and "RECOMPRA" in s:
        return "FALTA DE UC - RECOMPRA"
    # ajustes para bater com o Power BI (conferido em dez/26, total e por dia):
    # tipo de validação (_ehValidacao) é sempre VALIDAÇÃO; pendência de UC na troca de turno sai do indicador
    if "VAL" in t:
        return "VALIDAÇÃO"
    if t == "PENDENCIA DE UC (TROCA DE TURNO)":
        return "PENDÊNCIA DE UC (TROCA DE TURNO)"
    if s == "":
        return str(tipo_bruto).strip().upper()
    if t == "CANCPICK":
        return "CANCPICK"
    if s == "IMPROCEDENTE":
        return "IMPROCEDENTE"
    if s == "CANCPICK":
        return "CANCPICK"
    if s == "SOBRA ZONA W":
        return "SOBRA"
    if s == "VALIDACAO":
        return "VALIDAÇÃO"
    if s == "INVERSAO" or t == "INVERSAO":  # tipo já normalizado (sem acento)
        return "INVERSÃO"
    if s in {"DESVOLVIDO A POSICAO DE ORIGEM", "DEVOLVIDO A POSICAO DE ORIGEM"}:
        return "SOBRA"
    if s in {"ENCONTRADO NA POSICAO DE ORIGEM", "MATERIAL NAO ENCONTRADO/RECOMPRA", "UC NAO ENCONTRADA EM DOCA"}:
        return "FALTA"
    if s == "MATERIAL ENCONTRADO - TRATADO":
        return "IMPROCEDENTE" if grupo_uc else "FALTA"
    if s == "RUPTURA":
        return "RUPTURA" if t == "VALIDACAO" else ("SOBRA" if t == "SOBRA" else "FALTA")
    if s == "VEICULO EXPEDIDO SEM TRATATIVA":  # final cortado na regra original: último caso assumido FALTA
        return "IMPROCEDENTE" if t == "VALIDACAO" else ("SOBRA" if t == "SOBRA" else "FALTA")
    return str(tipo_bruto).strip().upper()


def _ler(sh, aba):
    v = sh.worksheet(aba).get_all_values()
    vistos, cols = {}, []
    for c in (x.strip() for x in v[0]):  # cabeçalhos sem espaços nas pontas; colunas repetidas (Lote, Quantidade) ganham sufixo _2
        vistos[c] = vistos.get(c, 0) + 1
        cols.append(c if vistos[c] == 1 else f"{c}_{vistos[c]}")
    linhas = [r for r in v[1:] if any(x.strip() for x in r)]
    return pd.DataFrame(linhas, columns=cols)


def turno(hora):
    # a fAvaria não tem turno: T1 06-14h, T2 14-22h, T3 22-06h
    if pd.isna(hora):
        return ""
    return "T1" if 6 <= hora < 14 else ("T2" if 14 <= hora < 22 else "T3")


def carregar(gc):
    sh = gc.open_by_key(SHEET_ID)
    ch, av = _ler(sh, "fChamados"), _ler(sh, "fAvaria")
    # a 1ª coluna (data e hora) às vezes vem com outro nome no cabeçalho ("Coluna 1", "a"): usa a posição
    if "Data e Hora" not in ch.columns:
        ch = ch.rename(columns={ch.columns[0]: "Data e Hora"})
    if "DATA E HORA" not in av.columns:
        av = av.rename(columns={av.columns[0]: "DATA E HORA"})
    c = pd.DataFrame({
        "DATA E HORA": ch["Data e Hora"], "COLABORADOR": ch["Solicitante"], "ÁREA": ch["Doca/Stage"],
        "N° LOCAL": ch["N° Local"], "UC": ch["UC"], "TU": ch["TU"], "LM": ch["LM"], "QUANTIDADE": ch["Quantidade"],
        "AUTOMAÇÃO": ch["Automação"], "TURNO": ch["Turno Desvio"], "TIPO": ch["Tipo de Divergência"],
        "STATUS": ch["Status Ocorrência"], "SITUAÇÃO": ch["Status Validação"],
        "TEMPO": ch["Tempo de analise INV"], "TRANSPORTADORA": ch["Transportadora"], "ORIGEM": "Chamados"})
    a = pd.DataFrame({
        "DATA E HORA": av["DATA E HORA"], "COLABORADOR": av["COLABORADOR"], "ÁREA": av["ÁREA"],
        "N° LOCAL": av["N° LOCAL"], "UC": av["UC"], "TU": av["TU"], "LM": av["LM"], "QUANTIDADE": av["QUANTIDADE"],
        "AUTOMAÇÃO": av["Automação"], "TURNO": "", "TIPO": av["RO (Security)"],
        "STATUS": av["OCORRÊNCIA"], "SITUAÇÃO": av["Situação" if "Situação" in av.columns else "Situação Ocorrencia"],
        "TEMPO": av["Tempo de Atendimento"], "TRANSPORTADORA": av["Transportadora"], "ORIGEM": "Avaria"})
    base = pd.concat([c, a], ignore_index=True)
    base["DATA E HORA"] = pd.to_datetime(base["DATA E HORA"], format="%d/%m/%Y %H:%M:%S", errors="coerce")
    # tempo de tratativa (hh:mm:ss); textos como "#VALUE!" ficam vazios
    tempo = base["TEMPO"].astype(str).str.strip()
    base["TEMPO"] = pd.to_timedelta(tempo.where(tempo.str.match(r"^\d+:\d\d:\d\d$")), errors="coerce")
    base["SITUAÇÃO"] = base["SITUAÇÃO"].astype(str).str.strip().replace("", "Sem status")
    sem_turno = base["TURNO"].astype(str).str.strip() == ""
    base.loc[sem_turno, "TURNO"] = base.loc[sem_turno, "DATA E HORA"].dt.hour.apply(turno)
    base["ÁREA"] = base["ÁREA"].map(norm)
    base["OCORRÊNCIA FINAL"] = [ocorrencia_final(t, s) for t, s in zip(base["TIPO"], base["STATUS"])]
    base["CONSIDERAR"] = base["ÁREA"].isin(AREAS) & ~base["OCORRÊNCIA FINAL"].map(norm).isin(EXCLUIR)
    return base


def visao(base):
    # só o que entra no indicador: área DOCA/STAGE, sem as ocorrências desconsideradas, com data válida
    v = base[base["CONSIDERAR"] & base["DATA E HORA"].notna()].drop(columns=["CONSIDERAR"]).copy()
    v["DATA"] = v["DATA E HORA"].dt.normalize()
    return v.sort_values("DATA E HORA", ascending=False).reset_index(drop=True)
