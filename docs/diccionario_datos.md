# Diccionario de datos

Qué es cada campo del entregable `censo2022_paraguay_manzanas.gpkg` (y de sus copias en GeoJSON/CSV), de dónde sale y cómo se calcula.

**Naturaleza del dato:**
- **oficial**: copiado tal cual del INE (solo se rellenan ceros a la izquierda en los códigos).
- **observado**: conteo hecho por nosotros sobre datos del INE (puntos dentro de polígonos).
- **calculado**: derivado por el pipeline (proporciones, estados).
- **ESTIMACIÓN**: cifra repartida desde el barrio. Nunca es un dato publicado por el INE.

Todos los códigos geográficos son **texto** para conservar los ceros a la izquierda (`00` = Asunción). Coordenadas en EPSG:4326.

## Cómo se arma un código

```
clave de manzana (12):  11 03 014 00250
                        │  │  │   └─ manzana (5)
                        │  │  └───── barrio/localidad (3)   014 = Tres Bocas
                        │  └──────── distrito (2)           03  = Fernando de la Mora
                        └─────────── departamento (2)       11  = Central
cod_barrio (7) = primeros 7 dígitos de la clave = 1103014
```

Departamentos: `00` Asunción (distrito capital, no pertenece a ningún departamento) y `01`–`17` los 17 departamentos. Por eso hay 18 archivos por departamento.

## Capa `manzanas_estimacion` (105.890 manzanas, polígonos)

### Identificación (oficial, de la cartografía censal 2022)

| Campo | Qué es |
|---|---|
| `clave` | Código único de manzana, 12 dígitos. Se reconstruye desde sus partes porque 23 claves de la fuente tenían 11 dígitos |
| `dpto` | Departamento (2) |
| `distrito` | Distrito dentro del departamento (2) |
| `area` | Código de área tal como viene en el SHP del INE. Probablemente urbano/rural, pero **el INE no lo documenta**: no usar sin confirmar |
| `bar_loc` | Barrio o localidad dentro del distrito (3) |
| `manzana` | Número de manzana dentro del barrio (5) |
| `cod_barrio` | `dpto + distrito + bar_loc` (7). Llave para unir con `barrios_oficial` y obtener los nombres |
| `fuente_archivo` | Shapefile del INE del que sale el polígono |
| `n_partes` | Cuántas piezas con la misma clave se unieron en un solo multipolígono (casi siempre 1) |

La capa de manzanas no trae nombres. Para ver el nombre del barrio, distrito o departamento, une con `barrios_oficial` por `cod_barrio`.

### Pesos del reparto

| Campo | Naturaleza | Cálculo |
|---|---|---|
| `n_viv_puntos` | observado | Puntos de viviendas particulares ocupadas del INE que caen **dentro** de la manzana **y** cuyo código de barrio es el de la manzana. No es la cifra oficial de viviendas (ver `decisiones.md` §1) |
| `puntos_barrio` | observado | Todos los puntos con ese código de barrio, dentro y fuera de manzanas |
| `proporcion_barrio` | calculado | `n_viv_puntos / puntos_barrio`. Vacío si el barrio no tiene puntos |

### Estimaciones `est_*` (ESTIMACIÓN)

Todas se calculan igual:

```
est_X = X del barrio (oficial, capa barrios_oficial) × proporcion_barrio
```

Llevan decimales a propósito: redondear rompería las sumas (hombres + mujeres = total) y aparentaría una precisión que no existe. Valores muy chicos (p. ej. `est_viv_rancho = 0,0095`) solo tienen sentido sumados sobre varias manzanas.

| Campo | Variable del barrio que se reparte | Campo INE |
|---|---|---|
| `est_pob_total` | Población total | `pob1` |
| `est_pob_hombres` | Hombres | `pob2` |
| `est_pob_mujeres` | Mujeres | `pob3` |
| `est_pob_0_14` | Población de 0 a 14 años | `pob4` |
| `est_pob_15_64` | Población de 15 a 64 años | `pob5` |
| `est_pob_65_mas` | Población de 65 años y más | `pob6` |
| `est_viv_particulares` | Viviendas particulares | `viv2` |
| `est_viv_energia_electrica` | Viviendas con energía eléctrica | `viv4` |
| `est_viv_agua_corriente` | Viviendas con agua corriente | `viv5` |
| `est_viv_desague_cloacal` | Viviendas con desagüe cloacal | `viv6` |
| `est_viv_recoleccion_basura` | Viviendas con recolección de basura | `viv7` |
| `est_viv_desague_sanitario` | Viviendas con desagüe sanitario | `viv8` |
| `est_viv_casa_duplex` | Casa / dúplex | `viv9` |
| `est_viv_rancho` | Rancho | `viv10` |
| `est_viv_departamento` | Departamento o piso | `viv11` |
| `est_viv_inquilinato` | Pieza de inquilinato | `viv12` |
| `est_viv_improvisada` | Vivienda improvisada | `viv13` |
| `est_viv_otra_particular` | Otra vivienda particular | `viv14` |

