import argparse
import time

import ee
import geopandas as gpd
import pandas as pd

from src.config import CRS_TRABALHO, DADOS_PROCESSADOS, DADOS_RAW
from src.extrair_mapbiomas import celulas_para_fc

ASSET = "USGS/SRTMGL1_003"
ESCALA_M = 30
CELULAS_POR_LOTE = 1000
DIR_LOTES = DADOS_RAW / "srtm_lotes"
SAIDA = DADOS_RAW / "srtm_celula.parquet"


def imagem_terreno() -> ee.Image:
    elevacao = ee.Image(ASSET).select("elevation")
    declividade = ee.Terrain.slope(elevacao)
    return ee.Image.cat(
        [
            elevacao.rename("elevacao_m"),
            declividade.rename("declividade_graus"),
        ]
    )


def extrair_lote(img: ee.Image, lote: gpd.GeoDataFrame) -> pd.DataFrame:
    fc = celulas_para_fc(lote)
    res = img.reduceRegions(collection=fc, reducer=ee.Reducer.mean(), scale=ESCALA_M, crs=CRS_TRABALHO)
    registros = [f["properties"] for f in res.getInfo()["features"]]
    return pd.DataFrame(registros)


def main() -> None:
    ap = argparse.ArgumentParser(description="Extrai elevacao e declividade SRTM por celula")
    ap.add_argument("--projeto", required=True, help="ID do projeto no Google Cloud/GEE")
    ap.add_argument("--limite-celulas", type=int, help="usa so as N primeiras celulas (teste)")
    ap.add_argument("--celulas-por-lote", type=int, default=CELULAS_POR_LOTE)
    args = ap.parse_args()

    ee.Initialize(project=args.projeto)
    img = imagem_terreno()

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
        lote = grid.iloc[i * n : (i + 1) * n]
        inicio = time.time()
        for tentativa in range(3):
            try:
                tabela = extrair_lote(img, lote)
                break
            except ee.EEException as erro:
                print(f"  lote {i}: tentativa {tentativa + 1} falhou ({erro})")
                time.sleep(10 * (tentativa + 1))
        else:
            raise RuntimeError(f"Lote {i} falhou apos 3 tentativas")
        tabela.to_parquet(destino, index=False)
        print(f"lote {i + 1}/{total} ok ({len(lote)} celulas, {time.time() - inicio:.0f}s)")

    arquivos = sorted(DIR_LOTES.glob("lote_*.parquet"))
    df = pd.concat([pd.read_parquet(a) for a in arquivos], ignore_index=True)
    df = df.sort_values("cell_id").reset_index(drop=True)
    df.to_parquet(SAIDA, index=False)
    print(f"Salvo {SAIDA.name}: {len(df)} celulas")
    print(
        f"Sem valor: {df['elevacao_m'].isna().sum()} (elevacao) | {df['declividade_graus'].isna().sum()} (declividade)"
    )
    print(df[["elevacao_m", "declividade_graus"]].describe().round(1))


if __name__ == "__main__":
    main()
