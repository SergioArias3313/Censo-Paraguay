"""Extracción nacional (DA-331). Reanudable: lo ya descargado se omite.

Uso:
  python -m censo_py.extract.run                  # todo el país
  python -m censo_py.extract.run --depto 11 00    # solo algunos departamentos
  python -m censo_py.extract.run --skip viviendas # omitir un paso
Pasos: cartografia, manzanas_wfs, viviendas, barrios, distritos, tabulados
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path
from urllib.parse import quote

from censo_py import load_config
from censo_py.extract.http import Downloader, setup_logging
from censo_py.extract.wfs import download_layer

log = logging.getLogger("censo_py.extract")
STEPS = ["cartografia", "manzanas_wfs", "viviendas", "barrios", "distritos", "tabulados"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--depto", nargs="*", help="códigos de departamento (texto, p. ej. 00 11)")
    ap.add_argument("--skip", nargs="*", default=[], choices=STEPS)
    a = ap.parse_args(argv)

    logfile = setup_logging("extract")
    cfg = load_config()
    dl = Downloader()
    carto, gs = cfg["ine_cartografia"], cfg["ine_geoserver"]["layers"]
    deptos = a.depto or sorted(carto["departamentos"])
    steps = [s for s in STEPS if s not in a.skip]
    log.info("Departamentos: %s | pasos: %s", deptos, steps)

    for d in deptos:
        if "cartografia" in steps:
            fname = carto["departamentos"][d]
            dl.save(carto["base_url"].replace(" ", "%20") + quote(fname),
                    Path("ine_cartografia") / fname,
                    note="Cartografía censal 2022 SHP (cartografia-digital-2022.php)")
        if "manzanas_wfs" in steps:
            download_layer(dl, gs["manzanas"], d, f"dpto='{d}'")
        if "viviendas" in steps:
            download_layer(dl, gs["viviendas"][d], "todo")

    if a.depto is None:  # capas nacionales solo en corrida completa
        if "viviendas" in steps:
            download_layer(dl, gs["viviendas"]["indigenas"], "todo")
        if "barrios" in steps:
            download_layer(dl, gs["barloc_indicadores"], "todo")
        if "distritos" in steps:
            download_layer(dl, gs["distritos_indicadores"], "todo")
        if "tabulados" in steps:
            url = cfg["ine_tabulados"]["estructura_edad_sexo"]
            dl.save(url.replace(" ", "%20"), Path("ine_tabulados") / url.rsplit("/", 1)[-1],
                    note="Resultados finales: estructura de la población por edad y sexo 2022")
    log.info("Extracción terminada. Log: %s", logfile)


if __name__ == "__main__":
    main()
