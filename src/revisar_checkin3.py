"""Valida a tabela recebida e propõe municípios de teste, sem treinar modelos.

Execute: python -m src.revisar_checkin3
O sorteio inicial é uma comparação histórica, substituída pelas cinco rodadas.
"""

import hashlib
import json

import numpy as np
import pandas as pd

from src.config import (
    ANO_FIM_TREINO, ANO_INICIO_FEATURES, ANOS_TESTE,
    DADOS_PROCESSADOS, DADOS_RAW, JANELA_HISTORICO_ANOS,
    LIMIAR_VEGETACAO_NATIVA, RAIZ, SEMENTE,
)


def main() -> None:
    caminho = DADOS_PROCESSADOS / "tabela_celula_ano.parquet"
    tabela = pd.read_parquet(caminho)
    mapa = pd.read_parquet(DADOS_RAW / "mapbiomas_frac_celula_ano.parquet")
    chave = ["cell_id", "ano"]
    mapa = mapa.sort_values(chave).copy()
    mapa["sup"] = mapa["c4"] + mapa["c6"]
    mapa["veg"] = mapa["c2"] + mapa["c3"]
    mapa["veg_anterior"] = mapa.groupby("cell_id")["veg"].shift(1)
    mapa["historico"] = mapa.groupby("cell_id")["sup"].transform(
        lambda s: s.shift(1).rolling(JANELA_HISTORICO_ANOS).mean()
    )
    mapa["anos_sup"] = mapa.groupby("cell_id")["sup"].transform(
        lambda s: s.gt(0).shift(1).rolling(JANELA_HISTORICO_ANOS).sum()
    )
    esperado = mapa[
        mapa.ano.between(ANO_INICIO_FEATURES, max(ANOS_TESTE))
        & mapa.veg_anterior.ge(LIMIAR_VEGETACAO_NATIVA)
    ]
    verificacoes = {
        "tabela_nao_vazia": bool(len(tabela)),
        "sem_nulos": not bool(tabela.isna().any().any()),
        "chave_unica": not bool(tabela.duplicated(chave).any()),
        "mapbiomas_chave_unica": not bool(mapa.duplicated(chave).any()),
        "alvo_binario": bool(tabela.alvo.isin([0, 1]).all()),
        "anos_previstos": bool(tabela.ano.between(ANO_INICIO_FEATURES, max(ANOS_TESTE)).all()),
        "anos_mapbiomas_contiguos": bool(
            mapa.groupby("cell_id").ano.diff().dropna().eq(1).all()
        ),
        "elegibilidade_exata": (
            set(map(tuple, tabela[chave].to_numpy()))
            == set(map(tuple, esperado[chave].to_numpy()))
        ),
    }
    comparacao = tabela.merge(
        mapa[chave + ["sup", "veg_anterior", "historico", "anos_sup"]],
        on=chave, how="left", validate="one_to_one", indicator=True,
    )
    verificacoes["todas_linhas_com_fonte"] = bool(comparacao._merge.eq("both").all())
    verificacoes["alvo_confere"] = bool(comparacao.alvo.eq(comparacao.sup.gt(0)).all())
    for recebido, calculado in [
        ("veg_t1", "veg_anterior"), ("sup_media_3a", "historico"),
        ("anos_sup_3a", "anos_sup"),
    ]:
        verificacoes[f"{recebido}_confere"] = bool(np.isclose(
            comparacao[recebido], comparacao[calculado], atol=1e-6, rtol=1e-5,
        ).all())

    # Seleção baseada somente nos identificadores presentes no período de treino.
    # Não consulta alvo nem desempenho dos anos de teste para escolher municípios.
    treino = tabela[tabela.ano.le(ANO_FIM_TREINO)]
    municipios = np.sort(treino.code_muni.astype("int64").unique())
    quantidade = int(np.ceil(len(municipios) * 0.20))
    reservados = sorted(int(c) for c in np.random.default_rng(SEMENTE).choice(
        municipios, size=quantidade, replace=False,
    ))
    espacial = tabela.code_muni.isin(reservados)
    passado = tabela.ano.le(ANO_FIM_TREINO)
    futuro = tabela.ano.isin(ANOS_TESTE)
    nomes = tabela.drop_duplicates("code_muni").set_index("code_muni").name_muni
    grupos = {
        "treino": passado & ~espacial,
        "teste_temporal": futuro & ~espacial,
        "teste_espacial_temporal": futuro & espacial,
        "historico_reservado_fora_do_ajuste": passado & espacial,
    }
    relatorio = {
        "arquivo": str(caminho.relative_to(RAIZ)),
        "sha256": hashlib.sha256(caminho.read_bytes()).hexdigest(),
        "linhas": len(tabela),
        "celulas": int(tabela.cell_id.nunique()),
        "municipios": int(tabela.code_muni.nunique()),
        "verificacoes": verificacoes,
        "limites_da_validacao": [
            "Sem script original de construção da tabela recebida.",
            "Vizinhança, imputação de chuva e camadas estáticas não foram reconstituídas nesta revisão.",
            "Municípios diferentes podem ter células vizinhas; não há buffer espacial nesta proposta.",
            "OSM e CNUC representam fotografias atuais aplicadas ao passado, conforme documentação.",
        ],
        "proposta_espacial": {
            "status": "historica_substituida_pelo_protocolo_checkin3",
            "metodo": "Amostra de 20% dos municípios, sem reposição, códigos ordenados e numpy.default_rng.",
            "semente": SEMENTE,
            "municipios": [{"codigo": c, "nome": nomes.loc[c]} for c in reservados],
            "grupos": {nome: {
                "linhas": int(mascara.sum()),
                "municipios": int(tabela.loc[mascara, "code_muni"].nunique()),
            } for nome, mascara in grupos.items()},
        },
        "prevalencia_treino_candidato": float(tabela.loc[grupos["treino"], "alvo"].mean()),
    }
    destino = RAIZ / "reports" / "revisao_checkin3.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(relatorio, ensure_ascii=False, indent=2))
    if not all(verificacoes.values()):
        raise SystemExit("Há verificações reprovadas; consulte o relatório.")


if __name__ == "__main__":
    main()
