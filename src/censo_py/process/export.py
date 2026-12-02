"""Exporta el GeoPackage a formatos fáciles de abrir y navegar.

Uso:  python -m censo_py.process.export
Salida en data/output/export/:
  geojson/manzanas_<dpto>_<nombre>.geojson  una por departamento (más livianas que un archivo nacional)
  geojson/barrios_oficial.geojson           todos los barrios con cifras oficiales
  csv/manzanas_estimacion.csv               atributos de todas las manzanas, sin geometría (Excel)
  csv/barrios_oficial.csv, csv/barrios_resto.csv, csv/diccionario.csv, csv/metadatos.csv
Coordenadas en EPSG:4326 con 6 decimales (~10 cm).
"""
from __future__ import annotations

import logging
import unicodedata

import geopandas as gpd
import pyogrio

from censo_py import OUTPUT
from censo_py.extract.http import setup_logging
from censo_py.process.build import GPKG

log = logging.getLogger("censo_py.export")
EXP = OUTPUT / "export"
GJ_OPTS = {"COORDINATE_PRECISION": 6, "RFC7946": "YES"}


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return "".join(c if c.isalnum() else "_" for c in s).strip("_")


def main():
    logfile = setup_logging("export")
    (EXP / "geojson").mkdir(parents=True, exist_ok=True)
    (EXP / "csv").mkdir(parents=True, exist_ok=True)

    b = gpd.read_file(GPKG, layer="barrios_oficial")
    b.to_file(EXP / "geojson" / "barrios_oficial.geojson", driver="GeoJSON", layer_options=GJ_OPTS)
    b.drop(columns="geometry").to_csv(EXP / "csv" / "barrios_oficial.csv", index=False, encoding="utf-8-sig")
    names = b.drop_duplicates("cod_dep").set_index("cod_dep")["departamento"]

    m = gpd.read_file(GPKG, layer="manzanas_estimacion")
    m.drop(columns="geometry").to_csv(EXP / "csv" / "manzanas_estimacion.csv", index=False, encoding="utf-8-sig")
    for dep, g in m.groupby("dpto"):
        f = EXP / "geojson" / f"manzanas_{dep}_{slug(names.get(dep, dep))}.geojson"
        g.to_file(f, driver="GeoJSON", layer_options=GJ_OPTS)
        log.info("%s: %d manzanas (%.1f MB)", f.name, len(g), f.stat().st_size / 1e6)

    for layer in ["barrios_resto", "diccionario", "metadatos"]:
        pyogrio.read_dataframe(GPKG, layer, read_geometry=False) \
            .to_csv(EXP / "csv" / f"{layer}.csv", index=False, encoding="utf-8-sig")
    log.info("Exportación lista en %s. Log: %s", EXP, logfile)


if __name__ == "__main__":
    main()
