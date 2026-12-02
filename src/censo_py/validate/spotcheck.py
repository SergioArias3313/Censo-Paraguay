"""Auditoría independiente de un barrio: lo vuelve a pedir AHORA al INE y lo compara
con el entregable. No usa data/raw ni el código de extracción, solo requests directo.

Uso:  python -m censo_py.validate.spotcheck 1103014
      python -m censo_py.validate.spotcheck 1103014 --url   (solo imprime las URLs para abrirlas en el navegador)
"""
from __future__ import annotations

import argparse
import sys
import time

import geopandas as gpd
import pandas as pd
import pyogrio
import requests
from shapely.geometry import shape

from censo_py import load_config
from censo_py.process.build import GPKG
from censo_py.process.estimate import diccionario


def wfs_url(base: str, layer: str, cql: str, props: str | None = None) -> str:
    p = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": layer,
         "outputFormat": "application/json", "srsName": "EPSG:4326", "CQL_FILTER": cql}
    if props:
        p["propertyName"] = props
    return requests.Request("GET", base, params=p).prepare().url


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cod_barrio", help="código INE de 7 dígitos, p. ej. 1103014")
    ap.add_argument("--url", action="store_true", help="solo mostrar las URLs consultadas")
    a = ap.parse_args(argv)
    c = a.cod_barrio.zfill(7)
    cfg = load_config()
    base, L = cfg["ine_geoserver"]["wfs_url"], cfg["ine_geoserver"]["layers"]
    dep, dis, bar = c[:2], c[2:4], c[4:]
    b_out = pyogrio.read_dataframe(GPKG, "barrios_oficial", where=f"cod_barrio='{c}'")
    if b_out.empty:
        sys.exit(f"El barrio {c} no está en el entregable.")
    # En el servidor el campo del código INE se llama "cÓdigo" (con tilde) y cod_dis/cod_bar_lo
    # pueden venir sin ceros, así que se filtra por departamento + nombre y luego por código.
    name = b_out.at[0, "barrio"].replace("'", "''")
    urls = {
        "barrio": wfs_url(base, L["barloc_indicadores"], f"cod_dep='{dep}' AND barrio='{name}'"),
        "viviendas": wfs_url(base, L["viviendas"][dep], f"distrito='{dis}' AND bar_loc='{bar}'",
                             "ogc_fid,dpto,distrito,bar_loc,geometry"),
    }
    if a.url:
        for k, u in urls.items():
            print(f"{k}:\n  {u}\n")
        return

    s = requests.Session(); s.headers["User-Agent"] = cfg["http"]["user_agent"]
    print(f"Consultando al INE en vivo para el barrio {c} ({b_out.at[0, 'barrio']}, {b_out.at[0, 'distrito']})...")
    fb = s.get(urls["barrio"], timeout=120).json()["features"]
    time.sleep(cfg["http"]["min_interval_s"])
    fv = s.get(urls["viviendas"], timeout=300).json()["features"]
    live = next((f["properties"] for f in fb
                 if str(f["properties"].get("cod_dis")).zfill(2) == dis
                 and str(f["properties"].get("cod_bar_lo")).zfill(3) == bar), None)
    if live is None:
        sys.exit("El INE no devolvió ese barrio (¿cambió el servicio?).")

    d = diccionario(); conf = d[d["estado"] == "confirmado"]
    rows = [{"variable": r.nombre_salida, "INE en vivo": live.get(r.campo),
             "entregable (barrios_oficial)": b_out.at[0, r.nombre_salida]} for r in conf.itertuples()]
    t = pd.DataFrame(rows)
    t["coincide"] = [(pd.isna(x) and pd.isna(y)) or (pd.notna(x) and pd.notna(y) and abs(float(x) - float(y)) < 1e-6)
                     for x, y in zip(t["INE en vivo"], t["entregable (barrios_oficial)"])]
    print("\n1) Cifras oficiales del barrio"); print(t.to_string(index=False))

    m = gpd.read_file(GPKG, layer="manzanas_estimacion", where=f"cod_barrio='{c}'")
    r = pyogrio.read_dataframe(GPKG, "barrios_resto", read_geometry=False, where=f"cod_barrio='{c}'")
    pts = gpd.GeoDataFrame(geometry=[shape(f["geometry"]) for f in fv], crs=4326)
    inside = gpd.sjoin(pts, m[["clave", "geometry"]], predicate="within", how="inner").groupby("clave").size()
    cmp = m[["clave", "n_viv_puntos"]].assign(puntos_en_vivo=m["clave"].map(inside).fillna(0).astype(int))
    print(f"\n2) Puntos de viviendas: INE en vivo {len(pts)} | entregable (puntos_barrio) "
          f"{int(m['puntos_barrio'].iloc[0]) if len(m) else 'sin manzanas'}")
    diff = cmp[cmp["n_viv_puntos"] != cmp["puntos_en_vivo"]]
    print(f"   Manzanas con conteo distinto: {len(diff)} de {len(cmp)}")
    if len(diff):
        print(diff.head(20).to_string(index=False))

    if len(m):
        tot = m["est_pob_total"].sum() + (r["resto_pob_total"].iloc[0] if len(r) else 0)
        print(f"\n3) Reparto: manzanas {m['est_pob_total'].sum():.2f} + resto "
              f"{(r['resto_pob_total'].iloc[0] if len(r) else 0):.2f} = {tot:.2f} | oficial {live.get('pob1')}")
    ok = t["coincide"].all() and diff.empty
    print("\nRESULTADO:", "OK, el entregable coincide con lo que publica hoy el INE" if ok
          else "HAY DIFERENCIAS (revisar arriba)")


if __name__ == "__main__":
    main()
