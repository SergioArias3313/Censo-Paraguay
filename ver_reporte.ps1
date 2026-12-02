# Abre docs/reporte_calidad.html con el mapa de calles de fondo.
# OpenStreetMap no entrega teselas a archivos abiertos con doble clic (file://),
# así que se sirve la carpeta docs con un servidor local. Cierra esta ventana para detenerlo.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
Start-Process "http://127.0.0.1:8765/reporte_calidad.html"
& $py -m http.server 8765 --bind 127.0.0.1 --directory (Join-Path $root "docs")
