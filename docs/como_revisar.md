# Cómo revisar la extracción y la base

Guía para auditar, sin confiar en lo que dice el código, que los datos se descargaron bien y que la base es correcta. Va de lo más rápido a lo más profundo. Si no ejecutaste el pipeline, descarga los datos desde los Releases del repositorio y descomprímelos en `data/output/` (el GeoPackage y las carpetas `export/` y `validacion/`). Los pasos 1 y 2 funcionan sin datos locales; el 3 requiere `data/raw/`, que se obtiene con `extract.run`. Todos los comandos se ejecutan en PowerShell desde la carpeta del proyecto, después de:

```powershell
$env:PYTHONPATH = "src"
```

## 1. Auditar un barrio contra el INE en vivo (5 minutos)

Elige cualquier barrio (código INE de 7 dígitos: departamento + distrito + barrio). El script lo vuelve a pedir **en este momento** al servidor del INE, sin usar los archivos descargados, y lo compara con el entregable:

```powershell
.venv\Scripts\python -m censo_py.validate.spotcheck 1103014
```

Compara las 22 variables oficiales, los puntos de viviendas por manzana y que manzanas + resto = cifra oficial. Termina con `RESULTADO: OK` o con la lista de diferencias.

Si prefieres verlo con tus ojos en el navegador:

```powershell
.venv\Scripts\python -m censo_py.validate.spotcheck 1103014 --url
```

Imprime las mismas URLs que usa el pipeline. Ábrelas en el navegador y verás el GeoJSON que entrega el INE.

## 2. Comparar con el portal del INE (10 minutos)

1. Abre https://portalgeoestad.ine.gov.py → Marco geoestadístico → Indicadores Censo 2022 → "Barrios/Localidades con indicadores Censo 2022".
2. Haz clic en un barrio del mapa: el portal muestra población, hombres, mujeres, viviendas, etc.
3. Busca ese mismo barrio en la capa `barrios_oficial` del GeoPackage (QGIS) o en el reporte. Los valores deben ser idénticos.

Así se confirmó el diccionario de campos (`config/diccionario_barloc.csv`, columna "evidencia").

## 3. Ver qué se descargó, de dónde y cuándo

- **`data/raw/_manifest.csv`** (ábrelo en Excel): una fila por archivo descargado, con la URL, los parámetros de la consulta, la fecha y hora (UTC), el tamaño y la huella SHA-256. Si unes `url` + `?` + `params` obtienes la consulta exacta y puedes pegarla en el navegador.
- **`logs/extract_*.log`**: cada solicitud con su resultado HTTP, reintentos y pausas.
- **`data/raw/`**: los archivos tal cual llegaron, nunca modificados. Las páginas WFS son GeoJSON que puedes arrastrar a QGIS.

Para comprobar que un archivo crudo no cambió desde la descarga:

```powershell
Get-FileHash "data\raw\ine_cartografia\11 CENTRAL.rar" -Algorithm SHA256
```

El resultado debe ser igual a la columna `sha256` del manifiesto.

## 4. Leer el código (orden sugerido)

| Archivo | Qué mirar |
|---|---|
| `config/sources.yaml` | Todas las URLs, capas, pausas y reintentos. No hay URLs escondidas en el código |
| `src/censo_py/extract/http.py` | Cómo se descarga: pausa de 2 s por servidor, reintentos con espera creciente, escritura en el manifiesto |
| `src/censo_py/extract/wfs.py` | Paginación del WFS (5.000 registros por página, ordenados por `ogc_fid` para no saltar ni repetir) |
| `src/censo_py/extract/run.py` | Qué se descarga y en qué orden |
| `src/censo_py/process/load.py` | Limpieza (ceros a la izquierda, geometrías, duplicados), cada paso con su conteo en el log |
| `src/censo_py/process/estimate.py` | El reparto por manzana, unas 40 líneas |
| `src/censo_py/validate/compare.py` | La comparación contra los cuadros oficiales |

La historia de cambios, con el porqué de cada uno:

```powershell
git log --stat
```

## 5. Revisar la base en QGIS

Abre `data/output/censo2022_paraguay_manzanas.gpkg` (arrástralo a QGIS):

- `manzanas_estimacion`: simboliza por `est_pob_total` y ponla sobre OpenStreetMap. Las manzanas deben coincidir con las calles.
- Agrega las páginas de `data/raw/geoserver/viviendas_<depto>/todo/` para ver los puntos de viviendas que dan los pesos.
- Las tablas `diccionario` y `metadatos` explican cada campo y las fuentes.

## 6. Validación completa y reporte

```powershell
.venv\Scripts\python -m censo_py.validate.compare
```
```powershell
.venv\Scripts\python -m censo_py.validate.report
```

El primero genera los CSV de `data/output/validacion/` (departamentos, distritos, Asunción por barrio y cómo se emparejó cada distrito). El segundo genera `docs/reporte_calidad.html`, que trae las tablas, los vacíos de información y un mapa de muestra. Ábrelo en el navegador; necesita internet para el mapa base.

## 7. Repetir todo desde cero

Borra `data/raw` (o muévelo) y ejecuta el pipeline completo (unos 30 minutos). Las huellas del nuevo manifiesto deberían coincidir con las anteriores, salvo que el INE haya actualizado algún archivo.

```powershell
.venv\Scripts\python -m censo_py.extract.run
```
```powershell
.venv\Scripts\python -m censo_py.process.build
```
