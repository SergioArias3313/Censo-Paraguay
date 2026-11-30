"""Descarga de capas WFS del GeoServer del INE, paginada y guardada en crudo.

Cada página se guarda como GeoJSON tal cual la devuelve el servidor
(data/raw/geoserver/<capa>/<etiqueta>/page_00000.geojson) y queda en el manifiesto.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from censo_py import load_config
from censo_py.extract.http import Downloader

log = logging.getLogger("censo_py.wfs")


def download_layer(dl: Downloader, layer: str, label: str, cql: str | None = None,
                   sort_by: str = "ogc_fid") -> list[Path]:
    cfg = load_config()["ine_geoserver"]
    page = cfg["page_size"]
    short = layer.split(":")[-1]
    paths, start = [], 0
    while True:
        params = {
            "service": "WFS", "version": "2.0.0", "request": "GetFeature",
            "typeNames": layer, "outputFormat": "application/json",
            "srsName": "EPSG:4326", "count": page, "startIndex": start, "sortBy": sort_by,
        }
        if cql:
            params["CQL_FILTER"] = cql
        dest = Path("geoserver") / short / label / f"page_{start // page:05d}.geojson"
        p = dl.save(cfg["wfs_url"], dest, params, note=f"WFS {layer} filtro={cql or '-'}")
        n = len(json.loads(p.read_text(encoding="utf-8")).get("features", []))
        log.info("%s [%s] página %d: %d entidades", short, label, start // page, n)
        paths.append(p)
        if n < page:
            return paths
        start += page
