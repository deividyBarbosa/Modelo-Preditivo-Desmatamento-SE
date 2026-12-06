import geopandas as gpd
import numpy as np
import pandas as pd

from src.config import (
    ANO_INICIO_FEATURES,
    DADOS_PROCESSADOS,
    DADOS_RAW,
    JANELA_HISTORICO_ANOS,
    LIMIAR_VEGETACAO_NATIVA,
    TAMANHO_CELULA_M,
)

ANO_FIM = 2024
VIZINHOS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
CHAVE_I = 100_000
SAIDA = DADOS_PROCESSADOS / "tabela_celula_ano.parquet"
FEATURES_TABELA = [
    "veg_t1",
    "sup_media_3a",
    "anos_sup_3a",
    "viz_sup_t1",
    "precip_t1",
    "elevacao_m",
    "declividade_graus",
    "dist_estrada_m",
    "frac_uc",
    "frac_uc_integral",
    "dist_uc_m",
    "dist_uc_integral_m",
]


def indice_vizinhos(grid: pd.DataFrame, cell_ids: np.ndarray) -> np.ndarray:
    g = grid.set_index("cell_id").loc[cell_ids]
    i = np.round((g["x"] - g["x"].min()) / TAMANHO_CELULA_M).astype(int).to_numpy()
    j = np.round((g["y"] - g["y"].min()) / TAMANHO_CELULA_M).astype(int).to_numpy()
    chaves = pd.Index(i * CHAVE_I + j)
    n = len(cell_ids)
    viz = np.empty((n, len(VIZINHOS)), dtype=np.int64)
    for k, (di, dj) in enumerate(VIZINHOS):
        pos = chaves.get_indexer((i + di) * CHAVE_I + (j + dj))
        viz[:, k] = np.where(pos < 0, n, pos)
    return viz


def matriz(df: pd.DataFrame, valor: str, cell_ids: np.ndarray, anos: np.ndarray) -> np.ndarray:
    return df.pivot(index="cell_id", columns="ano", values=valor).loc[cell_ids, anos].to_numpy()


def carregar() -> dict:
    return dict(
        grid=gpd.read_file(DADOS_PROCESSADOS / "grid_1km.gpkg")[["cell_id", "code_muni", "name_muni", "x", "y"]],
        mb=pd.read_parquet(DADOS_RAW / "mapbiomas_frac_celula_ano.parquet"),
        chirps=pd.read_parquet(DADOS_PROCESSADOS / "chirps_celula_ano.parquet"),
        srtm=pd.read_parquet(DADOS_RAW / "srtm_celula.parquet"),
        estrada=pd.read_parquet(DADOS_PROCESSADOS / "dist_estrada.parquet"),
        uc=pd.read_parquet(DADOS_PROCESSADOS / "uc_celula.parquet"),
    )


def construir(grid, mb, chirps, srtm, estrada, uc) -> dict:
    mb = mb[mb["ano"] <= ANO_FIM]
    sem_mapbiomas = sorted(set(grid["cell_id"]) - set(mb["cell_id"]))

    cell_ids = np.sort(mb["cell_id"].unique())
    anos = np.sort(mb["ano"].unique())
    mb = mb.assign(veg=mb["c2"] + mb["c3"], sup=mb["c4"] + mb["c6"])

    veg = matriz(mb, "veg", cell_ids, anos)
    sup = matriz(mb, "sup", cell_ids, anos)
    precip = matriz(chirps, "precip_mm", cell_ids, anos)
    imput = matriz(chirps.assign(f=chirps["precip_imputada"].astype(float)), "f", cell_ids, anos)

    viz = indice_vizinhos(grid, cell_ids)
    n = len(cell_ids)
    sup_pad = np.vstack([sup, np.zeros((1, sup.shape[1]))])
    n_viz = (viz < n).sum(axis=1)

    partes = []
    for k, ano in enumerate(anos):
        if ano < ANO_INICIO_FEATURES:
            continue
        janela = sup[:, k - JANELA_HISTORICO_ANOS : k]
        soma_viz = sup_pad[viz, k - 1].sum(axis=1)
        partes.append(
            pd.DataFrame(
                {
                    "cell_id": cell_ids,
                    "ano": np.int16(ano),
                    "alvo": (sup[:, k] > 1e-9).astype("int8"),
                    "alvo_area_ha": sup[:, k] * (TAMANHO_CELULA_M**2) / 1e4,
                    "veg_t1": veg[:, k - 1],
                    "sup_media_3a": janela.mean(axis=1),
                    "anos_sup_3a": (janela > 1e-9).sum(axis=1).astype("int8"),
                    "viz_sup_t1": np.divide(soma_viz, n_viz, out=np.zeros(n), where=n_viz > 0),
                    "precip_t1": precip[:, k - 1],
                    "precip_imputada_t1": imput[:, k - 1] > 0.5,
                }
            )
        )
    tabela = pd.concat(partes, ignore_index=True)

    tabela = tabela.merge(grid, on="cell_id", how="left")
    tabela = tabela.merge(srtm, on="cell_id", how="left")
    tabela = tabela.merge(estrada, on="cell_id", how="left")
    tabela = tabela.merge(uc, on="cell_id", how="left")
    tabela["elevacao_m"] = tabela["elevacao_m"].clip(lower=0)

    total = len(tabela)
    assert not tabela.duplicated(["cell_id", "ano"]).any(), "duplicatas (cell_id, ano)"
    elegivel = tabela["veg_t1"] >= LIMIAR_VEGETACAO_NATIVA
    tabela = tabela[elegivel].reset_index(drop=True)

    nulos = tabela[FEATURES_TABELA].isna().sum()
    assert nulos.sum() == 0, f"nulos nas features:\n{nulos[nulos > 0]}"

    float_cols = tabela.select_dtypes("float64").columns
    tabela[float_cols] = tabela[float_cols].astype("float32")
    return dict(tabela=tabela, total=total, n_celulas=n, anos=anos, sem_mapbiomas=sem_mapbiomas)


def main() -> None:
    r = construir(**carregar())
    tabela, anos = r["tabela"], r["anos"]
    print(f"Celulas sem dado no MapBiomas (removidas): {r['sem_mapbiomas']}")
    tabela.to_parquet(SAIDA, index=False)

    print(f"Celulas: {r['n_celulas']} | anos {anos[anos >= ANO_INICIO_FEATURES].min()}-{anos.max()}")
    print(f"Linhas antes da elegibilidade: {r['total']}")
    print(f"Linhas elegiveis (veg_t1 >= {LIMIAR_VEGETACAO_NATIVA:.0%}): {len(tabela)} ({len(tabela) / r['total']:.1%})")
    print(f"Salvo {SAIDA.name}: {tabela.shape}")
    print(f"Prevalencia do alvo (elegiveis): {tabela['alvo'].mean():.2%} | positivos: {int(tabela['alvo'].sum())}")
    print(tabela.groupby("ano")["alvo"].agg(["mean", "sum"]).round(4).iloc[[0, 1, 10, 20, 30, -3, -2, -1]])


if __name__ == "__main__":
    main()
