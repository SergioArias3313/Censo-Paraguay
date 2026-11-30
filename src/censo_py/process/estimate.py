"""ESTIMACIÓN de variables censales por manzana (DA-332, opción A aprobada el 30/11/2026).

Método (reparto proporcional, también llamado "dasimetría"):
  Para cada barrio/localidad b y cada manzana m de b:
      proporcion_m = puntos de viviendas del INE dentro de m (con código de barrio = b)
                     / total de puntos de viviendas del INE con código de barrio = b
      est_X_m      = X_b (cifra oficial del barrio) * proporcion_m
  El denominador incluye los puntos que caen fuera de cualquier manzana (vivienda rural
  dispersa). Esa parte queda en la tabla "barrios_resto", de modo que:
      suma de est_X_m en las manzanas de b + resto_X_b = X_b (oficial), exacto.
Solo se reparten conteos con definición confirmada (config/diccionario_barloc.csv, se_estima=si).
"""
from __future__ import annotations

import logging

import geopandas as gpd
import pandas as pd

from censo_py import ROOT

log = logging.getLogger("censo_py.estimate")


def diccionario() -> pd.DataFrame:
    return pd.read_csv(ROOT / "config" / "diccionario_barloc.csv", dtype=str)


def assign_points(viv: gpd.GeoDataFrame, mz: gpd.GeoDataFrame) -> tuple[pd.DataFrame, dict]:
    """Asigna cada punto a la manzana que lo contiene, si es de su mismo barrio."""
    j = gpd.sjoin(viv[["cod_barrio", "geometry"]], mz[["clave", "geometry"]],
                  how="left", predicate="within")
    n_multi = int(j.index.duplicated().sum())
    j = j[~j.index.duplicated(keep="first")]
    j["en_manzana"] = j["clave"].notna() & (j["clave"].str[:7] == j["cod_barrio"])
    stats = {
        "puntos": len(j),
        "puntos_en_manzana_mismo_barrio": int(j["en_manzana"].sum()),
        "puntos_en_manzana_otro_barrio": int((j["clave"].notna() & ~j["en_manzana"]).sum()),
        "puntos_fuera_de_manzana": int(j["clave"].isna().sum()),
        "puntos_en_mas_de_una_manzana": n_multi,
    }
    log.info("Asignación de puntos: %s", stats)
    return pd.DataFrame(j.drop(columns=["geometry", "index_right"])), stats


def estimate(mz: gpd.GeoDataFrame, viv: gpd.GeoDataFrame, barrios: gpd.GeoDataFrame):
    d = diccionario()
    est = d[d["se_estima"] == "si"]
    src_cols, out_cols = list(est["campo"]), list(est["nombre_salida"])

    pts, stats = assign_points(viv, mz)
    total_b = pts.groupby("cod_barrio").size().rename("puntos_barrio")
    in_mz = pts[pts["en_manzana"]].groupby("clave").size().rename("n_viv_puntos")

    vals = barrios.set_index("cod_barrio")[src_cols].astype(float)
    vals.columns = out_cols

    m = mz.copy()
    m["cod_barrio"] = m["clave"].str[:7]
    m["n_viv_puntos"] = m["clave"].map(in_mz).fillna(0).astype(int)
    m["puntos_barrio"] = m["cod_barrio"].map(total_b).fillna(0).astype(int)
    m["proporcion_barrio"] = (m["n_viv_puntos"] / m["puntos_barrio"]).where(m["puntos_barrio"] > 0)
    v = vals.reindex(m["cod_barrio"]).to_numpy()
    for i, c in enumerate(out_cols):
        m[f"est_{c}"] = (v[:, i] * m["proporcion_barrio"].to_numpy()).round(4)
    m["tipo_dato"] = "ESTIMACION"
    m["estado"] = "estimado"
    m.loc[~m["cod_barrio"].isin(vals.index), "estado"] = "barrio_sin_datos_oficiales"
    m.loc[m["estado"].eq("estimado") & (m["puntos_barrio"] == 0), "estado"] = "barrio_sin_puntos"

    # Resto por barrio: parte de la cifra oficial que no cae en ninguna manzana
    share_in = m.groupby("cod_barrio")["proporcion_barrio"].sum()
    r = vals.copy()
    r["puntos_barrio"] = total_b.reindex(r.index).fillna(0).astype(int)
    r["puntos_en_manzanas"] = in_mz.groupby(in_mz.index.str[:7]).sum().reindex(r.index).fillna(0).astype(int)
    r["manzanas"] = m.groupby("cod_barrio").size().reindex(r.index).fillna(0).astype(int)
    frac_out = (1 - share_in.reindex(r.index).fillna(0)).where(r["puntos_barrio"] > 0, 1.0)
    for c in out_cols:
        r[f"resto_{c}"] = (r[c] * frac_out).round(4)
    r["proporcion_fuera_manzanas"] = frac_out.round(6)
    r = r.drop(columns=out_cols).reset_index()
    return m, r, stats
