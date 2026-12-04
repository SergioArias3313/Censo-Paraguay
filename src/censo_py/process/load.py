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
    m = gpd.GeoDataFrame(m, geometry="geometry", crs=CRS_OUT)
    n0 = len(m)
    return clean_manzanas(m, n0, len(files))


def clean_manzanas(m: gpd.GeoDataFrame, n0: int, nfiles: int) -> gpd.GeoDataFrame:
    """Limpieza documentada en docs/metodologia.md (sección Limpieza)."""
    # 1) Clave reconstruida desde sus partes con ceros a la izquierda
    for c, w in [("dpto", 2), ("distrito", 2), ("bar_loc", 3), ("manzana", 5)]:
        m[c] = m[c].str.strip().str.zfill(w)
    m = m.rename(columns={"clave": "clave_original"})
    m["clave"] = m["dpto"] + m["distrito"] + m["bar_loc"] + m["manzana"]
    n_rebuilt = int((m["clave"] != m["clave_original"]).sum())
    # 2) Sin geometría en la fuente -> se excluyen (no pueden recibir puntos)
    null = m.geometry.isna() | m.geometry.is_empty
    n_null = int(null.sum())
    if n_null:
        log.warning("Manzanas sin geometría en la fuente (excluidas): %d -> %s", n_null,
                    m.loc[null, "clave"].head(20).tolist())
    m = m[~null]
    # 3) Geometrías inválidas reparadas
    n_invalid = int((~m.geometry.is_valid).sum())
    m["geometry"] = m.geometry.make_valid()
    # 3) Filas exactamente duplicadas (misma clave y misma geometría) eliminadas
    wkb = m.geometry.to_wkb()
    exact = pd.Series(list(zip(m["clave"], wkb)), index=m.index).duplicated()
    m = m[~exact.to_numpy()]
    # 4) Varias piezas con la misma clave -> una sola manzana (multipolígono)
    m["n_partes"] = m.groupby("clave")["clave"].transform("size")
    multi = m[m["n_partes"] > 1]
    if len(multi):
        attrs = multi.drop(columns="geometry").groupby("clave").first()
        geoms = multi.groupby("clave").geometry.agg(lambda s: s.union_all())
        merged = gpd.GeoDataFrame(attrs.join(geoms.rename("geometry")).reset_index(),
                                  geometry="geometry", crs=CRS_OUT)
        m = pd.concat([m[m["n_partes"] == 1], merged[m.columns]], ignore_index=True)
    m = gpd.GeoDataFrame(m, geometry="geometry", crs=CRS_OUT)
    m["geometry"] = polygonal(m.geometry)
    # 5) Polígonos degenerados (área cero: la reparación los deja como líneas) -> excluidos
    degen = ~m.geom_type.isin(["Polygon", "MultiPolygon"])
    n_degen = int(degen.sum())
    if n_degen:
        log.warning("Manzanas con polígono degenerado (excluidas): %d -> %s", n_degen,
                    m.loc[degen, "clave"].tolist())
    m = m[~degen]
    # 6) Piezas sin superficie (< MIN_AREA_M2): se quitan las "astillas" de cada manzana y se
    #    excluyen las manzanas que no conservan ninguna pieza (contorno sin interior en la fuente)
    m, n_slivers, n_zero = drop_zero_area(m)
    log.info("Manzanas SHP: %d filas en %d archivos -> %d manzanas | claves reconstruidas %d | "
             "geometrías reparadas %d | duplicados exactos %d | claves con varias piezas %d | "
             "piezas astilla quitadas %d | manzanas sin superficie excluidas %d",
             n0, nfiles, len(m), n_rebuilt, n_invalid, int(exact.sum()),
             int(multi["clave"].nunique()) if len(multi) else 0, n_slivers, n_zero)
    m.attrs["limpieza"] = dict(filas_origen=n0, manzanas=len(m), claves_reconstruidas=n_rebuilt,
                               sin_geometria=n_null, poligonos_degenerados=n_degen,
                               manzanas_sin_superficie=n_zero, piezas_astilla_quitadas=n_slivers,
                               geometrias_reparadas=n_invalid, duplicados_exactos=int(exact.sum()),
                               claves_con_varias_piezas=int(multi["clave"].nunique()) if len(multi) else 0)
    return m


MIN_AREA_M2 = 1.0
CRS_AREA = "EPSG:32721"  # UTM 21S, solo para medir áreas


def drop_zero_area(m: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, int, int]:
    """Quita piezas de área < MIN_AREA_M2 y excluye manzanas que quedan vacías."""
    from shapely.geometry import MultiPolygon

    parts = m.geometry.explode(index_parts=True)
    area = parts.to_crs(CRS_AREA).area
    small = area < MIN_AREA_M2
    keep = parts[~small]
    rebuilt = keep.groupby(level=0).agg(lambda s: MultiPolygon(list(s)))
    zero = ~m.index.isin(rebuilt.index)
    n_zero = int(zero.sum())
    if n_zero:
        log.warning("Manzanas sin superficie (< %.0f m², excluidas): %d -> %s", MIN_AREA_M2, n_zero,
                    m.loc[zero, "clave"].tolist())
    # Las manzanas que pierden astillas quedan solo con sus piezas reales
    n_slivers = int(small[~small.index.get_level_values(0).isin(m.index[zero])].sum())
    m = m[~zero].copy()
    m["geometry"] = gpd.GeoSeries(rebuilt.reindex(m.index), crs=m.crs)
    return gpd.GeoDataFrame(m, geometry="geometry", crs=m.crs), n_slivers, n_zero


def polygonal(geoms: gpd.GeoSeries) -> gpd.GeoSeries:
    """Repara y deja solo la parte poligonal (make_valid puede devolver colecciones mixtas)."""
    from shapely.geometry import MultiPolygon, Polygon

    def fix(g):
        if g is None:
            return None
        if g.is_valid and isinstance(g, (Polygon, MultiPolygon)):
            return g
        g = g.buffer(0) if not g.is_valid else g
        if isinstance(g, (Polygon, MultiPolygon)):
            return g
        polys = [p for p in getattr(g, "geoms", []) if isinstance(p, (Polygon, MultiPolygon))]
        parts = [q for p in polys for q in (p.geoms if isinstance(p, MultiPolygon) else [p])]
        return MultiPolygon(parts) if parts else g
    return geoms.make_valid().apply(fix).set_crs(geoms.crs, allow_override=True)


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
    # En la fuente, cod_dis y cod_bar_lo perdieron ceros a la izquierda en ~700 filas;
    # codigo_ine (7 dígitos) está completo y coincide al 100 % con los códigos rellenados.
    for c, w in [("codigo_ine", 7), ("cod_dep", 2), ("cod_dis", 2), ("cod_bar_lo", 3)]:
        b[c] = b[c].astype(str).str.strip().str.zfill(w)
    b["cod_barrio"] = b["codigo_ine"]
    bad = b["cod_barrio"] != b["cod_dep"] + b["cod_dis"] + b["cod_bar_lo"]
    if bad.any():
        raise ValueError(f"{int(bad.sum())} barrios con codigo_ine inconsistente")
    if b["cod_barrio"].duplicated().any():
        raise ValueError("codigo_ine duplicado en la capa de barrios")
    b["geometry"] = polygonal(b.geometry)
    return b
