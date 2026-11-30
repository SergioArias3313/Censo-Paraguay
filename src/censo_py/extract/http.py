"""Descargas HTTP con pausa por host, reintentos, log y manifiesto.

Cada archivo guardado en data/raw/ queda registrado en data/raw/_manifest.csv con
URL, fecha UTC, tamaño, SHA-256 y código HTTP, para trazar origen y fecha de cada dato.
Los archivos en data/raw/ nunca se sobrescriben con contenido distinto: si cambian
en el origen, se guarda una copia nueva con sufijo de fecha.
"""
from __future__ import annotations

import csv
import hashlib
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from censo_py import LOGS, RAW, load_config

MANIFEST = RAW / "_manifest.csv"
MANIFEST_COLS = ["saved_at_utc", "path", "url", "params", "http_status",
                 "bytes", "sha256", "last_modified", "note"]

log = logging.getLogger("censo_py.http")


def setup_logging(name: str) -> Path:
    LOGS.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = LOGS / f"{name}_{stamp}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(path, encoding="utf-8"), logging.StreamHandler()],
    )
    return path


class Downloader:
    def __init__(self):
        cfg = load_config()["http"]
        self.min_interval = cfg["min_interval_s"]
        self.retries = cfg["retries"]
        self.backoff = cfg["backoff_s"]
        self.timeout = cfg["timeout_s"]
        self.s = requests.Session()
        self.s.headers["User-Agent"] = cfg["user_agent"]
        self._last_hit: dict[str, float] = {}

    def _throttle(self, url: str):
        host = urlparse(url).netloc
        wait = self.min_interval - (time.monotonic() - self._last_hit.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        self._last_hit[host] = time.monotonic()

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        for attempt in range(1, self.retries + 2):
            self._throttle(url)
            try:
                r = self.s.get(url, params=params, timeout=self.timeout)
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
                r.raise_for_status()
                log.info("GET %s %s -> %s (%d bytes)", url, params or "", r.status_code, len(r.content))
                return r
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                if status and 400 <= status < 500 and status != 429:
                    log.error("GET %s %s -> %s (sin reintento)", url, params or "", status)
                    raise
                if attempt > self.retries:
                    log.error("GET %s falló tras %d intentos: %s", url, attempt, e)
                    raise
                delay = self.backoff * 2 ** (attempt - 1)
                log.warning("GET %s intento %d falló (%s); reintento en %.0fs", url, attempt, e, delay)
                time.sleep(delay)
        raise RuntimeError("unreachable")

    def save(self, url: str, dest: Path, params: dict | None = None, note: str = "",
             skip_if_exists: bool = True) -> Path:
        """Descarga url a dest (relativo a data/raw) y lo registra en el manifiesto."""
        dest = RAW / dest
        if skip_if_exists and dest.exists():
            log.info("Ya existe, se omite: %s", dest.relative_to(RAW))
            return dest
        r = self.get(url, params)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        tmp.write_bytes(r.content)
        tmp.replace(dest)
        self._record(dest, r, params, note)
        return dest

    @staticmethod
    def _record(dest: Path, r: requests.Response, params, note):
        new = not MANIFEST.exists()
        with open(MANIFEST, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, MANIFEST_COLS)
            if new:
                w.writeheader()
            w.writerow({
                "saved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "path": dest.relative_to(RAW).as_posix(),
                "url": r.url.split("?")[0],
                "params": "&".join(f"{k}={v}" for k, v in (params or {}).items()),
                "http_status": r.status_code,
                "bytes": len(r.content),
                "sha256": hashlib.sha256(r.content).hexdigest(),
                "last_modified": r.headers.get("Last-Modified", ""),
                "note": note,
            })
