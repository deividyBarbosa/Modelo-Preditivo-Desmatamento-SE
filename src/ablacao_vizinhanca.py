import time

import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from src.avaliar_baseline import FEATURES, PARAMETROS, RELATORIOS, metricas
from src.config import ANO_FIM_TREINO, ANOS_TESTE, DADOS_PROCESSADOS

SEMENTES = [42, 7]
VARIANTES = {
    "completo": FEATURES,
    "sem_vizinhanca": [f for f in FEATURES if f != "viz_sup_t1"],
}


def main() -> None:
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    treino = tabela[tabela["ano"] <= ANO_FIM_TREINO]
    teste = tabela[tabela["ano"].isin(ANOS_TESTE)]
    print(f"treino={len(treino)} teste={len(teste)}", flush=True)

    linhas = []
    for semente in SEMENTES:
        for nome, cols in VARIANTES.items():
            inicio = time.perf_counter()
            modelo = RandomForestClassifier(**{**PARAMETROS, "random_state": semente})
            modelo.fit(treino[cols], treino["alvo"])
            prob = modelo.predict_proba(teste[cols])[:, 1]
            pred = modelo.predict(teste[cols])
            m = metricas(teste["alvo"], prob, pred)
            m.pop("matriz_confusao")
            linhas.append(dict(variante=nome, semente=semente, n_features=len(cols), **m))
            print(
                f"{nome} semente={semente}: AP={m['average_precision']:.4f} "
                f"recall={m['recall']:.4f} ({time.perf_counter() - inicio:.0f}s)",
                flush=True,
            )

    resultado = pd.DataFrame(linhas)
    resultado.to_csv(RELATORIOS / "ablacao_vizinhanca.csv", index=False)
    cols = ["average_precision", "recall", "precisao", "f1"]
    print(resultado.pivot(index="semente", columns="variante", values=cols).round(4).to_string())
    print(resultado.groupby("variante")[cols].mean().round(4).to_string())


if __name__ == "__main__":
    main()
