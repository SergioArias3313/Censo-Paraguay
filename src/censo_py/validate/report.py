"""Reporte de calidad (DA-333): tablas de validación, vacíos y mapa de muestra.

Uso:  python -m censo_py.validate.report     (después de validate.compare)
Salida: docs/reporte_calidad.html  (un solo archivo; el mapa usa Leaflet y teselas OSM)
"""
from __future__ import annotations

import html
import json
import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio

from censo_py import ROOT
from censo_py.extract.http import setup_logging
from censo_py.process.build import GPKG
from censo_py.process.load import load_viviendas
from censo_py.validate.compare import VAL

log = logging.getLogger("censo_py.report")
OUT = ROOT / "docs" / "reporte_calidad.html"
SEED = 2022


def pick_sample(b: pd.DataFrame, m: pd.DataFrame, r: pd.DataFrame) -> list[tuple[str, str]]:
    """Muestra reproducible (semilla fija) que cubre casos distintos."""
    rng = np.random.default_rng(SEED)
    nm = m.groupby("cod_barrio").size()
    out = r.set_index("cod_barrio")["proporcion_fuera_manzanas"]
    ok = b[b["cod_barrio"].isin(nm.index) & b["pob_total"].notna()].set_index("cod_barrio")
    pick = [("1103014", "Piloto: Tres Bocas, Fernando de la Mora (urbano)")]
    asu = ok[ok["cod_dep"] == "00"]["pob_total"].idxmax()
    pick.append((asu, "Asunción: barrio más poblado"))
    fo = out.reindex(ok.index)
    mixed = ok.index[((fo > 0.05) & (fo < 0.95) & (nm.reindex(ok.index) >= 3)).to_numpy()]
    log.info("Barrios mixtos (5-95 %% de viviendas fuera de manzanas, >=3 manzanas): %d", len(mixed))
    pick.append((rng.choice(sorted(mixed)), "Mixto: parte de sus viviendas fuera de manzanas"))
    for dep, why in [("10", "Alto Paraná: aleatorio"), ("16", "Chaco (Boquerón): aleatorio")]:
        pool = sorted(ok.index[((ok["cod_dep"] == dep) & (nm.reindex(ok.index) >= 5)).to_numpy()])
        pick.append((rng.choice(pool), why))
    rest = sorted(set(ok.index[(nm.reindex(ok.index) >= 5).to_numpy()]) - {p for p, _ in pick})
    pick.append((rng.choice(rest), "Aleatorio nacional"))
    return pick