Comprobaciones que cumplen los datos: hombres + mujeres = total; 0–14 + 15–64 + 65+ = total; la suma de los seis tipos de vivienda = viviendas particulares.

### Control

| Campo | Valores |
|---|---|
| `tipo_dato` | Siempre `ESTIMACION` |
| `estado` | `estimado` (caso normal, 105.784) · `barrio_sin_datos_oficiales` (el código de barrio no existe en la capa de barrios del INE, 103) · `barrio_sin_puntos` (el barrio no tiene ningún punto de vivienda, 3) · `barrio_con_cifras_vacias` (el INE publica el barrio sin cifras) |

### Ejemplo trabajado (manzana `000005550400`, Asunción)

- 6 puntos dentro de la manzana; 630 en todo el barrio → `proporcion_barrio` = 6 / 630 = 0,00952.
- Población del barrio ≈ 1.722 → `est_pob_total` = 1.722 × 0,00952 ≈ 16,4.
- `est_viv_particulares` = 5,32 aunque hay 6 puntos: en ese barrio el INE marcó 630 puntos y publicó 559 viviendas particulares (559 × 0,00952 = 5,32).

## Capa `barrios_oficial` (7.995 barrios, polígonos)

Copia de la capa `geonode:barloc_absoluto_16_12_25` del INE.

| Campos | Qué son |
|---|---|
| `cod_barrio` = `codigo_ine` | Código de barrio (7). En la fuente, `cod_dis` y `cod_bar_lo` perdieron ceros en ~700 filas; se rellenan y coinciden al 100 % con `codigo_ine` |
| `cod_dep`, `departamento`, `cod_dis`, `distrito`, `cod_bar_lo`, `barrio` | Códigos y nombres oficiales |
| `pob_*`, `viv_*` con nombre | Mismas variables de la tabla anterior, cifra oficial del barrio |
| `edad_mediana` (`pob7`), `ind_envejecimiento` (`pob8`), `rel_dependencia` (`pob9`), `ind_feminidad` (`pob10`) | Índices oficiales. **No se reparten** porque no son sumables |
| `viv1`, `viv3`, `viv15`…`viv73`, `hog1`…`hog12` | Campos que el INE publica **sin etiqueta**. Se conservan tal cual, sin interpretar ni estimar. `viv64` viene como texto |

La evidencia de cada etiqueta está en [`config/diccionario_barloc.csv`](../config/diccionario_barloc.csv) (columna `evidencia`).

## Capa `barrios_resto` (sin geometría)

La parte de cada barrio que **no** cae en ninguna manzana (vivienda rural dispersa, puntos en manzanas de otro barrio).

| Campo | Cálculo |
|---|---|
| `cod_barrio` | Código de barrio |
| `puntos_barrio` | Total de puntos del barrio |
| `puntos_en_manzanas` | Puntos asignados a manzanas del barrio |
| `manzanas` | Manzanas del barrio en la base |
| `proporcion_fuera_manzanas` | `1 − Σ proporcion_barrio` de sus manzanas (1 si el barrio no tiene puntos) |
| `resto_*` | Cifra oficial × `proporcion_fuera_manzanas` (ESTIMACIÓN) |

**Identidad que se cumple en los 7.995 barrios:** `Σ est_X de sus manzanas + resto_X = X oficial` (diferencia máxima 0,004 por redondeo).

## Tablas `diccionario` y `metadatos` (dentro del GeoPackage)

- `diccionario`: versión resumida de este documento (capa, campo, descripción, naturaleza).
- `metadatos`: título, fuente, licencia, fechas de descarga (UTC), número de archivos crudos, método y estadísticas de limpieza y asignación de puntos.

## Archivos de validación (`validacion/*.csv`)

Generados por `python -m censo_py.validate.compare`: comparación por departamento, por distrito y por barrio de Asunción contra los cuadros oficiales del INE, y cómo se emparejó cada distrito. Prefijos de columna: `base_*` (nuestro GeoPackage: manzanas + resto), `oficial_*` (Excel del INE), `dif_*` = base − oficial, `en_manzanas_pob` (población que cae en manzanas) y `pct_pob_en_manzanas`. En `distritos.csv`, `metodo` indica si el distrito se emparejó por nombre o por orden de código.
