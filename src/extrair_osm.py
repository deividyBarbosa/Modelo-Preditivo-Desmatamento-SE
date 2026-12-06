import geopandas as gpd
import pyogrio

from src.config import CRS_GEOBR, CRS_TRABALHO, DADOS_PROCESSADOS, DADOS_RAW

TIPOS_VIA = [
    "motorway",
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "unclassified",
    "residential",
    "service",
    "track",
    "living_street",
    "motorway_link",
    "trunk_link",
    "primary_link",
    "secondary_link",
    "tertiary_link",
]
MARGEM_M = 5000
PBF = DADOS_RAW / "osm_geofabrik" / "nordeste-latest.osm.pbf"
ESTRADAS = DADOS_RAW / "osm_estradas.gpkg"
SAIDA = DADOS_PROCESSADOS / "dist_estrada.parquet"


def ler_estradas() -> gpd.GeoDataFrame:
    municipios = gpd.read_file(DADOS_RAW / "municipios_se.gpkg")
    area = municipios.union_all().buffer(MARGEM_M)
    bbox = tuple(gpd.GeoSeries([area], crs=CRS_TRABALHO).to_crs(CRS_GEOBR).total_bounds)
    tipos = ", ".join(f"'{t}'" for t in TIPOS_VIA)
    vias = pyogrio.read_dataframe(
        PBF,
        layer="lines",
        bbox=bbox,
        where=f"highway IN ({tipos})",
        columns=["highway"],
    )
    return vias.to_crs(CRS_TRABALHO)


def main() -> None:
    if ESTRADAS.exists():
        vias = gpd.read_file(ESTRADAS)
    else:
        vias = ler_estradas()
        vias.to_file(ESTRADAS, driver="GPKG")
    print(f"Vias: {len(vias)}")
    print(vias["highway"].value_counts().head(10))

    grid = gpd.read_file(DADOS_PROCESSADOS / "grid_1km.gpkg")[["cell_id", "geometry"]]
    centros = grid.copy()
    centros["geometry"] = grid.geometry.centroid
    perto = gpd.sjoin_nearest(centros, vias[["geometry"]], how="left", distance_col="dist_estrada_m")
    perto = perto.drop_duplicates("cell_id")
    saida = perto[["cell_id", "dist_estrada_m"]].sort_values("cell_id").reset_index(drop=True)

    saida.to_parquet(SAIDA, index=False)
    print(f"Salvo {SAIDA.name}: {len(saida)} celulas")
    print(f"Sem valor: {saida['dist_estrada_m'].isna().sum()}")
    print(saida["dist_estrada_m"].describe().round(0))


if __name__ == "__main__":
    main()
