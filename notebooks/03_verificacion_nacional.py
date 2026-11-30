"""Verificaciones nacionales antes de estimar (DA-331 -> DA-332). Solo lectura.

Uso:  python notebooks/03_verificacion_nacional.py
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from censo_py import load_config  # noqa: E402
from censo_py.process import load  # noqa: E402

pd.set_option("display.width", 200)
gs = load_config()["ine_geoserver"]["layers"]


def h(t):
    print("\n" + "=" * 80 + f"\n{t}")


h("1) Barrios/localidades con indicadores")
b = load.load_barrios()
print("Filas:", len(b), "| cod_barrio únicos:", b["cod_barrio"].nunique(),
      "| codigo_ine == cod_barrio:", f"{(b['codigo_ine'] == b['cod_barrio']).mean():.2%}")
print("Largo de códigos:", {c: b[c].str.len().value_counts().to_dict() for c in ["cod_dep", "cod_dis", "cod_bar_lo"]})
dup = b[b["cod_barrio"].duplicated(keep=False)]
print("Códigos duplicados:", len(dup)); print(dup[["cod_barrio", "departamen", "distrito_2", "barrio", "pob1"]].head(10).to_string())
print("Población total país (suma pob1):", int(b["pob1"].sum()), "| viv2:", int(b["viv2"].sum()))
print("Barrios con geometría inválida:", int((~b.geometry.is_valid).sum()))

h("2) Puntos de viviendas")
v = load.load_viviendas()
print(v.groupby("capa").size().to_string())
print("ogc_fid duplicados dentro de una capa:", int(v.duplicated(["capa", "ogc_fid"]).sum()))
wkb = v.geometry.to_wkb()
d = v[wkb.duplicated(keep=False)]
print("Puntos con coordenada repetida:", len(d), "| entre capas distintas:",
      int(d.assign(w=wkb[d.index]).groupby("w")["capa"].nunique().gt(1).sum()))
print("Largo de códigos:", {c: v[c].str.len().value_counts().to_dict() for c in ["dpto", "distrito", "bar_loc"]})
sin_barrio = ~v["cod_barrio"].isin(b["cod_barrio"])
print("Puntos cuyo cod_barrio no está en la capa de barrios:", int(sin_barrio.sum()))
print(v[sin_barrio].groupby(["capa", "cod_barrio"]).size().sort_values(ascending=False).head(10).to_string())
bp = v.groupby("cod_barrio").size()
sinp = b[~b["cod_barrio"].isin(bp.index)]
print("Barrios sin ningún punto:", len(sinp), "| su población:", int(sinp["pob1"].sum()))

h("3) Manzanas: SHP oficial vs WFS")
ms = load.load_manzanas_shp()
mw = pd.concat([load.load_wfs(gs["manzanas"], f"{d:02d}", ["clave"]) for d in range(18)])
a, w = set(ms["clave"]), set(mw["clave"].astype(str))
print("SHP:", len(ms), "| claves únicas:", len(a), "| WFS:", len(mw), "| únicas:", len(w))
print("Comunes:", len(a & w), "| solo SHP:", len(a - w), "| solo WFS:", len(w - a))
print("Largo de clave SHP:", ms["clave"].str.len().value_counts().to_dict())
print("Geometrías inválidas SHP:", int((~ms.geometry.is_valid).sum()), "| vacías:", int(ms.geometry.is_empty.sum()))
mzb = ms["clave"].str[:7]
print("Manzanas cuyo barrio no está en la capa de barrios:", int((~mzb.isin(b["cod_barrio"])).sum()))
print("Barrios sin manzanas:", int((~b["cod_barrio"].isin(mzb)).sum()),
      "| su población:", int(b.loc[~b["cod_barrio"].isin(mzb), "pob1"].sum()))
