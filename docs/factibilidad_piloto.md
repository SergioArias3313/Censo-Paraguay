# Factibilidad a nivel manzano: piloto Fernando de la Mora (Central)

Fecha: 30/11/2026 · Tarea: inicio de DA-331 · Script: `notebooks/01_factibilidad_piloto.py`

## Resultado: **no es posible obtener datos censales oficiales por manzana; sí hay una base sólida para estimarlos**

1. **El INE no publica cifras censales por manzana.** El nivel más fino con población, sexo, edad, hogares y servicios es **barrio/localidad**: 15 unidades en Fernando de la Mora y unas 4.000 en todo el país.
2. **Las manzanas existen como geometría con códigos**, sin atributos censales. En el piloto hay 1.305. La cartografía `.rar` y el WFS coinciden al 100 %. La clave tiene 12 dígitos: dpto(2) + distrito(2) + barrio(3) + manzana(5).
3. **El INE publica un punto por cada vivienda particular ocupada.** Esto no estaba identificado en la revisión previa. En el piloto hay 31.689 puntos:
   - el 100 % cae dentro de una manzana y ninguno cae en dos;
   - el barrio del punto coincide con el de la manzana en el 100 % de los casos;
   - 1.269 de las 1.305 manzanas tienen al menos una vivienda (mediana: 22 viviendas por manzana).
4. **Discrepancia a documentar.** En el distrito, los puntos (31.689) superan en un 3,4 % a `viv2` "Viviendas particulares" (30.644). La diferencia no va siempre en la misma dirección: en 12 barrios hay más puntos que `viv2` y en 3 hay menos. Los puntos no coinciden exactamente con ninguna columna publicada. Hasta que el INE lo aclare, el conteo de puntos no puede presentarse como cifra oficial de viviendas.

| Barrio | viv2 (oficial) | Puntos | Dif. |
|---|---:|---:|---:|
| Tres Bocas | 3.754 | 4.069 | +315 |
| Laguna Grande | 2.085 | 2.289 | +204 |
| Pitiantuta | 3.458 | 3.349 | −109 |
| Bernardino Caballero | 2.448 | 2.415 | −33 |
| Kokue Guasu | 2.230 | 2.200 | −30 |
| … (15 barrios en total) | **30.644** | **31.689** | **+1.045** |

## Opciones para llegar a manzana

| | Qué se entrega por manzana | Naturaleza |
|---|---|---|
| **A. Recomendada** | Conteo de puntos de viviendas del INE + población, sexo, edad, hogares y servicios **repartidos desde el barrio en proporción a los puntos de viviendas** del INE. Los totales por barrio cuadran exactamente con lo oficial | **ESTIMACIÓN** (rotulada), con pesos del propio censo |
| B. Alternativa del brief | Igual que A, pero con pesos de huellas de edificaciones (`OPEN_BUILDINGS_PY_1`) | ESTIMACIÓN; peor que A porque las huellas incluyen comercios, galpones, etc. |
| C. Sin estimar | Manzanas con conteo de puntos + vínculo a datos de barrio (sin repartir) | Dato observado, pero sin población por manzana |

La opción A requiere tu aprobación antes de implementarse (regla del brief).

## Limitaciones conocidas

- Edad solo en 3 grupos en la capa de barrios. Los grupos quinquenales figuran en el portal como indicadores; falta confirmar cómo descargarlos.
- Campos sin etiqueta oficial (`viv1`, `viv3`, `viv15..73`, `hog1..12`): no se usarán hasta tener su definición (portal, INE o la solicitud de acceso a la información).
- Viviendas colectivas: no están en los puntos (la capa dice "particulares ocupadas").
- REDATAM (`CPV2022`) no se revisó a fondo. Podría dar más variables por barrio, pero no se espera nivel manzana por secreto estadístico.
