# Censo Paraguay 2022 a nivel manzano (Ciudata · DA-330)

Pipeline reproducible para extraer, procesar y validar el Censo Nacional de Población y
Viviendas 2022 (INE Paraguay) a nivel manzana.

Jira: DA-331 (extracción) · DA-332 (procesamiento) · DA-333 (validación).

## Estado
- Factibilidad (30/11/2026): hecha, ver [docs/factibilidad_piloto.md](docs/factibilidad_piloto.md). Opción A aprobada.
- **DA-331 y DA-332 (30/11/2026): primera versión nacional** en `data/output/censo2022_paraguay_manzanas.gpkg`. Ver [docs/metodologia.md](docs/metodologia.md).
- **DA-333 (02/12/2026): validación hecha.** Reporte: [docs/reporte_calidad.html](docs/reporte_calidad.html). Ábrelo con `.er_reporte.ps1` para ver el mapa de calles (con doble clic OpenStreetMap bloquea el fondo).
- **Datos navegables:** `data/output/export/` tiene un GeoJSON de manzanas por departamento, barrios en GeoJSON y tablas CSV para Excel (`python -m censo_py.process.export`).
- **Cómo auditar la extracción y la base:** [docs/como_revisar.md](docs/como_revisar.md).
- Fuentes, licencias y robots.txt: [docs/inventario_fuentes.md](docs/inventario_fuentes.md).

## Instalación (Windows)
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```
Para descomprimir la cartografía `.rar` del INE se necesita 7-Zip (`C:\Program Files\7-Zip\7z.exe`).

## Uso
```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python -m censo_py.extract.pilot      # descarga del piloto
.venv\Scripts\python notebooks\01_factibilidad_piloto.py
```

## Estructura
```
config/sources.yaml          todas las URLs, capas y parámetros HTTP
config/diccionario_barloc.csv  significado de los campos (con evidencia)
src/censo_py/extract/        descargas: http.py (pausas, reintentos, manifiesto), wfs.py
notebooks/                   exploración y factibilidad (solo lectura)
data/raw/                    datos crudos, nunca se modifican; _manifest.csv = origen, fecha y hash
data/processed/              derivados (p. ej. .rar descomprimidos)
data/output/                 entregables
logs/                        un log por ejecución
docs/                        inventario, factibilidad, metodología, borrador de solicitud al INE
```

## Reglas
- Respetar robots.txt: en geonode.ine.gov.py solo se usa `/geoserver/` (WFS); `/api/` está prohibido.
- Pausa de 2 s entre solicitudes al mismo host y reintentos con espera exponencial.
- Códigos geográficos siempre como texto (ceros a la izquierda).
- Fuente: Instituto Nacional de Estadística (INE), Paraguay, bajo la Licencia de Uso de la
  Información Pública (Ley 5282/2014). Este proyecto no es un producto oficial del INE.
