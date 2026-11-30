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
4. **Hogares:** los campos `hog*` no tienen definición oficial confirmada, así que no se estiman todavía (ver `docs/borrador_solicitud_INE.md`).
5. **Edad:** solo hay tres grandes grupos (0–14, 15–64, 65+) en la capa de barrios.
