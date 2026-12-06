import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance

from src.avaliar_baseline import FEATURES, PARAMETROS, RELATORIOS
from src.config import ANO_FIM_TREINO, ANOS_TESTE, DADOS_PROCESSADOS, SEMENTE

REPETICOES = 5


def main() -> None:
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    tabela = tabela.sort_values(["cell_id", "ano"]).reset_index(drop=True)
    treino = tabela[tabela["ano"] <= ANO_FIM_TREINO]
    teste = tabela[tabela["ano"].isin(ANOS_TESTE)]

    modelo = RandomForestClassifier(**PARAMETROS).fit(treino[FEATURES], treino["alvo"])
    r = permutation_importance(
        modelo,
        teste[FEATURES],
        teste["alvo"],
        scoring="average_precision",
        n_repeats=REPETICOES,
        random_state=SEMENTE,
        n_jobs=2,
    )
    saida = pd.DataFrame(
        {
            "variavel": FEATURES,
            "queda_ap": r.importances_mean,
            "desvio": r.importances_std,
            "importancia_arvores": modelo.feature_importances_,
        }
    ).sort_values("queda_ap", ascending=False)
    saida.to_csv(RELATORIOS / "importancia_variaveis.csv", index=False)
    print(saida.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
