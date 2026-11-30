# Inventario de fuentes: Censo 2022 Paraguay (DA-331)

Revisión: 30/11/2026. Todas las descargas quedan registradas en `data/raw/_manifest.csv`.

## Acceso, robots.txt y licencia

| Fuente | robots.txt | Acceso | Licencia / condiciones |
|---|---|---|---|
| www.ine.gov.py (cartografía, publicaciones) | No existe (404) | Descarga directa, sin registro | [Licencia de Uso de la Información Pública](https://www.ine.gov.py/microdatos/license.php) (Ley 5282/2014, Decreto 4064): uso, transformación y redistribución libres. **Condiciones:** citar la fuente (INE) y la fecha de actualización, y no sugerir uso oficial o patrocinado por el Estado. |
| portalgeoestad.ine.gov.py (visor) | No existe (404) | Público | Igual que INE |
| geonode.ine.gov.py (GeoNode + GeoServer) | Prohíbe `/api/`, `/static/`, `/uploaded/`, `/cgi-bin/` | **Solo usamos `/geoserver/ows` (WFS)**, que está permitido | Igual que INE |
| datosestadisticos.ine.gov.py | No existe (404) | La raíz de la API pide credenciales; `indicator` es público | Igual que INE |
| redatam.org / prod.redatam.org | Restringe solo rutas del CMS | Procesamiento interactivo (base `CPV2022`) | CEPAL/INE: pendiente de revisar |
| datos.gov.py | — | **En mantenimiento el 30/11/2026** | — |

Nota de trazabilidad: el 30/11/2026 se hizo **una** consulta a `geonode.ine.gov.py/api/v2/datasets` (listado del catálogo) antes de leer el robots.txt de ese host. Desde entonces solo se usa `/geoserver/`.

## Variable × nivel geográfico × formato

| Variable | Nivel más fino publicado | Fuente / capa | Formato |
|---|---|---|---|
| Polígonos de manzana + códigos (dpto, distrito, área, barrio, manzana, clave) | **Manzana** | Cartografía SHP `.rar` y WFS `geonode:manzanas_censo2022` (son idénticas: 1.305 de 1.305 claves en el piloto) | SHP / GeoJSON |
| Ubicación de cada vivienda particular ocupada (sin atributos censales) | **Punto por vivienda**; trae código hasta barrio | WFS `geonode:viviendas_<depto>` (18 capas + comunidades indígenas) | GeoJSON |
| Población total, por sexo, grandes grupos de edad (0–14, 15–64, 65+), edad mediana, índices | Barrio / localidad | WFS `geonode:barloc_absoluto_16_12_25` (`pob1..pob10`) | GeoJSON |
| Viviendas particulares, servicios básicos, tipo de vivienda | Barrio / localidad | Misma capa (`viv2, viv4..viv14`) | GeoJSON |
| Hogares, otras características de vivienda (`hog1..12`, `viv1`, `viv3`, `viv15..73`) | Barrio / localidad | Misma capa. **Sin etiqueta oficial todavía** | GeoJSON |
| Grupos de edad quinquenales, rama de actividad, discapacidad, hogares por tipo | Barrio / localidad (según el árbol del portal) | Indicadores del portal (`datosestadisticos`). Pendiente: ver cómo descargarlos | JSON |
| Totales oficiales para validar | País / departamento / distrito | INE, p. ej. *Resultados finales: Estructura de la población por edad y sexo 2022* (.xlsx) | XLSX / PDF |
| Microdatos / tabulados a medida | Por confirmar | REDATAM `CPV2022`. Pendiente | Web interactiva |

Diccionario confirmado de los campos de la capa de barrios: `config/diccionario_barloc.csv`.
