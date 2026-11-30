"""Prueba de la estimación con los datos del piloto (Fernando de la Mora).

Verifica que, por barrio, la suma de las manzanas más el resto sea igual a la cifra oficial.
"""
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from censo_py.process import load  # noqa: E402
from censo_py.process.estimate import estimate  # noqa: E402

LBL = "11_fernando_de_la_mora"
mz = load.load_manzanas_shp()
mz = mz[mz["clave"].str[:4] == "1103"]
viv = load.load_wfs("geonode:viviendas_central", LBL, ["ogc_fid", "dpto", "distrito", "area", "bar_loc"])
viv["cod_barrio"] = viv["dpto"] + viv["distrito"] + viv["bar_loc"]
b = load.load_wfs("geonode:barloc_absoluto_16_12_25", LBL)
b["cod_barrio"] = b["cod_dep"] + b["cod_dis"] + b["cod_bar_lo"]

m, r, stats = estimate(mz, viv, b)
print(stats)
print(m["estado"].value_counts().to_dict())
s = m.groupby("cod_barrio")[["est_pob_total", "est_viv_particulares"]].sum()
s = s.join(r.set_index("cod_barrio")[["resto_pob_total", "resto_viv_particulares"]])
s = s.join(b.set_index("cod_barrio")[["barrio", "pob1", "viv2"]])
s["dif_pob"] = (s["est_pob_total"] + s["resto_pob_total"] - s["pob1"]).round(6)
s["dif_viv"] = (s["est_viv_particulares"] + s["resto_viv_particulares"] - s["viv2"]).round(6)
print(s.to_string())
print("Máx. diferencia absoluta:", s[["dif_pob", "dif_viv"]].abs().max().max())
print(m.sort_values("est_pob_total", ascending=False)[
    ["clave", "n_viv_puntos", "proporcion_barrio", "est_pob_total", "est_pob_hombres", "est_pob_mujeres"]].head(5).to_string())
