"""Demonstra inferência com o baseline temporal já treinado, sem reajustá-lo."""

import argparse
import json

import joblib
import pandas as pd

from src.config import ANOS_TESTE, DADOS_PROCESSADOS


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ano", type=int, choices=ANOS_TESTE, default=2024)
    ap.add_argument("--limite", type=int, default=5)
    args = ap.parse_args()
    if args.limite < 1:
        ap.error("--limite precisa ser positivo")
    base = DADOS_PROCESSADOS / "checkin3"
    artefato = joblib.load(base / "random_forest_temporal.joblib")
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    amostra = tabela[tabela.ano.eq(args.ano)].sort_values("cell_id").head(args.limite)
    if amostra.empty:
        raise ValueError("Sem dados para demonstração")
    modelo, features = artefato["modelo"], artefato["features"]
    prob = modelo.predict_proba(amostra[features])[:, list(modelo.classes_).index(1)]
    saida = amostra[["cell_id", "ano", "name_muni"]].copy()
    saida["escore_supressao"] = prob
    saida["classe_prevista"] = modelo.predict(amostra[features])
    print(json.dumps(saida.to_dict("records"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
