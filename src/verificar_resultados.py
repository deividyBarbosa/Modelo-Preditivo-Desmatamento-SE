"""Verifica cobertura das predições e reprodução pelo modelo salvo."""

import json

import joblib
import numpy as np
import pandas as pd

from src.config import ANOS_TESTE, DADOS_PROCESSADOS, RAIZ


def main():
    pasta = RAIZ / "reports" / "checkin3"
    base = DADOS_PROCESSADOS / "checkin3"
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    esperado = tabela[tabela.ano.isin(ANOS_TESTE)].sort_values(["cell_id", "ano"])
    predicoes = pd.read_parquet(base / "predicoes.parquet")
    grupos = pd.read_csv(pasta / "municipios_grupos.csv")
    protocolo = json.loads((pasta / "protocolo.json").read_text(encoding="utf-8"))
    metricas = pd.read_json(pasta / "metricas.json")
    validacoes = {
        "75_municipios_unicos": len(grupos) == 75 and not grupos.code_muni.duplicated().any(),
        "cinco_grupos": set(grupos.grupo) == set(range(1, 6)),
        "municipios_protocolo_conferem": (
            grupos[["code_muni", "grupo"]].to_dict("records") == protocolo["grupos"]
        ),
        "quatro_cenarios_modelos_completos": len(predicoes) == len(esperado) * 4,
        "probabilidades_validas": bool(predicoes.probabilidade.between(0, 1).all()),
        "predicoes_sem_duplicatas": not predicoes.duplicated(["cenario", "modelo", "cell_id", "ano"]).any(),
        "esquema_features_sem_alvos": not bool(set(protocolo["features"]) & {"alvo", "alvo_area_ha", "ano", "cell_id", "code_muni", "name_muni", "x", "y"}),
    }
    chaves = set(map(tuple, esperado[["cell_id", "ano"]].to_numpy()))
    for (cenario, modelo), parte in predicoes.groupby(["cenario", "modelo"]):
        tag = f"{cenario}_{modelo}"
        validacoes[f"{tag}_cobertura"] = set(map(tuple, parte[["cell_id", "ano"]].to_numpy())) == chaves
        alinhado = parte.merge(esperado[["cell_id", "ano", "alvo"]], on=["cell_id", "ano"], suffixes=("", "_fonte"), validate="one_to_one")
        validacoes[f"{tag}_alvos"] = bool(alinhado.alvo.eq(alinhado.alvo_fonte).all())
        linha = metricas[metricas.cenario.eq(cenario) & metricas.modelo.eq(modelo)].iloc[0]
        matriz = [[int(((parte.alvo == real) & (parte.predicao == predito)).sum())
                   for predito in [0, 1]] for real in [0, 1]]
        validacoes[f"{tag}_matriz"] = matriz == linha.matriz_confusao
    artefato = joblib.load(base / "random_forest_temporal.joblib")
    salvo = predicoes[predicoes.cenario.eq("temporal") & predicoes.modelo.eq("random_forest")].sort_values(["cell_id", "ano"])
    modelo = artefato["modelo"]
    prob = modelo.predict_proba(esperado[artefato["features"]])[:, list(modelo.classes_).index(1)]
    validacoes["modelo_salvo_reproduz_escores"] = bool(np.allclose(prob, salvo.probabilidade, atol=1e-12, rtol=0))
    validacoes["modelo_salvo_reproduz_classes"] = bool(np.array_equal(modelo.predict(esperado[artefato["features"]]), salvo.predicao))
    relatorio = dict(aprovado=all(validacoes.values()), verificacoes=validacoes)
    (pasta / "verificacao_resultados.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(relatorio, ensure_ascii=False, indent=2))
    if not relatorio["aprovado"]:
        raise SystemExit("Falha na verificação dos resultados")


if __name__ == "__main__":
    main()
