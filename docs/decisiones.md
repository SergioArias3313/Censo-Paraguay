# Decisiones y su porqué

Registro cronológico de lo que se decidió en el proyecto, con la evidencia que lo respaldó. Sirve para que una persona (o una IA) que llega nuevo entienda por qué el pipeline es como es antes de cambiarlo.

## 1. Factibilidad: ¿hay datos del censo por manzana? (30/11/2026)

Se probó con un distrito piloto, **Fernando de la Mora (Central)**, antes de programar la extracción nacional.

**Conclusión: el INE no publica cifras censales por manzana, pero sí hay una base sólida para estimarlas.**

1. **El nivel más fino con cifras es barrio/localidad** (7.995 en el país, 15 en el piloto). Trae población total, sexo, tres grandes grupos de edad, índices, viviendas, servicios básicos y tipo de vivienda. Por secreto estadístico no hay cifras por manzana.
2. **Las manzanas existen solo como geometría con códigos**, sin atributos censales. En el piloto hay 1.305 y la cartografía `.rar` coincide al 100 % con el WFS `manzanas_censo2022`.
3. **El INE publica un punto por cada vivienda particular ocupada** (capas `geonode:viviendas_<depto>` del GeoServer del Portal Geoestadístico). No estaba en la revisión inicial de fuentes y es lo que hizo posible la opción A. En el piloto:
   - hay 31.689 puntos y el 100 % cae dentro de una manzana, sin ninguno en dos a la vez;
   - el barrio que trae el punto coincide con el de la manzana en el 100 % de los casos.
4. **Discrepancia documentada:** los puntos superan en un 3,4 % a `viv2` (viviendas particulares oficiales) en el piloto, y no en la misma dirección en todos los barrios: 12 tienen más puntos y 3 tienen menos. Por eso el conteo de puntos se usa como **peso**, nunca como cifra oficial.

| Barrio (piloto) | viv2 oficial | Puntos | Dif. |
|---|---:|---:|---:|
| Tres Bocas | 3.754 | 4.069 | +315 |
| Laguna Grande | 2.085 | 2.289 | +204 |
| Pitiantuta | 3.458 | 3.349 | −109 |
| … 15 barrios en total | **30.644** | **31.689** | **+1.045** |

## 2. Opción A: estimación por manzana con puntos de viviendas (aprobada 30/11/2026)

| | Qué tendría cada manzana | Por qué sí o no |
|---|---|---|
| **A (elegida)** | Cifras del barrio repartidas en proporción a los puntos de viviendas del INE | Pesos del propio censo; los totales de barrio cuadran exactos con lo oficial |
| B | Igual, con huellas de edificaciones como peso | Peor: las huellas incluyen comercios, galpones, etc. |
| C | Solo el conteo de puntos + vínculo al barrio | Dato observado, pero sin población por manzana |

Regla del encargo: toda cifra por manzana se rotula **ESTIMACIÓN** (`tipo_dato = ESTIMACION`, prefijo `est_`). Detalle del cálculo en [metodologia.md](metodologia.md).

## 3. Formato de entrega: GeoPackage (30/11/2026)

No hay servidor (se descartó PostGIS). Un GeoPackage es un solo archivo que se abre en QGIS/ArcGIS y se puede pasar a un colega. Además se exporta a GeoJSON por departamento y CSV para Excel (`process/export.py`).

## 4. Qué campos se reparten y cuáles no

- Solo se reparten **conteos con etiqueta oficial confirmada** (`config/diccionario_barloc.csv`, `se_estima = si`). La etiqueta se confirmó cotejando el popup del Portal Geoestadístico con el WFS para un mismo barrio.
- Los **índices** (edad mediana, envejecimiento, dependencia, feminidad) no se reparten: no son sumables. Están en `barrios_oficial`.
- **`viv1`, `viv3`, `viv15..viv73` y `hog1..hog12` no tienen etiqueta oficial.** No se interpretaron por cuenta propia; se publican tal cual en `barrios_oficial` y no se estiman. Por eso **hogares no está estimado**. Se preparó una solicitud al INE (acceso a la información pública) para obtener las definiciones; la envía el responsable del proyecto y el proyecto no depende de la respuesta.

## 5. Fuentes que se usan y reglas de acceso

- **robots.txt del GeoServer del INE** prohíbe `/api/`. Al inicio se hizo **una** consulta a esa ruta antes de leer el robots.txt; desde entonces solo se usa `/geoserver/` (WFS). Quedó documentado en [inventario_fuentes.md](inventario_fuentes.md).
- Pausa de 2 s entre solicitudes al mismo servidor, reintentos con espera exponencial y un manifiesto con URL, fecha y SHA-256 de cada archivo (`data/raw/_manifest.csv`).
- Las manzanas salen del **SHP de la cartografía** (descarga directa oficial) y no del WFS `manzanas_censo2022`, que es una versión posterior (abril 2026) y difiere en unas 250 claves.
- datos.gov.py estaba en mantenimiento el 30/11/2026 y REDATAM se revisó solo por encima: podría dar más variables por barrio, pero no nivel manzana.

## 6. Validación contra cifras oficiales (DA-333, 02/12/2026)

- **Por barrio:** manzanas + resto = cifra oficial en los 7.995 barrios.
- **Por departamento:** 10 de 18 idénticos al Cuadro 1 del INE; el resto difiere en 150 personas como máximo.
- **Por distrito:** 263 de 263 emparejados por nombre, 240 idénticos. Los 23 restantes difieren en **pares opuestos** (p. ej. Loma Plata −132 / Boquerón +132): son localidades que el INE asigna a un distrito en su capa de barrios y a otro en sus tablas. País: −263 personas (−0,004 %).
- **Conclusión:** las diferencias vienen de la inconsistencia entre dos publicaciones del INE, no del procesamiento.

Correcciones que se hicieron sobre la marcha, para no repetir los errores:
- Se dijo "9 departamentos idénticos"; eran 10 (el reporte los cuenta automáticamente).
- Se atribuyó la diferencia nacional de −263 a barrios sin cifras; en realidad viene de las localidades asignadas a otro distrito.

## 7. Geometrías y exportación GeoJSON (04/12/2026)

Al importar los GeoJSON en QGIS aparecían capas de líneas (`MultiLineString`) además de polígonos. Había dos causas:
1. **La opción `RFC7946` de GDAL**, junto con el redondeo a 6 decimales, convertía unos 250 polígonos válidos en líneas o colecciones. Se quitó y ahora `export.py` relee cada archivo y falla si hay algo que no sea polígono.
2. **170 manzanas del INE sin superficie** (el contorno va y vuelve por el mismo borde, área < 1 m²), todas sin viviendas. Se excluyen. También se quitan 52 "astillas" de área < 1 m² pegadas a manzanas reales.

Resultado: **105.890 manzanas**, todas polígonos o multipolígonos. Los totales no cambiaron.

## 8. Mapa del reporte de calidad

OpenStreetMap bloquea sus teselas a páginas abiertas con doble clic (`file://`) y a páginas publicadas con CSP estricta. El reporte detecta el bloqueo, oculta el fondo y muestra una nota. Para ver las calles se abre con `ver_reporte.ps1`, que levanta un servidor local en el puerto 8765.
