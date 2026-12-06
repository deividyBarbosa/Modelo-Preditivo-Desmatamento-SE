import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from src.avaliar_baseline import FEATURES, PARAMETROS, metricas
from src.config import ANO_FIM_TREINO, ANOS_TESTE, DADOS_PROCESSADOS, RAIZ, SEMENTE

SAIDA = RAIZ / "reports" / "checkin4"
ANO_FIM_SELECAO = 2019
ANOS_VALIDACAO = (2020, 2021, 2022)
SEMENTE_ALTERNATIVA = 7

VARIANTES = [
    ("referência", "padrão (100 árvores, balanced)", {}),
    ("n_estimators", "50", dict(n_estimators=50)),
    ("n_estimators", "200", dict(n_estimators=200)),
    ("n_estimators", "300", dict(n_estimators=300)),
    ("max_depth", "5", dict(max_depth=5)),
    ("max_depth", "10", dict(max_depth=10)),
    ("max_depth", "20", dict(max_depth=20)),
    ("min_samples_leaf", "5", dict(min_samples_leaf=5)),
    ("min_samples_leaf", "20", dict(min_samples_leaf=20)),
    ("min_samples_leaf", "50", dict(min_samples_leaf=50)),
    ("max_features", "0.5", dict(max_features=0.5)),
    ("criterion", "entropy", dict(criterion="entropy")),
    ("class_weight", "None", dict(class_weight=None)),
    ("class_weight", "balanced_subsample", dict(class_weight="balanced_subsample")),
]
COLUNAS = ["average_precision", "recall", "precisao", "f1"]


def ajustar(treino, avaliacao, extra, semente=SEMENTE):
    params = {**PARAMETROS, "n_jobs": -1, "random_state": semente, **extra}
    inicio = time.perf_counter()
    modelo = RandomForestClassifier(**params).fit(treino[FEATURES], treino["alvo"])
    prob = modelo.predict_proba(avaliacao[FEATURES])[:, 1]
    pred = modelo.predict(avaliacao[FEATURES])
    r = metricas(avaliacao["alvo"], prob, pred)
    r.pop("matriz_confusao")
    r["segundos"] = time.perf_counter() - inicio
    return r


def grafico(res, ruido):
    res = res.iloc[::-1].reset_index(drop=True)
    rotulos = [
        f"{p} = {v}" if p != "referência" else "referência (padrão)" for p, v in zip(res["parametro"], res["valor"])
    ]
    ref = res.loc[res["parametro"] == "referência"].iloc[0]
    fig, eixos = plt.subplots(1, 2, figsize=(11, 5.6), dpi=200, sharey=True)
    for ax, coluna, titulo in zip(
        eixos, ["average_precision", "recall"], ["AP na validação (2020–2022)", "Recall na validação (2020–2022)"]
    ):
        cores = ["#b45309" if p == "referência" else "#246b45" for p in res["parametro"]]
        ax.scatter(res[coluna], range(len(res)), color=cores, s=42, zorder=3)
        ax.axvline(ref[coluna], color="#b45309", linestyle="--", linewidth=1)
        if coluna == "average_precision":
            ax.axvspan(ref[coluna] - ruido, ref[coluna] + ruido, color="#b45309", alpha=0.12, zorder=1)
        ax.set_title(titulo, fontsize=11)
        ax.set_yticks(range(len(res)))
        ax.set_yticklabels(rotulos, fontsize=8.5)
        ax.grid(axis="x", alpha=0.3)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
    fig.suptitle(
        "Variação dos parâmetros do Random Forest (um parâmetro por vez; faixa = ruído entre sementes)", fontsize=10
    )
    fig.tight_layout()
    fig.savefig(SAIDA / "variacao_hiperparametros.png", facecolor="white")
    plt.close(fig)


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    treino = tabela[tabela["ano"] <= ANO_FIM_SELECAO]
    validacao = tabela[tabela["ano"].isin(ANOS_VALIDACAO)]
    print(
        f"seleção: treino 1990-{ANO_FIM_SELECAO} = {len(treino)} linhas | validação 2020-2022 = {len(validacao)} linhas",
        flush=True,
    )

    linhas = []
    for parametro, valor, extra in VARIANTES:
        r = ajustar(treino, validacao, extra)
        linhas.append(dict(parametro=parametro, valor=valor, **r))
        print(
            f"{parametro} = {valor}: AP={r['average_precision']:.4f} recall={r['recall']:.4f} ({r['segundos']:.0f}s)",
            flush=True,
        )
    alternativa = ajustar(treino, validacao, {}, semente=SEMENTE_ALTERNATIVA)
    ref = linhas[0]
    ruido = abs(ref["average_precision"] - alternativa["average_precision"])
    print(
        f"referência com semente {SEMENTE_ALTERNATIVA}: AP={alternativa['average_precision']:.4f} (ruído entre sementes = {ruido:.4f})",
        flush=True,
    )

    res = pd.DataFrame(linhas)
    res["delta_ap"] = res["average_precision"] - ref["average_precision"]
    res.to_csv(SAIDA / "variacao_hiperparametros.csv", index=False)
    grafico(res, ruido)

    vencedora = res.loc[res["average_precision"].idxmax()]
    print(
        f"\nmelhor AP na validação: {vencedora['parametro']} = {vencedora['valor']} (AP {vencedora['average_precision']:.4f})",
        flush=True,
    )

    treino_final = tabela[tabela["ano"] <= ANO_FIM_TREINO]
    teste = tabela[tabela["ano"].isin(ANOS_TESTE)]
    candidatas = [("referência", "padrão (100 árvores, balanced)", {})]
    if vencedora["parametro"] != "referência":
        extra = next(e for p, v, e in VARIANTES if p == vencedora["parametro"] and v == vencedora["valor"])
        candidatas.append((vencedora["parametro"], vencedora["valor"], extra))
    finais = []
    for parametro, valor, extra in candidatas:
        r = ajustar(treino_final, teste, extra)
        finais.append(dict(parametro=parametro, valor=valor, **r))
        print(f"TESTE {parametro} = {valor}: AP={r['average_precision']:.4f} recall={r['recall']:.4f}", flush=True)
    pd.DataFrame(finais).to_csv(SAIDA / "variacao_teste_final.csv", index=False)
    pd.DataFrame(
        [
            dict(
                ruido_ap_sementes=ruido,
                semente_alternativa=SEMENTE_ALTERNATIVA,
                ap_referencia_semente_alternativa=alternativa["average_precision"],
            )
        ]
    ).to_csv(SAIDA / "variacao_ruido.csv", index=False)
    print("concluído", flush=True)


if __name__ == "__main__":
    main()
