"""Construye el GeoPackage final (DA-332).

Uso:  python -m censo_py.process.build
Salida: data/output/censo2022_paraguay_manzanas.gpkg con las capas
  manzanas_estimacion  polígonos de manzana + n_viv_puntos (observado) + est_* (ESTIMACIÓN)
  barrios_oficial      polígonos de barrio/localidad con las cifras oficiales del INE
  barrios_resto        parte de cada cifra oficial que queda fuera de manzanas
  diccionario          definición de cada campo
  metadatos            fuentes, fechas de descarga, método y licencia
"""
from __future__ import annotations

import json
import logging
from datetime import date

import pandas as pd
import pyogrio

from censo_py import OUTPUT, RAW
from censo_py.extract.http import setup_logging
from censo_py.process.estimate import diccionario, estimate
from censo_py.process.load import CRS_OUT, load_barrios, load_manzanas_shp, load_viviendas

log = logging.getLogger("censo_py.build")
GPKG = OUTPUT / "censo2022_paraguay_manzanas.gpkg"


def output_dictionary(est_cols: pd.DataFrame) -> pd.DataFrame:
    rows = [
        ("manzanas_estimacion", "clave", "Clave de manzana INE (12): dpto(2)+distrito(2)+barrio(3)+manzana(5)", "oficial"),
        ("manzanas_estimacion", "cod_barrio", "Código INE de barrio/localidad (7) = clave[:7]", "oficial"),
        ("manzanas_estimacion", "n_viv_puntos", "Puntos de viviendas particulares ocupadas del INE dentro de la manzana (capas viviendas_*). Conteo observado; ver discrepancia en docs/metodologia.md", "observado"),
        ("manzanas_estimacion", "puntos_barrio", "Total de puntos de viviendas del barrio, dentro y fuera de manzanas", "observado"),
        ("manzanas_estimacion", "proporcion_barrio", "n_viv_puntos / puntos_barrio: proporción usada para el reparto", "calculado"),
        ("manzanas_estimacion", "estado", "estimado | barrio_sin_puntos | barrio_sin_datos_oficiales | barrio_con_cifras_vacias (el INE publica el barrio sin cifras)", "calculado"),
        ("manzanas_estimacion", "n_partes", "Piezas con la misma clave en la cartografía que se unieron en una sola manzana", "calculado"),
        ("manzanas_estimacion", "tipo_dato", "Siempre ESTIMACION para los campos est_*", "calculado"),
    ]
    for _, r in est_cols.iterrows():
        rows.append(("manzanas_estimacion", f"est_{r.nombre_salida}",
                     f"ESTIMACIÓN de '{r.etiqueta_oficial}' = {r.campo} del barrio x proporcion_barrio", "ESTIMACION"))
        rows.append(("barrios_oficial", r.nombre_salida, f"{r.etiqueta_oficial} (INE, campo original {r.campo})", "oficial"))
        rows.append(("barrios_resto", f"resto_{r.nombre_salida}", f"Parte de '{r.etiqueta_oficial}' del barrio fuera de manzanas", "ESTIMACION"))
    return pd.DataFrame(rows, columns=["capa", "campo", "descripcion", "naturaleza"])


def metadata(stats: dict) -> pd.DataFrame:
    man = pd.read_csv(RAW / "_manifest.csv", dtype=str)
    items = {
        "titulo": "Censo Nacional de Población y Viviendas 2022 (Paraguay) - estimación por manzana",
        "fuente": "Instituto Nacional de Estadística (INE) de Paraguay: cartografía censal 2022 y Portal Geoestadístico (GeoServer geonode.ine.gov.py)",
        "licencia": "Licencia de Uso de la Información Pública del Gobierno Paraguayo (Ley 5282/2014) https://www.ine.gov.py/microdatos/license.php . No es un producto oficial del INE.",
        "descarga_desde_utc": man["saved_at_utc"].min(),
        "descarga_hasta_utc": man["saved_at_utc"].max(),
        "archivos_crudos": str(len(man)),
        "metodo": "Reparto proporcional de cifras oficiales de barrio/localidad según puntos de viviendas del INE (ver docs/metodologia.md). Los campos est_* son ESTIMACIONES.",
        "crs": CRS_OUT,
        "generado": date.today().isoformat(),
        "limpieza_y_asignacion": json.dumps(stats, ensure_ascii=False),
    }
    return pd.DataFrame(items.items(), columns=["clave", "valor"])


def to_multi(geoms):
    """Tipo de geometría uniforme (MultiPolygon) para que la capa abra bien en cualquier SIG."""
    from shapely.geometry import MultiPolygon, Polygon
    return geoms.apply(lambda g: MultiPolygon([g]) if isinstance(g, Polygon) else g)


def main():
    logfile = setup_logging("build")
    d = diccionario()
    est_cols = d[d["se_estima"] == "si"]
    conf = d[d["estado"] == "confirmado"]

    mz, viv, barrios = load_manzanas_shp(), load_viviendas(), load_barrios()
    m, resto, stats = estimate(mz, viv, barrios)

    b = barrios.rename(columns=dict(zip(conf["campo"], conf["nombre_salida"])))
    keep = ["cod_barrio", "codigo_ine", "cod_dep", "departamen", "cod_dis", "distrito_2", "cod_bar_lo", "barrio"]
    pending = [c for c in barrios.columns if c.startswith(("viv", "hog")) and c not in set(conf["campo"])]
    b = b[keep + list(conf["nombre_salida"]) + pending + ["geometry"]].rename(
        columns={"departamen": "departamento", "distrito_2": "distrito"})

    OUTPUT.mkdir(exist_ok=True)
    if GPKG.exists():
        GPKG.unlink()
    cols = ["clave", "dpto", "distrito", "area", "bar_loc", "manzana", "cod_barrio", "n_viv_puntos",
            "puntos_barrio", "proporcion_barrio"] + [c for c in m.columns if c.startswith("est_")] + \
           ["tipo_dato", "estado", "fuente_archivo", "geometry"]
    m = m[cols].copy()
    m["n_partes"] = m["clave"].map(mz.set_index("clave")["n_partes"])
    m["estado"] = m["estado"].where(m["est_pob_total"].notna() | m["estado"].ne("estimado"),
                                    "barrio_con_cifras_vacias")
    m["geometry"] = to_multi(m.geometry)
    b["geometry"] = to_multi(b.geometry)
    m.to_file(GPKG, layer="manzanas_estimacion", driver="GPKG")
    b.to_file(GPKG, layer="barrios_oficial", driver="GPKG")
    stats = {**mz.attrs.get("limpieza", {}), **stats}
    for name, df in [("barrios_resto", resto), ("diccionario", output_dictionary(est_cols)),
                     ("metadatos", metadata(stats))]:
        pyogrio.write_dataframe(df, GPKG, layer=name, driver="GPKG")
    log.info("GeoPackage escrito: %s (%d manzanas). Log: %s", GPKG, len(m), logfile)


if __name__ == "__main__":
    main()
