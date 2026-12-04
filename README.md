# Censo Paraguay 2022 a nivel manzana (Ciudata · DA-330)

Pipeline reproducible que descarga del INE el **Censo Nacional de Población y Viviendas 2022** de Paraguay, lo procesa y entrega **población, sexo, edad, viviendas y servicios por manzana** para todo el país, más la validación contra las cifras oficiales.

> ⚠️ **Las cifras por manzana son una ESTIMACIÓN.** El INE publica el censo hasta barrio/localidad; no publica cifras por manzana (secreto estadístico). Cada barrio se reparte entre sus manzanas en proporción a los puntos de viviendas del propio INE. Los campos estimados empiezan con `est_` y llevan `tipo_dato = ESTIMACION`.

Jira: DA-330 · DA-331 (extracción) · DA-332 (procesamiento) · DA-333 (validación). Responsable: Sergio Arias.

## En números

| | |
|---|---|
| Manzanas en la base | **105.890** (polígonos oficiales de la cartografía censal 2022) |
| Barrios/localidades con cifras oficiales | 7.995 |
| Puntos de viviendas del INE usados como peso | 1.785.876 |
| Población que cae en manzanas | 4,28 M de 6,11 M (**70 %**); el resto es rural disperso y queda en `barrios_resto` |
| Manzanas + resto vs. cifra oficial, por barrio | Idéntico en los 7.995 barrios |
| Base vs. tabulados oficiales del INE | 10/18 departamentos y 240/263 distritos idénticos; país −263 personas (−0,004 %) por inconsistencias entre dos publicaciones del INE |

Detalle en el [reporte de calidad](docs/reporte_calidad.html). Descárgalo y ábrelo en el navegador, o ejecuta `.\ver_reporte.ps1` para verlo con el mapa de calles.

## Descargar los datos

Los datos no están en el repositorio: pesan más de lo que Git admite (GeoPackage de 120 MB). Están en **[Releases](../../releases)**:

| Archivo | Contenido | Para |
|---|---|---|
| `censo2022_paraguay_manzanas.gpkg.zip` | GeoPackage con todas las capas (abajo) | QGIS / ArcGIS / Python. **Es el entregable principal** |
| `export_geojson_csv.zip` | Un GeoJSON de manzanas por departamento, barrios en GeoJSON y todas las tablas en CSV | Web, geojson.io, Excel |
| `validacion_csv.zip` | Comparaciones contra los cuadros oficiales del INE | Auditoría |

Con la CLI de GitHub: `gh release download --repo SergioArias3313/Censo-Paraguay`

**Capas del GeoPackage**

| Capa | Qué tiene |
|---|---|
| `manzanas_estimacion` | Cada manzana con sus códigos, el conteo de puntos de viviendas y las 18 variables estimadas (`est_*`) |
| `barrios_oficial` | Los 7.995 barrios con todas las cifras oficiales del INE, incluidos los campos sin etiqueta (`viv*`, `hog*`) |
| `barrios_resto` | Parte de cada barrio que no cae en ninguna manzana |
| `diccionario`, `metadatos` | Definición de campos, fuentes, fechas de descarga, licencia y estadísticas de limpieza |

Qué es cada variable y cómo se calculó: **[docs/diccionario_datos.md](docs/diccionario_datos.md)**.

## Cómo se calculó, en corto

1. **Tres insumos, todos del INE:** polígonos de manzana (cartografía censal 2022, SHP), cifras por barrio (capa de barrios del Portal Geoestadístico) y un punto por cada vivienda particular ocupada (capas `viviendas_<depto>` del mismo GeoServer).
2. **Se cuentan los puntos de viviendas dentro de cada manzana.** Solo cuentan los que traen el mismo código de barrio que la manzana.
3. **Se reparte el barrio:** `est_X = X del barrio × (puntos de la manzana / puntos del barrio)`. El denominador incluye los puntos fuera de manzanas, así que manzanas + `barrios_resto` = cifra oficial, exacto.

Ejemplo: un barrio con 645 habitantes y 187 viviendas. Una manzana con 25 viviendas recibe 645 × 25 / 187 = **86,2 personas**.

Método, supuestos y limitaciones: [docs/metodologia.md](docs/metodologia.md). Por qué se hizo así: [docs/decisiones.md](docs/decisiones.md).

## Instalación

Requiere Python 3.11 y 7-Zip, para descomprimir los `.rar` de cartografía del INE. En Windows se busca en `C:\Program Files\7-Zip\7z.exe`; en otro sistema, `7z` debe estar en el PATH y leer RAR5.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

## Ejecutar el pipeline

Cada paso es un módulo y deja un log en `logs/`. Desde cero tarda unos 30 minutos, casi todo en la descarga, por las pausas de cortesía al servidor del INE.