def table(df: pd.DataFrame, fmt: dict | None = None) -> str:
    fmt = fmt or {}
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            s = fmt[c](v) if c in fmt and pd.notna(v) else ("" if pd.isna(v) else str(v))
            num = isinstance(v, (int, float, np.number)) and not isinstance(v, bool)
            cells.append(f'<td class="{"n" if num else ""}">{html.escape(s)}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<div class="tw"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def n0(v):
    return f"{v:,.0f}".replace(",", ".")


def sgn(v):
    return ("+" if v > 0 else "") + n0(v) if abs(v) >= 0.5 else "0"


def main():
    logfile = setup_logging("report")
    b = pyogrio.read_dataframe(GPKG, "barrios_oficial", read_geometry=False)
    mz_attrs = pyogrio.read_dataframe(GPKG, "manzanas_estimacion", read_geometry=False)
    r = pyogrio.read_dataframe(GPKG, "barrios_resto", read_geometry=False)
    meta = pyogrio.read_dataframe(GPKG, "metadatos", read_geometry=False).set_index("clave")["valor"]
    stats = json.loads(meta["limpieza_y_asignacion"])

    dep = pd.read_csv(VAL / "departamentos.csv", dtype={"cod_dep": str})
    dis = pd.read_csv(VAL / "distritos.csv", dtype={"cod_dep": str, "cod_dis": str})
    asu = pd.read_csv(VAL / "asuncion_barrios.csv", dtype=str)

    # ---- Mapa de muestra
    sample = pick_sample(b, mz_attrs, r)
    codes = [c for c, _ in sample]
    where = "cod_barrio IN ({})".format(",".join(f"'{c}'" for c in codes))
    mz = gpd.read_file(GPKG, layer="manzanas_estimacion", where=where)
    bb = gpd.read_file(GPKG, layer="barrios_oficial", where=where)
    viv = load_viviendas()
    pts = viv[viv["cod_barrio"].isin(codes)][["cod_barrio", "geometry"]]
    keep_m = ["clave", "cod_barrio", "n_viv_puntos", "proporcion_barrio", "est_pob_total",
              "est_pob_hombres", "est_pob_mujeres", "est_pob_0_14", "est_pob_65_mas",
              "est_viv_particulares", "estado", "geometry"]
    mz = mz[keep_m].copy()
    for c in mz.columns:
        if c.startswith(("est_", "proporcion")):
            mz[c] = mz[c].round(2)
    feats = {
        "manzanas": json.loads(mz.to_json()),
        "barrios": json.loads(bb[["cod_barrio", "barrio", "distrito", "departamento", "pob_total",
                                  "viv_particulares", "geometry"]].to_json()),
        "puntos": [[round(g.y, 6), round(g.x, 6), c] for c, g in zip(pts["cod_barrio"], pts.geometry)],
        "muestra": [{"cod": c, "motivo": w, "barrio": str(bb.set_index("cod_barrio").at[c, "barrio"]),
                     "distrito": str(bb.set_index("cod_barrio").at[c, "distrito"])} for c, w in sample],
    }
    samp_rows = []
    for c, why in sample:
        mm = mz[mz["cod_barrio"] == c]; br = b.set_index("cod_barrio").loc[c]; rr = r.set_index("cod_barrio").loc[c]
        samp_rows.append({"Código": c, "Barrio": br["barrio"], "Distrito": br["distrito"], "Motivo": why,
                          "Manzanas": len(mm), "Puntos": int((pts["cod_barrio"] == c).sum()),
                          "Pob. oficial": br["pob_total"], "Pob. en manzanas": mm["est_pob_total"].sum(),
                          "Pob. resto": rr["resto_pob_total"]})
    samp = pd.DataFrame(samp_rows)

    # ---- Tablas
    t_dep = dep[["cod_dep", "nombre_oficial", "oficial_pob_total", "base_pob_total", "dif_pob_total",
                 "dif_pob_hombres", "dif_pob_mujeres", "pct_pob_en_manzanas"]].rename(columns={
        "cod_dep": "Cód.", "nombre_oficial": "Departamento", "oficial_pob_total": "Oficial INE",
        "base_pob_total": "Base", "dif_pob_total": "Dif. total", "dif_pob_hombres": "Dif. hombres",
        "dif_pob_mujeres": "Dif. mujeres", "pct_pob_en_manzanas": "% en manzanas"})
    t_dis = dis[dis["dif_pob_total"].abs() > 0.5].sort_values("dif_pob_total")[
        ["cod_dep", "cod_dis", "distrito", "oficial_pob_total", "base_pob_total", "dif_pob_total",
         "dif_pct_pob_total", "barrios_sin_cifras"]].rename(columns={
        "cod_dep": "Dpto", "cod_dis": "Dist.", "distrito": "Distrito", "oficial_pob_total": "Oficial INE",
        "base_pob_total": "Base", "dif_pob_total": "Dif.", "dif_pct_pob_total": "Dif. %",
        "barrios_sin_cifras": "Barrios sin cifras"})
    empty = b[b["pob_total"].isna()][["cod_barrio", "departamento", "distrito", "barrio"]]
    n_pts = stats["puntos"]
    nat = dep[["oficial_pob_total", "base_pob_total"]].sum()
    pct_mz = 100 * mz_attrs["est_pob_total"].sum() / b["pob_total"].sum()
    asu_ok = int((asu["_merge"] == "emparejado").sum())

    num = {c: n0 for c in ["Oficial INE", "Base", "Manzanas", "Puntos", "Pob. oficial", "Pob. en manzanas", "Pob. resto"]}
    num.update({c: sgn for c in ["Dif. total", "Dif. hombres", "Dif. mujeres", "Dif."]})
    num.update({"% en manzanas": lambda v: f"{v:.1f} %", "Dif. %": lambda v: f"{v:+.2f} %",
                "Barrios sin cifras": lambda v: f"{v:.0f}"})

    gaps = [
        ("No hay cifras censales oficiales por manzana",
         "El INE publica hasta barrio/localidad. Todos los campos <code>est_*</code> son ESTIMACIÓN (reparto proporcional según puntos de viviendas del INE)."),
        ("30 % de la población no está en manzanas",
         f"Solo el {pct_mz:.1f} % de la población cae en manzanas; el resto es vivienda rural dispersa sin polígono de manzana y queda en <code>barrios_resto</code>. Por departamento va del 27 % (San Pedro) al 100 % (Asunción)."),
        ("Hogares no estimados",
         "Los campos <code>hog1..hog12</code> no tienen definición oficial. Quedan en <code>barrios_oficial</code> con su nombre original. Se pide su definición en la solicitud al INE."),
        ("Edad solo en 3 grupos", "0–14, 15–64 y 65+. Los grupos quinquenales por barrio no se descargaron todavía."),
        ("61 campos de vivienda sin definición", "<code>viv1</code>, <code>viv3</code>, <code>viv15..viv73</code>: se conservan sin interpretar."),
        (f"{len(empty)} barrios con cifras vacías en la fuente", "Sobre todo comunidades indígenas. No tienen manzanas; no se rellenan (ver tabla abajo)."),
        ("Barrios sin puntos de viviendas", "19 barrios (2.635 personas) no tienen puntos; su población queda íntegra en el resto."),
        ("Manzanas excluidas o sin datos", f"{stats.get('sin_geometria', 0)} sin geometría, {stats.get('poligonos_degenerados', 0)} degeneradas y {stats.get('manzanas_sin_superficie', 0)} sin superficie (contorno sin interior) excluidas; se quitaron {stats.get('piezas_astilla_quitadas', 0)} piezas astilla de menos de 1 m². 103 manzanas cuyo código de barrio no existe en la capa de barrios (estado <code>barrio_sin_datos_oficiales</code>)."),
        ("Barrios del INE vs. cuadros oficiales por distrito",
         f"23 de 263 distritos difieren (neto {sgn(nat['base_pob_total'] - nat['oficial_pob_total'])} personas a nivel país, −0,004 %). Las diferencias vienen en pares opuestos entre distritos (p. ej. Loma Plata −132 / Boquerón +132): localidades asignadas a otro distrito en la capa de barrios. Es una inconsistencia entre fuentes del INE, no del procesamiento."),
        ("Puntos de viviendas vs. viviendas particulares oficiales",
         f"{n0(n_pts)} puntos vs. {n0(b['viv_particulares'].sum())} viviendas particulares (+{100 * (n_pts / b['viv_particulares'].sum() - 1):.1f} %). No afecta los totales (se usan proporciones), pero <code>n_viv_puntos</code> no es una cifra oficial."),
        ("Puntos no asignados", f"{n0(stats['puntos_en_manzana_otro_barrio'])} puntos caen en una manzana de otro barrio y 416 tienen un código de barrio inexistente."),
        ("Viviendas colectivas", "No tienen puntos: su población, si la incluye la cifra del barrio, se reparte entre las viviendas particulares."),
        ("Fuentes no exploradas", "REDATAM (base CPV2022) no se revisó a fondo; datos.gov.py estaba en mantenimiento el 30/11/2026."),
    ]
    gaps_html = "".join(f"<li><b>{t}.</b> {d}</li>" for t, d in gaps)

    page = TEMPLATE.format(
        generado=meta["generado"], desde=meta["descarga_desde_utc"][:10],
        n_mz=n0(len(mz_attrs)), n_b=n0(len(b)), n_pts=n0(n_pts),
        pob_of=n0(nat["oficial_pob_total"]), pob_b=n0(nat["base_pob_total"]),
        dif_nat=sgn(nat["base_pob_total"] - nat["oficial_pob_total"]), pct_mz=f"{pct_mz:.1f}",
        dep_exact=int((dep["dif_pob_total"].abs() < 0.5).sum()),
        dis_exact=int((dis["dif_pob_total"].abs() < 0.5).sum()), n_dis=len(dis), asu_ok=asu_ok,
        t_dep=table(t_dep, num), t_dis=table(t_dis, num), t_samp=table(samp, num),
        t_empty=table(empty.rename(columns={"cod_barrio": "Código", "departamento": "Departamento",
                                            "distrito": "Distrito", "barrio": "Barrio"})),
        gaps=gaps_html, data=json.dumps(feats, ensure_ascii=False, separators=(",", ":")),
    )
    css = (Path(__file__).parent / "assets" / "leaflet-1.9.4.css").read_text(encoding="utf-8")
    page = page.replace("/*LEAFLET_CSS*/", css)  # después de format(): el CSS tiene llaves
    OUT.write_text(page, encoding="utf-8")
    log.info("Reporte: %s (%.1f MB). Muestra: %s. Log: %s", OUT, OUT.stat().st_size / 1e6, codes, logfile)


TEMPLATE = r"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reporte de calidad</title>
<style>/*LEAFLET_CSS*/</style>
<style>
:root{{--bg:#fbfaf7;--fg:#1f2328;--mut:#5c6370;--line:#e3e0d8;--card:#fff;--acc:#2f6f5e;--warn:#9a5b13;--bad:#a33b2b}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#17181a;--fg:#e8e6e1;--mut:#a0a3a8;--line:#33363a;--card:#202225;--acc:#6fc1a6;--warn:#e0a35a;--bad:#ef8a7a}}}}
:root[data-theme="dark"]{{--bg:#17181a;--fg:#e8e6e1;--mut:#a0a3a8;--line:#33363a;--card:#202225;--acc:#6fc1a6;--warn:#e0a35a;--bad:#ef8a7a}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:1080px;margin:0 auto;padding:28px 16px 60px}}h1{{font-size:26px;margin:0 0 4px}}h2{{font-size:19px;margin:36px 0 10px;padding-top:8px;border-top:1px solid var(--line)}}
.sub{{color:var(--mut);margin:0 0 20px}}.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}}
.k{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}}.k b{{display:block;font-size:22px;font-variant-numeric:tabular-nums}}.k span{{color:var(--mut);font-size:13px}}
.tw{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}}table{{border-collapse:collapse;width:100%;font-size:13.5px}}
th,td{{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}}th{{color:var(--mut);font-weight:600;position:sticky;top:0;background:var(--card)}}td.n{{text-align:right;font-variant-numeric:tabular-nums}}
code{{font-size:12.5px;background:var(--line);padding:1px 4px;border-radius:3px}}ul.gaps li{{margin:6px 0}}
.note{{border-left:3px solid var(--warn);padding:8px 12px;background:var(--card);border-radius:0 8px 8px 0}}
#map{{height:520px;border:1px solid var(--line);border-radius:8px;background:var(--card)}}.bar{{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px}}
.bar button{{font:inherit;font-size:13px;padding:5px 10px;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px;cursor:pointer}}.bar button.on{{border-color:var(--acc);color:var(--acc);font-weight:600}}
.lg{{display:flex;gap:12px;flex-wrap:wrap;color:var(--mut);font-size:13px;margin-top:6px;align-items:center}}.sw{{display:inline-block;width:14px;height:10px;vertical-align:middle;margin-right:4px}}
.small{{color:var(--mut);font-size:13px}}
</style></head><body><main>
<h1>Censo Paraguay 2022 por manzana: reporte de calidad</h1>
<p class="sub">DA-333 · Base <code>censo2022_paraguay_manzanas.gpkg</code> generada el {generado} con datos del INE descargados el {desde}. Los campos por manzana son <b>ESTIMACIÓN</b>.</p>
<div class="kpis">
<div class="k"><b>{n_mz}</b><span>manzanas</span></div>
<div class="k"><b>{n_b}</b><span>barrios / localidades</span></div>
<div class="k"><b>{pct_mz} %</b><span>de la población cae en manzanas</span></div>
<div class="k"><b>{dif_nat}</b><span>personas vs. total oficial ({pob_of})</span></div>
<div class="k"><b>{dis_exact} / {n_dis}</b><span>distritos idénticos al oficial</span></div>
</div>

<h2>1. Conclusión</h2>
<p>La base reproduce exactamente las cifras publicadas por el INE por barrio/localidad: por cada barrio, manzanas + resto = cifra oficial (diferencia máxima 0,004, por redondeo). Contra los cuadros oficiales del INE por departamento y distrito, {dep_exact} de 18 departamentos y {dis_exact} de {n_dis} distritos son idénticos. En Asunción, {asu_ok} barrios coinciden exactamente con el cuadro oficial por barrio. Las diferencias restantes vienen de la propia capa de barrios del INE (ver sección 3), no del procesamiento.</p>

<h2>2. Departamentos: base vs. Cuadro 1 oficial</h2>
{t_dep}
<p class="small">"Base" = suma de manzanas + resto del entregable. "% en manzanas" = población estimada dentro de manzanas sobre el total oficial.</p>

<h2>3. Distritos con diferencias (23 de 263)</h2>
<p class="note">Las diferencias aparecen en pares opuestos entre distritos: Loma Plata −132 / Boquerón +132; Itapúa Poty −131 / Tavaí +131; San Joaquín −125 / Yhú +111. Indican localidades asignadas a un distrito distinto en la capa de barrios del INE y en sus cuadros oficiales. La mayor diferencia relativa es −1,9 % (Laurel).</p>
{t_dis}

<h2>4. Muestra en mapa</h2>
<p>Seis barrios elegidos con semilla fija ({seed}) para cubrir casos distintos. Las manzanas se colorean por población estimada; los puntos son las viviendas del INE (fuente de los pesos). Haz clic en una manzana para ver sus valores.</p>
{t_samp}
<div class="bar" id="bar" style="margin-top:12px"></div>
<div id="map"></div>
<p id="mapnote" class="small" hidden>El mapa de calles de fondo no está disponible en este visor (OpenStreetMap no entrega teselas a archivos abiertos con doble clic, y las páginas publicadas no cargan imágenes externas). Las manzanas, los puntos y los límites se muestran igual. Para verlo con calles, abre el reporte con <code>ver_reporte.ps1</code>.</p>
<div class="lg"><span><span class="sw" style="background:#f1e4c3"></span>poca población</span><span><span class="sw" style="background:#8c2d04"></span>mucha población</span><span><span class="sw" style="background:#1f78b4;border-radius:50%;width:8px;height:8px"></span>vivienda INE</span><span><span class="sw" style="border:2px dashed #333;background:none"></span>límite del barrio</span></div>

<h2>5. Vacíos de información</h2>
<ul class="gaps">{gaps}</ul>

<h2>6. Barrios con cifras vacías en la fuente</h2>
{t_empty}

<p class="small" style="margin-top:30px">Fuente: Instituto Nacional de Estadística (INE), Paraguay, bajo la Licencia de Uso de la Información Pública (Ley 5282/2014). Este reporte no es un producto oficial del INE. Método y limpieza: <code>docs/metodologia.md</code>.</p>
</main>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const D={data};
const map=L.map('map');
const noBase=()=>{{document.getElementById('mapnote').hidden=false}};
if(location.protocol==='file:'){{noBase()}}else{{
 const t=L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:19,attribution:'© OpenStreetMap'}});
 let failed=false;t.on('tileerror',()=>{{if(!failed){{failed=true;map.removeLayer(t);noBase()}}}});t.addTo(map);
}}
const cols=['#f1e4c3','#f6c27a','#ee8a3c','#d4561a','#8c2d04'];
function col(v,max){{if(v==null)return '#bbb';const t=Math.min(4,Math.floor(5*v/(max||1)));return cols[t]}}
const fmt=v=>v==null?'—':Number(v).toLocaleString('es-PY',{{maximumFractionDigits:2}});
let layers=[];
function show(cod){{
 layers.forEach(l=>map.removeLayer(l));layers=[];
 const mz=D.manzanas.features.filter(f=>f.properties.cod_barrio===cod);
 const max=Math.max(...mz.map(f=>f.properties.est_pob_total||0));
 const lm=L.geoJSON({{type:'FeatureCollection',features:mz}},{{style:f=>({{color:'#555',weight:.6,fillColor:col(f.properties.est_pob_total,max),fillOpacity:.75}}),
  onEachFeature:(f,l)=>{{const p=f.properties;l.bindPopup(`<b>Manzana ${{p.clave}}</b><br>Viviendas (puntos INE): ${{p.n_viv_puntos}}<br>Proporción del barrio: ${{fmt(p.proporcion_barrio)}}<br><b>ESTIMACIÓN</b><br>Población: ${{fmt(p.est_pob_total)}}<br>Hombres: ${{fmt(p.est_pob_hombres)}} · Mujeres: ${{fmt(p.est_pob_mujeres)}}<br>0–14: ${{fmt(p.est_pob_0_14)}} · 65+: ${{fmt(p.est_pob_65_mas)}}<br>Viv. particulares: ${{fmt(p.est_viv_particulares)}}`)}}}}).addTo(map);
 const lb=L.geoJSON({{type:'FeatureCollection',features:D.barrios.features.filter(f=>f.properties.cod_barrio===cod)}},{{style:{{color:'#222',weight:2,dashArray:'6 4',fill:false}}}}).addTo(map);
 const lp=L.layerGroup(D.puntos.filter(p=>p[2]===cod).map(p=>L.circleMarker([p[0],p[1]],{{radius:2,color:'#1f78b4',weight:0,fillOpacity:.8}}))).addTo(map);
 layers=[lm,lb,lp];map.fitBounds(lb.getBounds().isValid()?lb.getBounds():lm.getBounds(),{{padding:[10,10]}});
 document.querySelectorAll('#bar button').forEach(b=>b.classList.toggle('on',b.dataset.c===cod));
}}
D.muestra.forEach(s=>{{const b=document.createElement('button');b.textContent=`${{s.barrio}} (${{s.distrito}})`;b.title=s.motivo;b.dataset.c=s.cod;b.onclick=()=>show(s.cod);document.getElementById('bar').appendChild(b)}});
show(D.muestra[0].cod);
</script></body></html>
"""
TEMPLATE = TEMPLATE.replace("{seed}", str(SEED))

if __name__ == "__main__":
    main()
