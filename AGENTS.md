# Contexto para asistentes de IA

Lee esto antes de cambiar código. Después lee `README.md`, `docs/decisiones.md` y `docs/metodologia.md`.

## Qué es

Un pipeline en Python que estima cifras del Censo 2022 de Paraguay (INE) por manzana. Reparte cifras oficiales de barrio en proporción a los puntos de viviendas del INE. El resultado es una **ESTIMACIÓN**, no un dato oficial.

## Flujo y dónde está cada cosa

```
extract/run.py ── http.Downloader (pausa 2 s/host, reintentos, manifiesto SHA-256) ── wfs.download_layer (paginación)
     → data/raw/ (inmutable) + data/raw/_manifest.csv
process/load.py   lee raw, limpia (zfill, make_valid, duplicados, piezas, área < 1 m²) → GeoDataFrames
process/estimate.py   reparto: est_X = X_barrio × n_viv_puntos / puntos_barrio; resto → barrios_resto
process/build.py  escribe data/output/censo2022_paraguay_manzanas.gpkg (capas + diccionario + metadatos)
process/export.py GeoJSON por departamento + CSV; relee y exige solo polígonos
validate/compare.py, report.py   compara con el Excel oficial del INE, genera docs/reporte_calidad.html
validate/spotcheck.py   audita un barrio consultando al INE en vivo
```

Configuración: `config/sources.yaml` (todas las URLs y capas) y `config/diccionario_barloc.csv` (qué campos del INE se reparten).

## Invariantes (si un cambio las rompe, está mal)

1. **Σ est_X de las manzanas de un barrio + resto_X = X oficial**, en todos los barrios (tolerancia 0,01).
2. **Códigos geográficos siempre `str`** con ancho fijo: dpto 2, distrito 2, bar_loc 3, manzana 5, `cod_barrio` 7 y `clave` 12. Nunca convertirlos a int.
3. **`data/raw/` nunca se modifica.** La limpieza va en `load.py` y cada paso registra su conteo en el log y en `attrs["limpieza"]`.
4. **Todo `est_*` va con `tipo_dato = "ESTIMACION"`.** No se redondea a enteros.
5. **Solo se reparten campos con `se_estima = si`** en el diccionario. Los campos `viv1`, `viv3`, `viv15..73` y `hog1..12` no tienen etiqueta oficial: **no inferir su significado**.
6. **Los archivos exportados tienen solo `Polygon`/`MultiPolygon`.** En GeoJSON no se usa la opción `RFC7946` de GDAL, porque rompe polígonos.
7. Un punto de vivienda se asigna a una manzana solo si `clave[:7] == cod_barrio` del punto.

## Reglas de acceso a fuentes

- En `geonode.ine.gov.py` usar **solo `/geoserver/`**: el robots.txt prohíbe `/api/`.
- Mantener la pausa de 2 s por host y los reintentos. Toda descarga pasa por `Downloader.save()` para quedar en el manifiesto.
- No eludir CAPTCHAs ni accesos restringidos. No intentar identificar personas.
- No inventar URLs, cifras ni significados de campos. Si falta un dato, documentarlo como vacío.

## Ejecución

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python -m censo_py.process.build      # requiere data/raw (extract.run) o el Release
.venv\Scripts\python -m censo_py.process.export
.venv\Scripts\python -m censo_py.validate.compare
.venv\Scripts\python -m censo_py.validate.report
```

No hay suite de tests. La verificación es `validate.compare`: los 263 distritos deben emparejarse y las diferencias deben seguir siendo las documentadas en `docs/metodologia.md`. También sirve `validate.spotcheck <cod_barrio>`, que debe terminar en `RESULTADO: OK`.

## Estilo

- Textos, logs y documentación en español.
- Cambios pequeños, con un commit que explique el porqué.
- Si cambias un conteo de limpieza o un resultado, actualiza `docs/metodologia.md` y `docs/decisiones.md`.
