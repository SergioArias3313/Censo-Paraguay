"""Comparación de la base final contra los tabulados oficiales (DA-333).

Uso:  python -m censo_py.validate.compare
Salidas en data/output/validacion/:
  departamentos.csv, distritos.csv, asuncion_barrios.csv, emparejamiento_distritos.csv
"""
from __future__ import annotations

import logging

import pandas as pd
import pyogrio

from censo_py import OUTPUT
from censo_py.extract.http import setup_logging
from censo_py.process.build import GPKG
from censo_py.validate import official as off
from censo_py.validate.official import norm

log = logging.getLogger("censo_py.compare")
VAL = OUTPUT / "validacion"
VARS = ["pob_total", "pob_hombres", "pob_mujeres"]


def base_por_barrio() -> pd.DataFrame:
    """Totales por barrio reconstruidos desde el entregable: manzanas + resto."""
    m = pyogrio.read_dataframe(GPKG, "manzanas_estimacion", read_geometry=False,
                               columns=["cod_barrio"] + [f"est_{v}" for v in VARS])
    r = pyogrio.read_dataframe(GPKG, "barrios_resto", read_geometry=False)
    b = pyogrio.read_dataframe(GPKG, "barrios_oficial", read_geometry=False)
    s = m.groupby("cod_barrio")[[f"est_{v}" for v in VARS]].sum()
    s.columns = VARS
    s = s.reindex(b["cod_barrio"]).fillna(0) + r.set_index("cod_barrio")[[f"resto_{v}" for v in VARS]] \
        .rename(columns=lambda c: c.removeprefix("resto_")).reindex(b["cod_barrio"]).fillna(0)
    out = b[["cod_barrio", "cod_dep", "cod_dis", "departamento", "distrito", "barrio"] + VARS].copy()
    out = out.rename(columns={v: f"capa_{v}" for v in VARS})
    for v in VARS:
        out[f"base_{v}"] = s[v].to_numpy()
    out["en_manzanas_pob"] = m.groupby("cod_barrio")["est_pob_total"].sum().reindex(out["cod_barrio"]).fillna(0).to_numpy()
    out["barrio_sin_cifras"] = b["pob_total"].isna().to_numpy()
    return out


def _diff(df: pd.DataFrame, a: str, o: str) -> pd.DataFrame:
    for v in VARS:
        df[f"dif_{v}"] = (df[f"{a}_{v}"] - df[f"oficial_{v}"]).round(2)
    df["dif_pct_pob_total"] = (100 * df["dif_pob_total"] / df["oficial_pob_total"]).round(4)
    return df


def match_districts(base: pd.DataFrame, oficial: pd.DataFrame) -> pd.DataFrame:
    """Empareja por departamento + nombre normalizado; si no, por orden del código INE."""
    ours = base.groupby(["cod_dep", "cod_dis"], as_index=False)["distrito"].first()
    ours["orden"] = ours.groupby("cod_dep")["cod_dis"].rank(method="first").astype(int)
    ours.loc[ours["cod_dep"] == "00", "orden"] = 0
    ours["k"] = ours["distrito"].map(norm)
    oficial = oficial.assign(k=oficial["nombre_oficial"].map(norm))
    byname = ours.merge(oficial[["cod_dep", "k", "nombre_oficial", "orden"]], on=["cod_dep", "k"],
                        how="left", suffixes=("", "_oficial"))
    byname["metodo"] = byname["nombre_oficial"].notna().map({True: "nombre", False: None})
    miss = byname["nombre_oficial"].isna()
    used = set(zip(byname.loc[~miss, "cod_dep"], byname.loc[~miss, "orden_oficial"]))
    lk = oficial.set_index(["cod_dep", "orden"])["nombre_oficial"]
    for i in byname.index[miss]:
        key = (byname.at[i, "cod_dep"], byname.at[i, "orden"])
        if key in lk.index and key not in used:
            byname.loc[i, ["nombre_oficial", "orden_oficial", "metodo"]] = [lk[key], key[1], "orden_codigo"]
    byname["metodo"] = byname["metodo"].fillna("sin_emparejar")
    return byname.drop(columns="k")


