import argparse
import re
import time

import ee
import geopandas as gpd
import pandas as pd

from src.config import CRS_TRABALHO, DADOS_PROCESSADOS, DADOS_RAW

ASSET = (
    "projects/mapbiomas-public/assets/brazil/lulc/collection11/"
    "mapbiomas_brazil_collection11_deforestation_secondary_vegetation_v5"
)
CODIGOS = range(1, 8)
ESCALA_M = 30
CELULAS_POR_LOTE = 250
DIR_LOTES = DADOS_RAW / "mapbiomas_lotes"
SAIDA = DADOS_RAW / "mapbiomas_frac_celula_ano.parquet"


def bandas_por_ano(imagem: ee.Image) -> dict[int, str]:
    nomes = imagem.bandNames().getInfo()
    mapa = {}
    for nome in nomes:
        achado = re.search(r"(\d{4})$", nome)
        if achado:
            mapa[int(achado.group(1))] = nome
    if not mapa:
        raise RuntimeError(f"Nenhuma banda com ano no nome: {nomes[:5]}")
    return mapa


def imagem_fracoes(imagem: ee.Image, bandas: dict[int, str]) -> ee.Image:
    partes = []
    for ano, banda in bandas.items():
        b = imagem.select(banda)
        for c in CODIGOS:
            partes.append(b.eq(c).rename(f"c{c}_{ano}"))
    return ee.Image.cat(partes)


def celulas_para_fc(lote: gpd.GeoDataFrame) -> ee.FeatureCollection:
    feats = []
    for cell_id, geom in zip(lote["cell_id"], lote.geometry):
        coords = [list(p) for p in geom.exterior.coords]
        poligono = ee.Geometry.Polygon([coords], proj=CRS_TRABALHO, geodesic=False)
        feats.append(ee.Feature(poligono, {"cell_id": int(cell_id)}))
    return ee.FeatureCollection(feats)


def extrair_lote(img_fracoes: ee.Image, lote: gpd.GeoDataFrame) -> pd.DataFrame:
    fc = celulas_para_fc(lote)
    res = img_fracoes.reduceRegions(
        collection=fc, reducer=ee.Reducer.mean(), scale=ESCALA_M, crs=CRS_TRABALHO
    )
    registros = [f["properties"] for f in res.getInfo()["features"]]
    largo = pd.DataFrame(registros)
    longo = largo.melt(id_vars="cell_id", var_name="chave", value_name="fracao")
    partes = longo["chave"].str.extract(r"c(\d)_(\d{4})")
    longo["codigo"] = partes[0].astype("int8")
    longo["ano"] = partes[1].astype("int16")
    tabela = longo.pivot_table(index=["cell_id", "ano"], columns="codigo", values="fracao")
    tabela.columns = [f"c{c}" for c in tabela.columns]
    return tabela.reset_index()


def consolidar() -> pd.DataFrame:
    arquivos = sorted(DIR_LOTES.glob("lote_*.parquet"))
    df = pd.concat([pd.read_parquet(a) for a in arquivos], ignore_index=True)
    cols = [f"c{c}" for c in CODIGOS]
    df[cols] = df[cols].fillna(0.0)
    df["c_outros"] = (1.0 - df[cols].sum(axis=1)).clip(lower=0.0)
    return df.sort_values(["cell_id", "ano"]).reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Extrai fracoes MapBiomas por celula-ano")
    ap.add_argument("--projeto", required=True, help="ID do projeto no Google Cloud/GEE")
    ap.add_argument("--anos", type=int, nargs="*", help="restringe a estes anos (padrao: todos)")
    ap.add_argument("--limite-celulas", type=int, help="usa so as N primeiras celulas (teste)")
    ap.add_argument("--celulas-por-lote", type=int, default=CELULAS_POR_LOTE)
    args = ap.parse_args()

    ee.Initialize(project=args.projeto)

    imagem = ee.Image(ASSET)
    bandas = bandas_por_ano(imagem)
    if args.anos:
        bandas = {a: b for a, b in bandas.items() if a in args.anos}
    print(f"Anos: {min(bandas)}-{max(bandas)} ({len(bandas)} bandas)")
    img_fracoes = imagem_fracoes(imagem, bandas)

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
                tabela = extrair_lote(img_fracoes, lote)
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


if __name__ == "__main__":
    main()
