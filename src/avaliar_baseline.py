"""Avaliação temporal e espacial aprovada para o Check-in 3."""

import argparse
import gc
import hashlib
import importlib.metadata
import json
import platform
import sqlite3
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely import from_wkb
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, auc, average_precision_score, confusion_matrix,
    f1_score, precision_recall_curve, precision_score, recall_score,
)

from src.config import ANO_FIM_TREINO, ANOS_TESTE, DADOS_PROCESSADOS, DADOS_RAW, RAIZ, SEMENTE

FEATURES = [
    "veg_t1", "sup_media_3a", "anos_sup_3a", "viz_sup_t1", "precip_t1",
    "precip_imputada_t1", "declividade_graus", "elevacao_m", "dist_estrada_m",
    "frac_uc", "frac_uc_integral", "dist_uc_m", "dist_uc_integral_m",
]
PARAMETROS = dict(n_estimators=100, criterion="gini", max_depth=None,
                  min_samples_split=2, min_samples_leaf=1, max_features="sqrt",
                  bootstrap=True, class_weight="balanced", random_state=SEMENTE,
                  n_jobs=2)
RELATORIOS = RAIZ / "reports" / "checkin3"
ARTEFATOS = DADOS_PROCESSADOS / "checkin3"


def ler_municipios():
    caminho = DADOS_RAW / "municipios_se.gpkg"
    with sqlite3.connect(caminho.resolve().as_uri() + "?mode=ro", uri=True) as con:
        tabela, crs = con.execute("select table_name,srs_id from gpkg_contents").fetchone()
        if crs != 31984:
            raise ValueError("Municípios precisam estar em EPSG:31984")
        coluna = con.execute("select column_name from gpkg_geometry_columns").fetchone()[0]
        registros = con.execute(f'SELECT code_muni, name_muni, "{coluna}" FROM "{tabela}"').fetchall()
    resultado = []
    for codigo, nome, blob in registros:
        envelope = (blob[3] >> 1) & 7
        inicio = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[envelope]
        geom = from_wkb(blob[inicio:])
        resultado.append(dict(code_muni=int(codigo), name_muni=nome,
                              cx=geom.centroid.x, cy=geom.centroid.y, geometria=geom))
    return pd.DataFrame(resultado).sort_values("code_muni").reset_index(drop=True)


def formar_grupos(municipios):
    """Cortes recursivos por coordenada, ponderados pelo volume histórico."""
    saida = pd.Series(index=municipios.index, dtype="int64")

    def cortar(indices, numero, primeiro):
        if numero == 1:
            saida.loc[indices] = primeiro
            return
        parte = municipios.loc[indices]
        eixo = "cx" if parte.cx.max() - parte.cx.min() >= parte.cy.max() - parte.cy.min() else "cy"
        ordenado = parte.sort_values([eixo, "code_muni"])
        esquerda = numero // 2
        direita = numero - esquerda
        pesos = ordenado.linhas_historicas.to_numpy()
        candidatos = np.arange(esquerda, len(ordenado) - direita + 1)
        alvo = pesos.sum() * esquerda / numero
        corte = int(candidatos[np.argmin(abs(pesos.cumsum()[candidatos - 1] - alvo))])
        cortar(ordenado.index[:corte], esquerda, primeiro)
        cortar(ordenado.index[corte:], direita, primeiro + esquerda)

    cortar(municipios.index, 5, 1)
    return saida.astype("int64")


def metricas(y, prob, pred):
    precisao, revocacao, _ = precision_recall_curve(y, prob)
    return dict(
        linhas=len(y), prevalencia=float(np.mean(y)),
        average_precision=float(average_precision_score(y, prob)),
        auc_pr_trapezoidal=float(auc(revocacao, precisao)),
        recall=float(recall_score(y, pred, zero_division=0)),
        precisao=float(precision_score(y, pred, zero_division=0)),
        f1=float(f1_score(y, pred, zero_division=0)),
        acuracia=float(accuracy_score(y, pred)),
        matriz_confusao=confusion_matrix(y, pred, labels=[0, 1]).tolist(),
    )


