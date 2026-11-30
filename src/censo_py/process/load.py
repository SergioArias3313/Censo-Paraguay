"""Lectura de los datos crudos (data/raw) a GeoDataFrames limpios.

- Descomprime los .rar de cartografía en data/processed/ine_cartografia (raw intacto).
- Une las páginas WFS de cada capa.
- Todos los códigos geográficos se leen y se mantienen como texto.
"""
from __future__ import annotations

import glob
import logging
import shutil
import subprocess
from pathlib import Path

import geopandas as gpd
import pandas as pd

from censo_py import PROCESSED, RAW, load_config

log = logging.getLogger("censo_py.load")
CRS_OUT = "EPSG:4326"
SEVEN_ZIP_CANDIDATES = [r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"]


def _seven_zip() -> str:
    exe = shutil.which("7z") or next((p for p in SEVEN_ZIP_CANDIDATES if Path(p).exists()), None)
    if not exe:
        raise RuntimeError("Se necesita 7-Zip para descomprimir los .rar del INE")
    return exe


def unpack_cartografia() -> Path:
    out = PROCESSED / "ine_cartografia"
    for rar in sorted((RAW / "ine_cartografia").glob("*.rar")):
        dest = out / rar.name[:2]
        if dest.exists() and any(dest.rglob("*.shp")):
            continue
        log.info("Descomprimiendo %s", rar.name)
        subprocess.run([_seven_zip(), "x", "-y", f"-o{dest}", str(rar)], check=True,
                       stdout=subprocess.DEVNULL)
    return out


def load_manzanas_shp() -> gpd.GeoDataFrame:
    root = unpack_cartografia()
    files = sorted(f for f in root.rglob("*.shp") if f.name.lower().startswith("manzana"))
    parts = []
    for f in files:
        g = gpd.read_file(f, columns=["DPTO", "DISTRITO", "AREA", "BAR_LOC", "MANZANA", "CLAVE"])
        g = g.astype({c: str for c in g.columns if c != "geometry"}).to_crs(CRS_OUT)
        g["fuente_archivo"] = f.relative_to(PROCESSED).as_posix()
        parts.append(g)
    m = pd.concat(parts, ignore_index=True)
    m.columns = [c.lower() for c in m.columns]
    log.info("Manzanas SHP: %d de %d archivos", len(m), len(files))
    return gpd.GeoDataFrame(m, geometry="geometry", crs=CRS_OUT)


def load_wfs(layer: str, label: str = "todo", columns: list[str] | None = None) -> gpd.GeoDataFrame:
    short = layer.split(":")[-1]
    files = sorted(glob.glob(str(RAW / "geoserver" / short / label / "*.geojson")))
    if not files:
        raise FileNotFoundError(f"No hay páginas para {short}/{label}")
    parts = [gpd.read_file(f, columns=columns) for f in files]
    g = pd.concat(parts, ignore_index=True)
    return gpd.GeoDataFrame(g, geometry="geometry", crs=CRS_OUT)


def load_viviendas() -> gpd.GeoDataFrame:
    cols = ["ogc_fid", "dpto", "distrito", "area", "bar_loc"]
    parts = []
    for key, layer in load_config()["ine_geoserver"]["layers"]["viviendas"].items():
        g = load_wfs(layer, columns=cols)
        g["capa"] = layer.split(":")[-1]
        parts.append(g)
    v = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry="geometry", crs=CRS_OUT)
    for c in ["dpto", "distrito", "area", "bar_loc"]:
        v[c] = v[c].astype(str)
    v["cod_barrio"] = v["dpto"] + v["distrito"] + v["bar_loc"]
    log.info("Puntos de viviendas: %d", len(v))
    return v


def load_barrios() -> gpd.GeoDataFrame:
    b = load_wfs(load_config()["ine_geoserver"]["layers"]["barloc_indicadores"])
    b = b.rename(columns={c: "codigo_ine" for c in b.columns if c.lower().startswith("c") and c.lower().endswith("digo")})
    for c in ["codigo_ine", "cod_dep", "cod_dis", "cod_bar_lo"]:
        b[c] = b[c].astype(str)
    b["cod_barrio"] = b["cod_dep"] + b["cod_dis"] + b["cod_bar_lo"]
    return b
