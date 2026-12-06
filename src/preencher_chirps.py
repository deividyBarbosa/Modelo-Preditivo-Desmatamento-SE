import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from src.config import DADOS_PROCESSADOS, DADOS_RAW


def preencher_ano(valores: pd.Series, xy: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    tem = valores.notna().to_numpy()
    arvore = cKDTree(xy.to_numpy()[tem])
    _, idx = arvore.query(xy.to_numpy()[~tem])
    preenchido = valores.copy()
    preenchido[~tem] = valores[tem].to_numpy()[idx]
    return preenchido, pd.Series(~tem, index=valores.index)


def main() -> None:
    grid = gpd.read_file(DADOS_PROCESSADOS / "grid_1km.gpkg")[["cell_id", "x", "y"]]
    chirps = pd.read_parquet(DADOS_RAW / "chirps_celula_ano.parquet")

    anos = np.sort(chirps["ano"].unique())
    base = pd.MultiIndex.from_product([grid["cell_id"], anos], names=["cell_id", "ano"])
    completo = chirps.set_index(["cell_id", "ano"]).reindex(base).reset_index()
    completo = completo.merge(grid, on="cell_id", how="left")

    partes = []
    for ano, parte in completo.groupby("ano"):
        parte = parte.set_index("cell_id")
        valores, imputada = preencher_ano(parte["precip_mm"], parte[["x", "y"]])
        partes.append(
            pd.DataFrame(
                {
                    "cell_id": parte.index,
                    "ano": ano,
                    "precip_mm": valores.to_numpy(),
                    "precip_imputada": imputada.to_numpy(),
                }
            )
        )
    saida = pd.concat(partes, ignore_index=True).sort_values(["cell_id", "ano"])
    saida["ano"] = saida["ano"].astype("int16")

    destino = DADOS_PROCESSADOS / "chirps_celula_ano.parquet"
    saida.to_parquet(destino, index=False)
    print(f"Salvo {destino.name}: {len(saida)} linhas, {saida['cell_id'].nunique()} celulas")
    print(f"Imputadas: {saida['precip_imputada'].sum()} ({saida['precip_imputada'].mean():.1%})")
    print(f"Nulos restantes: {saida['precip_mm'].isna().sum()}")


if __name__ == "__main__":
    main()