| Paso | Comando | Produce |
|---|---|---|
| 1. Descargar (DA-331) | `python -m censo_py.extract.run` | `data/raw/` + `data/raw/_manifest.csv`. Reanudable; `--depto 11 00` limita departamentos y `--skip viviendas` omite pasos |
| 2. Construir la base (DA-332) | `python -m censo_py.process.build` | `data/output/censo2022_paraguay_manzanas.gpkg` |
| 3. Exportar | `python -m censo_py.process.export` | `data/output/export/` (GeoJSON + CSV), verificando que solo haya polígonos |
| 4. Validar (DA-333) | `python -m censo_py.validate.compare` | `data/output/validacion/*.csv` |
| 5. Reporte | `python -m censo_py.validate.report` | `docs/reporte_calidad.html` |
| Auditar un barrio | `python -m censo_py.validate.spotcheck 1103014 [--url]` | Vuelve a consultar al INE en vivo y compara |

Si solo quieres trabajar con la base, no hace falta ejecutar nada: descarga el Release.

## Estructura

```
config/sources.yaml            todas las URLs, capas y parámetros HTTP (nada escondido en el código)
config/diccionario_barloc.csv  significado de los campos del INE, con la evidencia de cada etiqueta
src/censo_py/
  extract/   http.py (pausas, reintentos, manifiesto) · wfs.py (paginación WFS) · run.py (qué se descarga)
  process/   load.py (lectura y limpieza) · estimate.py (reparto) · build.py (GeoPackage) · export.py
  validate/  official.py (Excel oficial) · compare.py · report.py · spotcheck.py (auditoría en vivo)
data/raw/          crudos tal cual llegaron (no versionados, salvo _manifest.csv)
data/processed/    derivados intermedios (p. ej. .rar descomprimidos)
data/output/       entregables
docs/              metodología, decisiones, diccionario, fuentes, guía de auditoría, reporte
AGENTS.md          contexto para asistentes de IA que trabajen en el código
```

## Reglas del proyecto (no romperlas al modificar)

- **No inventar datos, URLs ni cifras.** Cada dato tiene fuente y fecha de descarga en el manifiesto.
- **Los crudos no se modifican.** Toda limpieza ocurre al leerlos (`process/load.py`); `raw/`, `processed/` y `output/` van separados.
- **Los códigos geográficos son texto** para no perder ceros a la izquierda (`00` = Asunción).
- **Toda cifra por manzana se rotula ESTIMACIÓN.** Solo se reparten conteos con etiqueta oficial confirmada; los campos sin etiqueta no se interpretan.
- **Respeto al servidor del INE:** su robots.txt prohíbe `/api/` y solo se usa `/geoserver/`. Pausa de 2 s por servidor y reintentos con espera creciente. No se eluden CAPTCHAs ni accesos restringidos.

## Preguntas frecuentes

Son las preguntas que surgieron durante el desarrollo, con sus respuestas.

**¿El INE tiene datos del censo por manzana?**
No. El nivel más fino con cifras es barrio/localidad. Las manzanas existen solo como polígonos con códigos. Por eso se estima (opción A, aprobada el 30/11/2026). Las alternativas descartadas están en [decisiones.md](docs/decisiones.md).

**¿De dónde salen las manzanas? ¿Las definimos nosotros?**
No. Son los polígonos oficiales de la *Cartografía Digital 2022* del INE (`ine.gov.py/microdatos/cartografia-digital-2022.php`), un `.rar` por departamento con `Manzanas_<Departamento>.shp`. Solo se limpiaron: duplicados, geometrías inválidas, manzanas sin superficie, etc. Ver la tabla de limpieza en la metodología.

**¿Puedo saber a qué barrio pertenece cada manzana?**
Sí, viene en el código: los primeros 7 dígitos de la `clave` son el `cod_barrio`. La capa de manzanas trae códigos y no nombres; el nombre se obtiene uniendo con `barrios_oficial` por `cod_barrio`. En QGIS se hace con Propiedades → Uniones.

**¿Qué es cada variable que veo en QGIS?**
Ver [diccionario_datos.md](docs/diccionario_datos.md). En resumen:
- códigos (`clave`, `dpto`, `distrito`, `bar_loc`, `manzana`, `cod_barrio`);
- pesos (`n_viv_puntos` = puntos de viviendas dentro de la manzana, `puntos_barrio`, `proporcion_barrio`);
- estimaciones `est_*` = cifra del barrio × `proporcion_barrio`;
- control (`tipo_dato`, `estado`, `n_partes`, `fuente_archivo`).

`area` viene del INE sin documentar; no la uses sin confirmarla.

**¿Por qué una manzana tiene 6 puntos de vivienda pero `est_viv_particulares` = 5,32?**
Los puntos del INE no coinciden exactamente con su cifra oficial de viviendas particulares. Por ejemplo, un barrio con 630 puntos tiene 559 viviendas oficiales. Los puntos se usan como peso y la cifra que se reparte es la oficial.