def main():
    logfile = setup_logging("compare")
    VAL.mkdir(parents=True, exist_ok=True)
    s = off._sheets()
    base = base_por_barrio()

    # Departamentos
    dep = base.groupby("cod_dep")[[f"base_{v}" for v in VARS] + ["en_manzanas_pob"]].sum()
    o = off.departamentos(s).set_index("cod_dep").rename(columns={v: f"oficial_{v}" for v in VARS})
    dep = _diff(o[["nombre_oficial"] + [f"oficial_{v}" for v in VARS]].join(dep), "base", "oficial")
    dep["pct_pob_en_manzanas"] = (100 * dep["en_manzanas_pob"] / dep["oficial_pob_total"]).round(1)
    dep.reset_index().to_csv(VAL / "departamentos.csv", index=False, encoding="utf-8-sig")

    # Distritos
    od = off.distritos(s)
    mt = match_districts(base, od)
    mt.to_csv(VAL / "emparejamiento_distritos.csv", index=False, encoding="utf-8-sig")
    dis = base.groupby(["cod_dep", "cod_dis"])[[f"base_{v}" for v in VARS] + ["en_manzanas_pob"]].sum() \
        .join(base.groupby(["cod_dep", "cod_dis"])["barrio_sin_cifras"].sum().rename("barrios_sin_cifras")).reset_index()
    dis = mt[["cod_dep", "cod_dis", "distrito", "nombre_oficial", "orden_oficial", "metodo"]].merge(dis, on=["cod_dep", "cod_dis"])
    dis = dis.merge(od.rename(columns={**{v: f"oficial_{v}" for v in VARS}, "orden": "orden_oficial"})
                    [["cod_dep", "orden_oficial"] + [f"oficial_{v}" for v in VARS]],
                    on=["cod_dep", "orden_oficial"], how="left")
    ur = off.urbano_rural(s).rename(columns={"orden": "orden_oficial"})
    dis = dis.merge(ur[["cod_dep", "orden_oficial", "pob_urbana"]], on=["cod_dep", "orden_oficial"], how="left")
    dis = _diff(dis, "base", "oficial")
    dis["pct_pob_en_manzanas"] = (100 * dis["en_manzanas_pob"] / dis["oficial_pob_total"]).round(1)
    dis["pct_urbana_oficial"] = (100 * dis["pob_urbana"].astype(float) / dis["oficial_pob_total"].astype(float)).round(1)
    dis.to_csv(VAL / "distritos.csv", index=False, encoding="utf-8-sig")

    # Asunción por barrio (único departamento con cuadro oficial por barrio)
    ab = off.asuncion_barrios(s).assign(k=lambda d: d["nombre_oficial"].map(norm))
    ours = base[base["cod_dep"] == "00"].assign(k=lambda d: d["barrio"].map(norm))
    asu = ours.merge(ab.rename(columns={v: f"oficial_{v}" for v in VARS}), on="k", how="outer", indicator=True)
    asu["_merge"] = asu["_merge"].map({"both": "emparejado", "left_only": "solo_base", "right_only": "solo_oficial"})
    for v in VARS:
        asu[f"dif_{v}"] = (asu[f"base_{v}"] - asu[f"oficial_{v}"]).round(2)
    asu.drop(columns="k").to_csv(VAL / "asuncion_barrios.csv", index=False, encoding="utf-8-sig")

    log.info("Departamentos: dif. máx. abs. pob_total %.0f", dep["dif_pob_total"].abs().max())
    log.info("Distritos: emparejamiento %s | con dif != 0: %d de %d",
             dis["metodo"].value_counts().to_dict(), int((dis["dif_pob_total"].abs() > 0.5).sum()), len(dis))
    log.info("Asunción barrios: %s", asu["_merge"].value_counts().to_dict())
    log.info("Validación escrita en %s. Log: %s", VAL, logfile)


if __name__ == "__main__":
    main()
