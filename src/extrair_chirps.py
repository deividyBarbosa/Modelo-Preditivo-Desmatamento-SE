import argparse
import time

import ee
import geopandas as gpd
import pandas as pd

from src.config import CRS_TRABALHO, DADOS_PROCESSADOS, DADOS_RAW
from src.extrair_mapbiomas import celulas_para_fc

COLECAO = "UCSB-CHG/CHIRPS/DAILY"
BANDA = "precipitation"
ESCALA_M = 5566
ANO_INICIO = 1987
ANO_FIM = 2025
CELULAS_POR_LOTE = 500
DIR_LOTES = DADOS_RAW / "chirps_lotes"
SAIDA = DADOS_RAW / "chirps_celula_ano.parquet"


def imagem_anual(anos: list[int]) -> ee.Image:
    diario = ee.ImageCollection(COLECAO).select(BANDA)
    partes = []
    for ano in anos:
        soma = diario.filterDate(f"{ano}-01-01", f"{ano + 1}-01-01").sum()
        partes.append(soma.rename(f"p_{ano}"))
    return ee.Image.cat(partes)


def extrair_lote(img_anual: ee.Image, lote: gpd.GeoDataFrame) -> pd.DataFrame:
    fc = celulas_para_fc(lote)
    res = img_anual.reduceRegions(
        collection=fc, reducer=ee.Reducer.mean(), scale=ESCALA_M, crs=CRS_TRABALHO
    )
    registros = [f["properties"] for f in res.getInfo()["features"]]
    largo = pd.DataFrame(registros)
    longo = largo.melt(id_vars="cell_id", var_name="chave", value_name="precip_mm")
    longo["ano"] = longo["chave"].str.extract(r"p_(\d{4})")[0].astype("int16")
    return longo[["cell_id", "ano", "precip_mm"]]


def consolidar() -> pd.DataFrame:
    arquivos = sorted(DIR_LOTES.glob("lote_*.parquet"))
    df = pd.concat([pd.read_parquet(a) for a in arquivos], ignore_index=True)
    return df.sort_values(["cell_id", "ano"]).reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Extrai precipitacao anual CHIRPS por celula")
    ap.add_argument("--projeto", required=True, help="ID do projeto no Google Cloud/GEE")
    ap.add_argument("--anos", type=int, nargs="*", help="restringe a estes anos (padrao: todos)")
    ap.add_argument("--limite-celulas", type=int, help="usa so as N primeiras celulas (teste)")
    ap.add_argument("--celulas-por-lote", type=int, default=CELULAS_POR_LOTE)
    args = ap.parse_args()

    ee.Initialize(project=args.projeto)

    anos = args.anos or list(range(ANO_INICIO, ANO_FIM + 1))
    print(f"Anos: {min(anos)}-{max(anos)} ({len(anos)})")
    img_anual = imagem_anual(anos)

    grid = gpd.read_file(DADOS_PROCESSADOS / "grid_1km.gpkg")[["cell_id", "geometry"]]
    if args.limite_celulas:
        grid = grid.head(args.limite_celulas)

    DIR_LOTES.mkdir(parents=True, exist_ok=True)
    n = args.celulas_por_lote
    total = (len(grid) + n - 1) // n
    for i in range(total):
        destino = DIR_LOTES / f"lote_{i:04d}.parquet"
        if destino.exists():
            continue
        lote = grid.iloc[i * n:(i + 1) * n]
        inicio = time.time()
        for tentativa in range(3):
            try:
                tabela = extrair_lote(img_anual, lote)
                break
            except ee.EEException as erro:
                print(f"  lote {i}: tentativa {tentativa + 1} falhou ({erro})")
                time.sleep(10 * (tentativa + 1))
        else:
            raise RuntimeError(f"Lote {i} falhou apos 3 tentativas")
        tabela.to_parquet(destino, index=False)
        print(f"lote {i + 1}/{total} ok ({len(lote)} celulas, {time.time() - inicio:.0f}s)")

    df = consolidar()
    df.to_parquet(SAIDA, index=False)
    print(f"Salvo {SAIDA.name}: {len(df)} linhas, {df['cell_id'].nunique()} celulas")
    print(f"precip_mm: min {df.precip_mm.min():.0f} | media {df.precip_mm.mean():.0f} | max {df.precip_mm.max():.0f}")


if __name__ == "__main__":
    main()