**¿Por qué los valores tienen decimales, como 0,0095 ranchos?**
Es una proporción del barrio, no un conteo. Si el barrio tiene 1 rancho, cada manzana recibe su parte de ese 1. Redondear rompería las sumas. Estos valores tienen sentido sumados sobre varias manzanas.

**En el reporte, ¿qué es "Base" y qué es "Oficial INE"?**
"Oficial INE" es el Excel de resultados finales del INE (*Estructura de la población por edad y sexo 2022*): la referencia, que no se toca. "Base" es la suma de nuestro GeoPackage (manzanas + resto), agrupada por distrito o departamento. Si el proceso está bien, deben coincidir.

**¿Por qué algunos distritos no coinciden?**
El INE asigna algunas localidades a un distrito en su capa de barrios y a otro en sus tablas. Por eso las diferencias vienen en pares opuestos, por ejemplo Loma Plata −132 y Boquerón +132: son las mismas personas anotadas en otro distrito. Por barrio, la base reproduce exactamente al INE.

**¿Cómo audito el scraping sin confiar en el código?**
Ver [docs/como_revisar.md](docs/como_revisar.md). Hay tres formas:
- `validate.spotcheck <barrio>` vuelve a pedirle los datos al INE en ese momento y los compara con la base;
- `data/raw/_manifest.csv` tiene la URL, la fecha y el SHA-256 de cada descarga;
- el portal `portalgeoestad.ine.gov.py` muestra las cifras de cada barrio para compararlas a mano.

**¿Por qué el mapa del reporte dice "Access blocked" o sale sin calles?**
OpenStreetMap no entrega su mapa a páginas abiertas con doble clic (`file://`). El reporte lo detecta y muestra el mapa sin fondo. Para ver las calles, usa `.\ver_reporte.ps1`, que levanta un servidor local.

**¿Por qué QGIS ofrecía dos capas (polígonos y "MultiLineString") al importar un GeoJSON?**
Era un error de exportación, corregido el 04/12/2026:
- la opción `RFC7946` de GDAL rompía unos 250 polígonos;
- 170 manzanas del INE no tienen superficie: son un contorno sin interior y no tienen viviendas.

Se quitó esa opción y se excluyeron esas manzanas. Ahora la exportación falla si un archivo tiene algo que no sea polígono. Si tienes GeoJSON anteriores a esa fecha, vuelve a descargarlos.

**¿Por qué hay 18 archivos si Paraguay tiene 17 departamentos?**
El código `00` es Asunción, la capital. Es un distrito que no pertenece a ningún departamento, pero el INE la publica junto a ellos. Son 17 departamentos + Asunción = 18, igual que en el Cuadro 1 oficial.

**¿Por qué no hay datos de hogares por manzana?**
Los campos `hog1`…`hog12` y la mayoría de `viv*` no tienen etiqueta oficial en ninguna fuente publicada. No se interpretaron por cuenta propia: se conservan tal cual en `barrios_oficial` y se pidió su definición al INE. Cuando se confirmen, basta con completarlos en `config/diccionario_barloc.csv` con `se_estima = si` y reconstruir.

**¿Por qué GeoPackage y no PostGIS?**
No hay servidor. Un GeoPackage es un solo archivo que se abre en QGIS o ArcGIS y se puede compartir directamente.

**¿Qué falta o qué limitaciones tiene?**
- El 30 % de la población es rural dispersa y no cae en ninguna manzana.
- La edad viene solo en 3 grupos (0–14, 15–64, 65+).
- Hogares no está estimado.
- El reparto supone que las viviendas de un mismo barrio son parecidas entre sí: edificios o asentamientos atípicos quedan suavizados al promedio del barrio.

La lista completa de vacíos está en el reporte de calidad.

## Documentación

| Documento | Para qué |
|---|---|
| [docs/diccionario_datos.md](docs/diccionario_datos.md) | Cada campo de cada capa y cómo se calcula |
| [docs/metodologia.md](docs/metodologia.md) | Método, supuestos, limpieza y resultados nacionales |
| [docs/decisiones.md](docs/decisiones.md) | Qué se decidió, cuándo y con qué evidencia |
| [docs/inventario_fuentes.md](docs/inventario_fuentes.md) | Fuentes, licencias y robots.txt |
| [docs/como_revisar.md](docs/como_revisar.md) | Guía para auditar la extracción y la base |
| [docs/reporte_calidad.html](docs/reporte_calidad.html) | Validación contra cifras oficiales, vacíos y mapa de muestra |
| `git log` | El porqué de cada cambio |

## Fuente y licencia de los datos

Instituto Nacional de Estadística (INE), Paraguay: cartografía censal 2022, Portal Geoestadístico y resultados finales del CNPV 2022. Se usan bajo la Licencia de Uso de la Información Pública (Ley 5282/2014), que exige citar la fuente y la fecha de actualización. **Este proyecto no es un producto oficial del INE.**
