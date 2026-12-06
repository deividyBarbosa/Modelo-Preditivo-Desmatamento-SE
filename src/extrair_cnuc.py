import sys
import zipfile

import geopandas as gpd
import pandas as pd

from src.config import CRS_TRABALHO, DADOS_PROCESSADOS, DADOS_RAW

DIR_CNUC = DADOS_RAW / "cnuc_2025_08"
ZIP_CNUC = DIR_CNUC / "shp_cnuc_2025_08.zip"
DIR_SHP = DIR_CNUC / "shp"
SAIDA = DADOS_PROCESSADOS / "uc_celula.parquet"
MARGEM_M = 100_000


def achar_coluna(df: pd.DataFrame, trechos: list[str]) -> str | None:
    for col in df.columns:
        nome = col.lower()
        if all(t in nome for t in trechos):
            return col
    return None


def carregar_ucs(estado: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if not list(DIR_SHP.rglob("*.shp")):
        DIR_SHP.mkdir(exist_ok=True)
        with zipfile.ZipFile(ZIP_CNUC) as z:
            z.extractall(DIR_SHP)
    arquivos = [a for a in DIR_SHP.rglob("*.shp") if "pontos" not in a.name]
    if len(arquivos) != 1:
        sys.exit(f"Esperado 1 shapefile de poligonos, achei: {[a.name for a in arquivos]}")
    print("Shapefile:", arquivos[0].name)
    ucs = gpd.read_file(arquivos[0], encoding="cp1252").to_crs(CRS_TRABALHO)
    ucs["geometry"] = ucs.geometry.make_valid()
    perto = estado.buffer(MARGEM_M).union_all()
    return ucs[ucs.intersects(perto)].reset_index(drop=True)


def main() -> None:
    municipios = gpd.read_file(DADOS_RAW / "municipios_se.gpkg")
    grid = gpd.read_file(DADOS_PROCESSADOS / "grid_1km.gpkg")[["cell_id", "geometry"]]

    ucs = carregar_ucs(municipios)
    print(f"UCs na regiao: {len(ucs)}")
    print("Colunas:", list(ucs.columns))
    col_grupo = achar_coluna(ucs, ["grupo"])
    if col_grupo is None:
        sys.exit("Coluna de grupo (protecao integral / uso sustentavel) nao encontrada")
    print(ucs[col_grupo].value_counts())

    integral = ucs[col_grupo].str.contains("integral", case=False, na=False)
    uniao_todas = ucs.geometry.union_all()
    uniao_integral = ucs[integral].geometry.union_all()

    area_cel = grid.geometry.area
    saida = grid[["cell_id"]].copy()
    saida["frac_uc"] = grid.geometry.intersection(uniao_todas).area / area_cel
    saida["frac_uc_integral"] = grid.geometry.intersection(uniao_integral).area / area_cel
    saida["dist_uc_m"] = grid.geometry.distance(uniao_todas)
    saida["dist_uc_integral_m"] = grid.geometry.distance(uniao_integral)
    saida = saida.sort_values("cell_id").reset_index(drop=True)

    saida.to_parquet(SAIDA, index=False)
    print(f"Salvo {SAIDA.name}: {len(saida)} celulas")
    print(f"Sem valor: {saida.isna().sum().to_dict()}")
    print(saida.drop(columns="cell_id").describe().round(2))
    print(
        f"Celulas com alguma UC: {(saida.frac_uc > 0).sum()} | com UC de protecao integral: {(saida.frac_uc_integral > 0).sum()}"
    )


if __name__ == "__main__":
    main()
