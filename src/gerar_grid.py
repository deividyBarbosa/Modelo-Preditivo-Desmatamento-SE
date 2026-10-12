"""Passos 1 e 2 do pipeline: malha municipal de SE e grid de 1x1 km em EPSG:31984."""
import geobr
import geopandas as gpd
import numpy as np
from shapely.geometry import box

from src.config import CRS_TRABALHO, DADOS_PROCESSADOS, DADOS_RAW, TAMANHO_CELULA_M


def baixar_municipios() -> gpd.GeoDataFrame:
    mun = geobr.read_municipality(code_muni="SE", year=2020)
    mun = mun.to_crs(CRS_TRABALHO)
    return mun[["code_muni", "name_muni", "geometry"]].reset_index(drop=True)


def gerar_grid(municipios: gpd.GeoDataFrame, lado: int = TAMANHO_CELULA_M) -> gpd.GeoDataFrame:
    xmin, ymin, xmax, ymax = municipios.total_bounds
    xs = np.arange(np.floor(xmin / lado) * lado, xmax, lado)
    ys = np.arange(np.floor(ymin / lado) * lado, ymax, lado)
    celulas = [box(x, y, x + lado, y + lado) for x in xs for y in ys]
    grid = gpd.GeoDataFrame(geometry=celulas, crs=municipios.crs)

    estado = municipios.union_all() if hasattr(municipios, "union_all") else municipios.unary_union
    grid = grid[grid.intersects(estado)].reset_index(drop=True)
    grid.insert(0, "cell_id", grid.index.astype("int32"))

    # municipio com maior area de sobreposicao com a celula
    sobrep = gpd.overlay(grid[["cell_id", "geometry"]], municipios, how="intersection")
    sobrep["area"] = sobrep.area
    dono = sobrep.sort_values("area", ascending=False).drop_duplicates("cell_id")
    grid = grid.merge(dono[["cell_id", "code_muni", "name_muni"]], on="cell_id", how="left")

    centro = grid.geometry.centroid
    grid["x"] = centro.x
    grid["y"] = centro.y
    return grid


def main() -> None:
    DADOS_RAW.mkdir(parents=True, exist_ok=True)
    DADOS_PROCESSADOS.mkdir(parents=True, exist_ok=True)

    municipios = baixar_municipios()
    municipios.to_file(DADOS_RAW / "municipios_se.gpkg", driver="GPKG")
    print(f"Municipios: {len(municipios)}")

    grid = gerar_grid(municipios)
    grid.to_file(DADOS_PROCESSADOS / "grid_1km.gpkg", driver="GPKG")
    print(f"Celulas: {len(grid)} | sem municipio: {grid['code_muni'].isna().sum()}")


if __name__ == "__main__":
    main()
