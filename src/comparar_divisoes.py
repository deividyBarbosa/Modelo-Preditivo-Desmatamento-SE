"""Diagnósticos de divisão espacial, sem ajustar modelos ou selecionar por métricas."""

import json

import numpy as np
import pandas as pd

from src.config import ANO_FIM_TREINO, ANOS_TESTE, DADOS_PROCESSADOS, RAIZ, SEMENTE


def main() -> None:
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    treino = tabela[tabela.ano.le(ANO_FIM_TREINO)]
    futuro = tabela[tabela.ano.isin(ANOS_TESTE)]
    municipios = np.sort(treino.code_muni.astype("int64").unique())
    amostras = []
    for semente in range(100):
        codigos = np.random.default_rng(semente).choice(municipios, 15, replace=False)
        amostras.append({
            "semente": semente,
            "linhas_treino_reservadas": int(treino.code_muni.isin(codigos).sum()),
            "celulas_historicas_reservadas": int(treino.loc[
                treino.code_muni.isin(codigos), "cell_id"
            ].nunique()),
        })

    reservados = np.random.default_rng(SEMENTE).choice(municipios, 15, replace=False)
    celulas = treino.drop_duplicates("cell_id")
    dentro = celulas.code_muni.isin(reservados)
    xy_teste = celulas.loc[dentro, ["x", "y"]].to_numpy(dtype=float)
    restantes = celulas.loc[~dentro]
    xy_treino = restantes[["x", "y"]].to_numpy(dtype=float)
    distancias = []
    for inicio in range(0, len(xy_treino), 200):
        delta = xy_treino[inicio:inicio + 200, None, :] - xy_teste[None, :, :]
        distancias.extend(np.sqrt(np.square(delta).sum(axis=2).min(axis=1)))
    distancias = np.asarray(distancias)
    buffers = {}
    for raio in [1500, 5000, 10000]:
        remover = restantes.loc[distancias <= raio, "cell_id"]
        antes = int((~treino.code_muni.isin(reservados)).sum())
        perda = int(treino.cell_id.isin(remover).sum())
        buffers[str(raio)] = {
            "celulas_removidas_do_treino": len(remover),
            "linhas_removidas_do_treino": perda,
            "linhas_restantes": antes - perda,
            "percentual_removido": 100 * perda / antes,
        }
    resumo = {}
    for campo in ["linhas_treino_reservadas", "celulas_historicas_reservadas"]:
        valores = [r[campo] for r in amostras]
        resumo[campo] = {
            "minimo": int(min(valores)), "mediana": float(np.median(valores)),
            "maximo": int(max(valores)),
        }
    relatorio = {
        "observacao": "Diagnóstico sem treinamento; não usa alvos futuros para escolher divisão.",
        "treino_temporal_completo": len(treino),
        "teste_temporal_completo": len(futuro),
        "sementes_0_a_99": resumo,
        "buffers_exploratorios_semente_42": buffers,
        "definicao_buffer": "Distância entre centroides de células elegíveis históricas; não distância ao limite municipal.",
        "aviso_buffer": "Raios exploratórios, não estimativas de alcance de autocorrelação nem garantia de independência.",
    }
    destino = RAIZ / "reports" / "comparacao_divisoes.json"
    destino.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(relatorio, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
