"""Factibilidad DA-331 - inspección del piloto Fernando de la Mora (Central).

Solo lee data/raw y data/processed/ine_cartografia; no escribe datos.
Uso:  python notebooks/01_factibilidad_piloto.py
"""
import glob
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from censo_py import PROCESSED, RAW  # noqa: E402

pd.set_option("display.width", 200, "display.max_columns", 30)
LBL = "11_fernando_de_la_mora"
DIST = "FERNANDO DE LA MORA"


def read_pages(layer):
    files = sorted(glob.glob(str(RAW / "geoserver" / layer / LBL / "*.geojson")))
    return pd.concat([gpd.read_file(f) for f in files], ignore_index=True).pipe(gpd.GeoDataFrame, crs=4326)


print("=" * 80, "\n1) Manzanas del .rar oficial (Manzanas_Central.shp)")
shp = gpd.read_file(PROCESSED / "ine_cartografia/11/11 CENTRAL/Manzanas_Central.shp")
print("CRS:", shp.crs, "| total Central:", len(shp))
print("Columnas:", list(shp.columns))
print(shp.drop(columns="geometry").head(3).to_string())
dist_col = next(c for c in shp.columns if "DIST" in c.upper() and "DESC" in c.upper())
shp_fdm = shp[shp[dist_col].str.upper().str.strip() == DIST]
print(f"Manzanas FdlM en .rar: {len(shp_fdm)}")

print("=" * 80, "\n2) Manzanas WFS (geonode:manzanas_censo2022)")
mz = read_pages("manzanas_censo2022")
print("Manzanas FdlM en WFS:", len(mz), "| claves únicas:", mz["clave"].nunique())
print(mz.drop(columns="geometry").head(3).to_string())
clave_col = next((c for c in shp.columns if c.upper() == "CLAVE"), None)
if clave_col:
    a, b = set(shp_fdm[clave_col].astype(str)), set(mz["clave"].astype(str))
    print(f"Claves .rar vs WFS -> comunes {len(a & b)}, solo .rar {len(a - b)}, solo WFS {len(b - a)}")

print("=" * 80, "\n3) Puntos de viviendas (geonode:viviendas_central)")
vv = read_pages("viviendas_central")
print("Puntos:", len(vv), "| ogc_fid únicos:", vv["ogc_fid"].nunique(),
      "| geometrías duplicadas:", vv.geometry.to_wkb().duplicated().sum())
print(vv.drop(columns="geometry").head(3).to_string())

j = gpd.sjoin(vv[["ogc_fid", "bar_loc", "geometry"]].to_crs(32721),
              mz[["clave", "bar_loc", "geometry"]].to_crs(32721), how="left", predicate="within")
print(f"Puntos dentro de una manzana: {j['clave'].notna().sum()} / {len(vv)} "
      f"({j['clave'].notna().mean():.1%}); en >1 manzana: {j['ogc_fid'].duplicated().sum()}")
print("Coincide barrio del punto con barrio de la manzana:",
      f"{(j['bar_loc_left'] == j['bar_loc_right']).mean():.1%}")
por_mz = j.groupby("clave").size()
print(f"Manzanas con >=1 vivienda: {len(por_mz)} / {len(mz)}; viviendas por manzana: "
      f"mediana {por_mz.median():.0f}, máx {por_mz.max()}")

print("=" * 80, "\n4) Indicadores por barrio (geonode:barloc_absoluto_16_12_25)")
bl = read_pages("barloc_absoluto_16_12_25")
cols = ["cod_bar_lo", "barrio"] + [c for c in bl.columns if c.startswith(("pob", "hog"))][:8] + \
       [c for c in bl.columns if c.startswith("viv")][:6]
print(bl[cols].to_string())
print("Totales distrito:", bl[[c for c in bl.columns if c.startswith(("pob", "hog", "viv"))]]
      .select_dtypes("number").sum().head(30).to_dict())

print("=" * 80, "\n5) Puntos por barrio vs columnas viv* del barrio")
pts = vv.groupby("bar_loc").size().rename("puntos")
cmp = bl.set_index(bl["cod_bar_lo"].astype(str).str[-3:])[["barrio"] + [c for c in bl.columns if c.startswith("viv")][:6]]
print(cmp.join(pts, how="outer").to_string())
