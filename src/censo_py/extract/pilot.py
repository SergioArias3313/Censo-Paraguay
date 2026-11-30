"""Piloto de factibilidad (inicio de DA-331): un distrito, todas las fuentes.

Uso:  python -m censo_py.extract.pilot
"""
from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import quote

from censo_py import load_config
from censo_py.extract.http import Downloader, setup_logging
from censo_py.extract.wfs import download_layer

log = logging.getLogger("censo_py.pilot")


def main():
    logfile = setup_logging("pilot")
    cfg = load_config()
    p = cfg["piloto"]
    dl = Downloader()
    name = p["distrito_nombre"].replace("'", "''")
    label = f"{p['dpto']}_" + p["distrito_nombre"].lower().replace(" ", "_")

    # 1) Cartografía censal oficial (SHP en .rar) del departamento del piloto
    carto = cfg["ine_cartografia"]
    fname = carto["departamentos"][p["dpto"]]
    dl.save(carto["base_url"].replace(" ", "%20") + quote(fname), Path("ine_cartografia") / fname,
            note="Cartografía censal 2022 SHP (página cartografia-digital-2022.php)")

    # 2) Capas del GeoServer filtradas al distrito piloto
    gs = cfg["ine_geoserver"]["layers"]
    dpto = p["dpto"]
    download_layer(dl, gs["manzanas"], label, f"dpto='{dpto}' AND dist_desc='{name}'")
    download_layer(dl, gs["viviendas"][dpto], label, f"dist_desc='{name}'")
    download_layer(dl, gs["barloc_indicadores"], label, f"cod_dep='{dpto}' AND distrito_2='{name}'")
    log.info("Piloto terminado. Log: %s", logfile)


if __name__ == "__main__":
    main()
