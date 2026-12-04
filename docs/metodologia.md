# Metodología: estimación del Censo 2022 por manzana

Aprobada: opción A, 30/11/2026 (Sergio Arias). Código: `src/censo_py/process/estimate.py`.

## Por qué es una estimación

El INE publica las cifras del CNPV 2022 hasta **barrio/localidad**. Por secreto estadístico no publica cifras por manzana. Todo campo `est_*` de la capa `manzanas_estimacion` es, por lo tanto, una **ESTIMACIÓN** y debe presentarse así.

## Insumos (todos del INE)

| Insumo | Uso |
|---|---|
| Cartografía censal 2022, manzanas (SHP en `.rar` por departamento) | Polígonos y clave de 12 dígitos |
| Puntos de viviendas particulares ocupadas (WFS `viviendas_*`, 18 departamentos + comunidades indígenas) | Peso de cada manzana |
| Barrios/localidades con indicadores Censo 2022 (WFS `barloc_absoluto_16_12_25`) | Cifras oficiales a repartir |

## Cálculo

Para cada barrio *b* y cada manzana *m* de *b*:

```
proporcion_m = puntos del INE dentro de m cuyo código de barrio es b
               / todos los puntos del INE con código de barrio b
est_X_m      = X_b (oficial) × proporcion_m
```

- El denominador incluye los puntos que **no caen en ninguna manzana**, por ejemplo la vivienda rural dispersa. Esa parte queda en la tabla `barrios_resto`. Así, para cada barrio se cumple que suma de manzanas + resto = cifra oficial. Verificado en el piloto con diferencias menores a 0,001 por redondeo.
- Un punto que cae en una manzana de **otro** barrio según su código no se asigna a esa manzana; se cuenta como "fuera de manzana" de su propio barrio.
- Solo se reparten **conteos con definición confirmada** (`config/diccionario_barloc.csv`, `se_estima = si`). Los índices (edad mediana, envejecimiento, etc.) no se reparten; están en `barrios_oficial`.
- Los valores estimados quedan con decimales a propósito: redondearlos rompería la consistencia (hombres + mujeres = total) y aparentaría una precisión que no existe.

## Supuesto principal y limitaciones

1. **Supuesto:** las viviendas de un mismo barrio tienen, en promedio, la misma composición (personas por vivienda, sexo, edad, servicios). Las manzanas atípicas, como edificios de departamentos o asentamientos, quedan suavizadas hacia el promedio del barrio.
2. **Puntos vs. cifra oficial:** los puntos no coinciden exactamente con `viv2` (viviendas particulares). En Fernando de la Mora hay un 3,4 % más de puntos. Esto no afecta los totales, porque se usan proporciones dentro del barrio, pero `n_viv_puntos` no debe presentarse como cifra oficial de viviendas.
3. **Viviendas colectivas** (hogares de ancianos, cuarteles, etc.): no tienen puntos. Su población, si está incluida en `pob1`, se reparte entre las viviendas particulares del barrio.
4. **Hogares:** los campos `hog*` no tienen definición oficial confirmada, así que no se estiman todavía. Se pidió su definición al INE (ver `docs/decisiones.md` §4).
5. **Edad:** solo hay tres grandes grupos (0–14, 15–64, 65+) en la capa de barrios.

## Limpieza de insumos (automática, en `process/load.py`)

Los datos crudos no se modifican: toda corrección se aplica al leerlos.

| Problema en la fuente | Casos | Tratamiento |
|---|---:|---|
| Capa de barrios: `cod_dis` y `cod_bar_lo` sin ceros a la izquierda | ~700 filas | Relleno con ceros. El código resultante coincide al 100 % con `codigo_ine` (7 dígitos), que se usa como llave |
| Manzanas con clave de 11 dígitos (campo `manzana` sin cero inicial) | 23 | Clave reconstruida: dpto(2)+distrito(2)+barrio(3)+manzana(5) |
| Manzanas sin geometría | 75 | Excluidas (listadas en el log) |
| Polígonos degenerados (la reparación los deja como líneas) | 26 | Excluidos (listados en el log) |
| Manzanas sin superficie: contorno sin interior (< 1 m²), todas con 0 puntos de vivienda | 170 | Excluidas (listadas en el log) |
| Piezas astilla (< 1 m²) dentro de una manzana válida | 52 | Quitadas; la manzana conserva sus piezas reales |
| Geometrías inválidas | 71 | Reparadas con `make_valid` |
| Filas duplicadas exactas (misma clave y polígono) | 303 | Eliminadas |
| Varias piezas con la misma clave | 49 claves | Unidas en un multipolígono (`n_partes`) |

Resultado: de 106.535 filas en los SHP oficiales quedan **105.890 manzanas**, todas polígonos o multipolígonos.

Las áreas se miden en UTM 21S (EPSG:32721). Ninguna exclusión cambia los totales: la población de los puntos que no caen en una manzana va a `barrios_resto`.

**Exportación GeoJSON** (`process/export.py`): coordenadas con 6 decimales y sin la opción RFC7946 de GDAL, que junto con el redondeo convertía unos 250 polígonos válidos en líneas o colecciones. Tras escribir cada archivo se relee y se exige que tenga solo polígonos y el mismo número de manzanas que el GeoPackage.

El WFS `manzanas_censo2022` (versión posterior, abril 2026) difiere del SHP en unas 250 claves. Se usa el SHP por ser la descarga directa oficial.

## Resultados nacionales (corrida del 30/11/2026)

| | Valor |
|---|---|
| Puntos de viviendas del INE | 1.785.876 |
| … dentro de una manzana de su mismo barrio | 1.224.232 (68,6 %) |
| … fuera de toda manzana (rural disperso) | 559.027 (31,3 %) |
| … en una manzana de otro barrio (no asignados) | 2.617 (0,15 %) |
| … con un código de barrio inexistente en la capa de barrios | 416 |
| Población asignada a manzanas | 4,28 M de 6,11 M (**70,0 %**); el resto está en `barrios_resto` |
| Conciliación por barrio (manzanas + resto vs. oficial) | Diferencia máxima 0,004 (redondeo) |
| Barrios con cifras vacías en la fuente | 23 (sin manzanas; no se rellenan) |
| Barrios sin ningún punto de vivienda | 19 (2.635 personas; quedan íntegros en el resto) |
| Total de la capa de barrios vs. tabulado oficial del INE (Cuadro 1) | 6.109.640 vs. 6.109.903 (−263; −0,004 %) |

## Validación (DA-333, 02/12/2026)

Detalle completo, vacíos de información y mapa de muestra en `docs/reporte_calidad.html`.

- **Por barrio:** manzanas + resto = cifra oficial en los 7.995 barrios (diferencia máxima 0,004).
- **Por departamento (Cuadro 1 del INE):** 10 de 18 idénticos; el resto difiere en 150 personas como máximo.
- **Por distrito (Cuadros 1.2–1.18):** los 263 distritos se emparejaron por nombre y 240 son idénticos. Los 23 restantes difieren en pares opuestos (p. ej. Loma Plata −132 / Boquerón +132): son localidades asignadas a otro distrito en la capa de barrios del INE. Neto país: −263 personas (−0,004 %).
- **Asunción por barrio (Cuadro 1.1):** los 67 barrios coinciden; uno difiere solo en la ortografía del nombre (Linch / Lynch).
- **Muestra en mapa:** 6 barrios con semilla fija. Las manzanas coinciden con el trazado de calles de OpenStreetMap y los puntos caen dentro de las manzanas.
- **Auditoría en vivo:** `validate.spotcheck` volvió a consultar al INE (barrios 1604013 y 0000006) y todo coincide.
