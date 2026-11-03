import numpy as np
import pandas as pd

from src.avaliar_baseline import RELATORIOS, metricas
from src.config import ANOS_TESTE, DADOS_PROCESSADOS, DADOS_RAW

LIMITE_PIXEL = 1e-9


def supressao_ano_anterior(tabela: pd.DataFrame) -> pd.Series:
    mb = pd.read_parquet(DADOS_RAW / "mapbiomas_frac_celula_ano.parquet", columns=["cell_id", "ano", "c4", "c6"])
    mb["sup_t1"] = ((mb["c4"] + mb["c6"]) > LIMITE_PIXEL).astype("int8")
    mb["ano"] = mb["ano"] + 1
    unido = tabela[["cell_id", "ano"]].merge(mb[["cell_id", "ano", "sup_t1"]], on=["cell_id", "ano"], how="left")
    if unido["sup_t1"].isna().any():
        raise ValueError("Linhas sem supressao do ano anterior no MapBiomas")
    return unido["sup_t1"].to_numpy()


def main() -> None:
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    grupos = pd.read_csv(RELATORIOS / "municipios_grupos.csv").set_index("code_muni")["grupo"]
    teste = tabela[tabela["ano"].isin(ANOS_TESTE)].copy()
    teste["pred"] = supressao_ano_anterior(teste)
    teste["grupo"] = teste["code_muni"].map(grupos)

    cenarios = [("temporal", teste)]
    cenarios += [(f"espacial_grupo_{g}", teste[teste["grupo"] == g]) for g in range(1, 6)]
    linhas = []
    for nome, parte in cenarios:
        m = metricas(parte["alvo"], parte["pred"].astype(float), parte["pred"])
        m.pop("matriz_confusao")
        linhas.append(dict(cenario=nome, modelo="persistencia", **m))
    persistencia = pd.DataFrame(linhas)
    persistencia.to_csv(RELATORIOS / "metricas_persistencia.csv", index=False)

    ref = pd.read_csv(RELATORIOS / "metricas.csv")
    ref = ref[ref["modelo"].isin(["trivial", "random_forest"])]
    ref = ref[ref["cenario"] != "espacial_agregado"]
    comp = pd.concat([ref, persistencia], ignore_index=True)
    colunas = ["average_precision", "recall", "precisao", "f1"]
    tabela_comp = comp.pivot(index="cenario", columns="modelo", values=colunas).round(3)
    for c in colunas:
        print(f"\n{c}")
        print(tabela_comp[c][["trivial", "persistencia", "random_forest"]].to_string())
    print("\nSalvo", RELATORIOS / "metricas_persistencia.csv")


if __name__ == "__main__":
    main()
