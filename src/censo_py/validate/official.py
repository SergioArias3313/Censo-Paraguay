"""Lectura de los tabulados oficiales del INE (Excel "Estructura de la población por
edad y sexo 2022") para validar la base (DA-333).

Cuadro 1       -> departamentos (en orden de código INE)
Cuadro 1.1     -> Asunción por barrio
Cuadro 1.2-18  -> distritos de cada departamento (en orden de código INE)
Cuadro A1      -> población urbana/rural por distrito
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

from censo_py import RAW

XLSX = RAW / "ine_tabulados" / "Resultados finales_Estructura de la poblacion por edad y sexo_2022.xlsx"


def norm(s: str) -> str:
    """Nombre normalizado para comparar: sin tildes, mayúsculas, solo letras y números."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def _sheets() -> dict[str, pd.DataFrame]:
    return pd.read_excel(XLSX, sheet_name=None, header=None)


def _rows_after_total(df: pd.DataFrame, ncols: int) -> pd.DataFrame:
    """Filas de datos entre la fila 'Total' y la nota 'Fuente'."""
    d = df.iloc[:, 1:1 + ncols].copy()
    d.columns = range(ncols)
    start = d.index[d[0].astype(str).str.strip().str.lower().isin(["total", "total país", "total pais"])][0]
    d = d.loc[start + 1:]
    d = d[d[0].notna() & ~d[0].astype(str).str.startswith(("Fuente", "Nota"))]
    return d[pd.to_numeric(d[1], errors="coerce").notna()]


def _sheet(sheets, num: str) -> pd.DataFrame:
    return next(v for k, v in sheets.items() if k.split("_")[0] == num)


def departamentos(sheets=None) -> pd.DataFrame:
    sheets = sheets or _sheets()
    d = _rows_after_total(_sheet(sheets, "C1 TOTAL PAIS") if "C1 TOTAL PAIS" in sheets
                          else _sheet(sheets, "C1"), 5)
    d = d.reset_index(drop=True)
    d.insert(0, "cod_dep", [f"{i:02d}" for i in range(len(d))])
    d.columns = ["cod_dep", "nombre_oficial", "pob_total", "pob_hombres", "pob_mujeres", "edad_mediana"]
    return d


def distritos(sheets=None) -> pd.DataFrame:
    sheets = sheets or _sheets()
    parts = []
    for n in range(2, 19):
        d = _rows_after_total(_sheet(sheets, f"C1.{n}"), 5).reset_index(drop=True)
        d.columns = ["nombre_oficial", "pob_total", "pob_hombres", "pob_mujeres", "edad_mediana"]
        d.insert(0, "cod_dep", f"{n - 1:02d}")
        d.insert(1, "orden", range(1, len(d) + 1))
        parts.append(d)
    # Asunción es un único distrito (00 00)
    a = departamentos(sheets).iloc[[0]].drop(columns="cod_dep")
    a.insert(0, "cod_dep", "00"); a.insert(1, "orden", 0)
    return pd.concat([a] + parts, ignore_index=True)


def asuncion_barrios(sheets=None) -> pd.DataFrame:
    sheets = sheets or _sheets()
    d = _rows_after_total(_sheet(sheets, "C1.1"), 5).reset_index(drop=True)
    d.columns = ["nombre_oficial", "pob_total", "pob_hombres", "pob_mujeres", "edad_mediana"]
    return d


def urbano_rural(sheets=None) -> pd.DataFrame:
    """Cuadro A1: total, urbana y rural por distrito (departamento por encabezado)."""
    sheets = sheets or _sheets()
    d = _rows_after_total(_sheet(sheets, "CA1"), 4).reset_index(drop=True)
    d.columns = ["nombre_oficial", "pob_total", "pob_urbana", "pob_rural"]
    dep, rows = None, []
    for _, r in d.iterrows():
        name = str(r["nombre_oficial"]).strip()
        if norm(name) == "ASUNCION":
            rows.append({"cod_dep": "00", "orden": 0, **r}); continue
        if name.lower().startswith("departamento"):
            dep = (dep or 0) + 1; k = 0; continue
        k += 1
        rows.append({"cod_dep": f"{dep:02d}", "orden": k, **r})
    return pd.DataFrame(rows)
