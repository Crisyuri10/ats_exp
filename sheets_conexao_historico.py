"""ETL do historico: mesmo tratamento do sheets_conexao.py, aplicado aos dados consolidados do mes.

Origem: aba "manualmente" (QUERY + IMPORTRANGE juntando as abas diarias do mes, ex: 01.01 a 31.01).
Destinos:
  - aba "historico_etl": mesmas colunas da aba "etl" (datas, tempos, SLAs, status2, chave...)
  - aba "metrica": resumo de SLA ATS por dia (carretas, pedidos e TUs: total, dentro e fora), mesma conta da
    aba "mes_atual", sem as colunas de % e sem separadores; cabecalho na linha 1, dados a partir da linha 2

Roda a mao: python sheets_conexao_historico.py
"""
import sheets_conexao as etl

ABA_ORIGEM = "manualmente"
ABA_ETL = "historico_etl"
ABA_METRICA = "metrica"


def executar_historico(sh):
    bruto = etl.ler_bruto(sh, ABA_ORIGEM)
    # o cabecalho e a primeira linha que comeca com "TRANSP. + TP" (a linha 1 pode vir #N/A enquanto a
    # Sheet1, de onde a formula copia o cabecalho, recalcula; as abas diarias tambem trazem o cabecalho)
    inicio = next((i for i, r in enumerate(bruto) if r and str(r[0]).strip() == "TRANSP. + TP"), None)
    if inicio is not None:
        bruto = bruto[inicio:]
    # a QUERY devolve #N/A quando nenhuma aba do mes trouxe dados (ex: acesso do IMPORTRANGE nao liberado)
    if inicio is None or len(bruto) < 2:
        raise SystemExit(f"A aba '{ABA_ORIGEM}' esta sem dados (A1 = {bruto[0][0] if bruto and bruto[0] else 'vazio'}). "
                         "Confira a formula/IMPORTRANGE antes de rodar o historico.")
    df = etl.tratar(bruto)
    # so meses fechados: tudo antes do 1o dia do mes atual (o mes atual fica no ETL principal, abas etl/mes_atual).
    # na virada do mes, o mes que fechou entra sozinho
    agora = etl.datetime.now(etl.BRASILIA)
    corte = etl.pd.Timestamp(agora.year, agora.month, 1)
    df = df[df["data_exp"] < corte].reset_index(drop=True)
    print(f"Historico ate {(corte - etl.pd.Timedelta(days=1)):%d/%m/%Y} (meses fechados): {len(df)} TUs")
    if df.empty:
        raise SystemExit(f"A aba '{ABA_ORIGEM}' so tem dados do mes atual (nenhum mes fechado); nada foi gravado.")
    # protecao: se a aba de origem vier com menos TUs do que o historico ja gravado (contando so os meses
    # fechados), a formula provavelmente ainda esta recalculando (IMPORTRANGE carregando); nao sobrescreve.
    # Para gravar mesmo assim: --forcar
    import sys
    datas_gravadas = etl.pd.to_datetime(etl.pd.Series(sh.worksheet(ABA_ETL).col_values(1)[1:]),
                                        format="%d/%m/%Y %H:%M:%S", errors="coerce")
    ja_gravadas = int((datas_gravadas < corte).sum())
    if len(df) < ja_gravadas and "--forcar" not in sys.argv:
        raise SystemExit(f"A aba '{ABA_ORIGEM}' trouxe {len(df)} TUs, menos que as {ja_gravadas} ja gravadas em "
                         f"'{ABA_ETL}'. A formula pode estar recalculando: aguarde e rode de novo "
                         "(ou use --forcar para gravar assim mesmo).")
    etl.gravar_etl(sh, df, agora, aba=ABA_ETL)
    etl.gravar_resumo(sh, df, aba=ABA_METRICA, linha_dados=2, cabecalho=True, so_numeros=True)
    return df


if __name__ == "__main__":
    executar_historico(etl.conectar().open_by_key(etl.SHEET_ID))