def preparar(tabela):
    if tabela.duplicated(["cell_id", "ano"]).any() or tabela.isna().any().any():
        raise ValueError("Tabela com duplicatas ou nulos")
    if not tabela.ano.between(1990, 2024).all() or not tabela.alvo.isin([0, 1]).all():
        raise ValueError("Anos ou alvos inválidos")
    if not np.isfinite(tabela[FEATURES].to_numpy(dtype=float)).all():
        raise ValueError("Preditores não finitos")
    municipios = ler_municipios()
    contagens = tabela[tabela.ano.le(ANO_FIM_TREINO)].groupby("code_muni").size()
    municipios["linhas_historicas"] = municipios.code_muni.map(contagens)
    if municipios.linhas_historicas.isna().any() or set(municipios.code_muni) != set(contagens.index):
        raise ValueError("Municípios sem correspondência histórica")
    municipios["grupo"] = formar_grupos(municipios)
    if municipios.grupo.nunique() != 5:
        raise ValueError("São necessários cinco grupos")
    divisao = municipios.drop(columns="geometria")
    divisao.to_csv(RELATORIOS / "municipios_grupos.csv", index=False)
    protocolo = dict(
        tabela_sha256=hashlib.sha256((DADOS_PROCESSADOS / "tabela_celula_ano.parquet").read_bytes()).hexdigest(),
        municipios_sha256=hashlib.sha256((DADOS_RAW / "municipios_se.gpkg").read_bytes()).hexdigest(),
        features=FEATURES, parametros_rf=PARAMETROS,
        treino=[1990, ANO_FIM_TREINO], teste=list(ANOS_TESTE),
        regra_grupos="Cortes recursivos no eixo de maior extensão dos centroides municipais UTM; volume histórico balanceia os cortes; empates por código municipal.",
        grupos=divisao[["code_muni", "grupo"]].to_dict("records"),
        limiar_rf="probabilidade > 0.5; empate em 0.5 vai para classe 0, conforme argmax",
        baseline="DummyClassifier(strategy='prior'): probabilidades históricas e decisão majoritária do treino de cada rodada",
        auc_pr="AUC trapezoidal da curva PR; Average Precision reportada separadamente, sem confundir as convenções",
        sem_tuning=True, buffer_espacial_m=None,
    )
    (RELATORIOS / "protocolo.json").write_text(json.dumps(protocolo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fig, ax = plt.subplots(figsize=(8, 8))
    cores = plt.get_cmap("tab10")
    for _, linha in municipios.iterrows():
        geometria = linha.geometria
        poligonos = geometria.geoms if geometria.geom_type == "MultiPolygon" else [geometria]
        for poligono in poligonos:
            coords = np.asarray(poligono.exterior.coords)
            ax.fill(coords[:, 0] / 1000, coords[:, 1] / 1000,
                    color=cores(int(linha.grupo) - 1), edgecolor="white", linewidth=.3)
    for grupo in range(1, 6):
        ax.scatter([], [], color=cores(grupo - 1), label=f"Grupo {grupo}")
    ax.set(aspect="equal", xlabel="Leste UTM (km)", ylabel="Norte UTM (km)",
           title="Grupos geográficos de municípios — EPSG:31984")
    ax.legend()
    fig.tight_layout()
    fig.savefig(RELATORIOS / "grupos_espaciais.png", dpi=150)
    plt.close(fig)
    return municipios


def graficos(predicoes):
    fig, eixos = plt.subplots(2, 2, figsize=(11, 9))
    for coluna, cenario in enumerate(["temporal", "espacial_agregado"]):
        parte = predicoes[predicoes.cenario.eq(cenario)]
        ax = eixos[0, coluna]
        for modelo in ["random_forest", "trivial"]:
            p = parte[parte.modelo.eq(modelo)]
            pr, re, _ = precision_recall_curve(p.alvo, p.probabilidade)
            ax.plot(re, pr, label=modelo)
        ax.set(xlabel="Recall", ylabel="Precisão", title=cenario, xlim=(0, 1), ylim=(0, 1))
        ax.legend()
        p = parte[parte.modelo.eq("random_forest")]
        matriz = confusion_matrix(p.alvo, p.predicao, labels=[0, 1])
        ax = eixos[1, coluna]
        ax.imshow(matriz, cmap="Blues")
        for (i, j), valor in np.ndenumerate(matriz):
            ax.text(j, i, str(valor), ha="center", va="center",
                    color="white" if valor > matriz.max() / 2 else "black")
        ax.set(xticks=[0, 1], yticks=[0, 1], xlabel="Predito", ylabel="Real",
               title=f"Random Forest — {cenario}")
    fig.tight_layout()
    fig.savefig(RELATORIOS / "avaliacao.png", dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--preparar", action="store_true", help="grava grupos e protocolo sem treinar")
    args = ap.parse_args()
    RELATORIOS.mkdir(parents=True, exist_ok=True)
    ARTEFATOS.mkdir(parents=True, exist_ok=True)
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet").sort_values(["cell_id", "ano"]).reset_index(drop=True)
    municipios = preparar(tabela)
    tabela["grupo"] = tabela.code_muni.map(municipios.set_index("code_muni").grupo)
    if tabela.grupo.isna().any():
        raise ValueError("Linha sem grupo")
    if args.preparar:
        print(municipios.groupby("grupo").agg(municipios=("code_muni", "size"), linhas=("linhas_historicas", "sum")).to_string(), flush=True)
        return
    resultados, predicoes, tempos = [], [], []
    inicio = time.perf_counter()
    for grupo in [None, 1, 2, 3, 4, 5]:
        cenario = "temporal" if grupo is None else f"espacial_grupo_{grupo}"
        treino = tabela[tabela.ano.le(ANO_FIM_TREINO) & (True if grupo is None else tabela.grupo.ne(grupo))]
        teste = tabela[tabela.ano.isin(ANOS_TESTE) & (True if grupo is None else tabela.grupo.eq(grupo))]
        if treino.empty or teste.empty or treino.alvo.nunique() != 2 or teste.alvo.nunique() != 2:
            raise ValueError(f"Partição vazia ou sem duas classes: {cenario}")
        if grupo is not None and set(treino.code_muni) & set(teste.code_muni):
            raise ValueError("Município compartilhado na rodada espacial")
        print(f"Iniciando {cenario}: treino={len(treino)}, teste={len(teste)}", flush=True)
        for nome, modelo in [("trivial", DummyClassifier(strategy="prior")),
                             ("random_forest", RandomForestClassifier(**PARAMETROS))]:
            t0 = time.perf_counter()
            modelo.fit(treino[FEATURES], treino.alvo)
            prob = modelo.predict_proba(teste[FEATURES])[:, list(modelo.classes_).index(1)]
            pred = modelo.predict(teste[FEATURES])
            resultado = dict(cenario=cenario, modelo=nome, **metricas(teste.alvo, prob, pred))
            resultados.append(resultado)
            p = teste[["cell_id", "ano", "code_muni", "grupo", "alvo"]].copy()
            p["probabilidade"], p["predicao"] = prob, pred
            p["modelo"] = nome
            p["cenario"] = "temporal" if grupo is None else "espacial_agregado"
            predicoes.append(p)
            if grupo is None and nome == "random_forest":
                joblib.dump(dict(modelo=modelo, features=FEATURES), ARTEFATOS / "random_forest_temporal.joblib", compress=3)
            tempos.append(dict(cenario=cenario, modelo=nome, segundos=time.perf_counter() - t0))
            print(f"  {nome}: AP={resultado['average_precision']:.4f}, recall={resultado['recall']:.4f}", flush=True)
            del modelo
            gc.collect()
        pd.DataFrame(resultados).to_json(RELATORIOS / "metricas_parciais.json", orient="records", indent=2, force_ascii=False)
    predicoes = pd.concat(predicoes, ignore_index=True)
    for nome in ["random_forest", "trivial"]:
        p = predicoes[predicoes.cenario.eq("espacial_agregado") & predicoes.modelo.eq(nome)]
        if len(p) != int(tabela.ano.isin(ANOS_TESTE).sum()) or p.duplicated(["cell_id", "ano"]).any():
            raise ValueError("Cobertura espacial fora do treino inválida")
        resultados.append(dict(cenario="espacial_agregado", modelo=nome,
                               **metricas(p.alvo, p.probabilidade, p.predicao)))
    pd.DataFrame(resultados).to_json(RELATORIOS / "metricas.json", orient="records", indent=2, force_ascii=False)
    pd.DataFrame(resultados).drop(columns="matriz_confusao").to_csv(RELATORIOS / "metricas.csv", index=False)
    predicoes.to_parquet(ARTEFATOS / "predicoes.parquet", index=False)
    ambiente = {pacote: importlib.metadata.version(pacote) for pacote in
                ["numpy", "pandas", "pyarrow", "scikit-learn", "scipy", "joblib", "shapely", "matplotlib"]}
    execucao = dict(data=datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(),
                    python=platform.python_version(), bibliotecas=ambiente,
                    segundos_total=time.perf_counter() - inicio, tempos=tempos,
                    sha256_script=hashlib.sha256((RAIZ / "src" / "avaliar_baseline.py").read_bytes()).hexdigest())
    (RELATORIOS / "execucao.json").write_text(json.dumps(execucao, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    graficos(predicoes)
    print("Avaliação concluída: reports/checkin3", flush=True)


if __name__ == "__main__":
    main()
