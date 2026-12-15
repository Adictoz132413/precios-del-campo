# -*- coding: utf-8 -*-
"""
Fabrica de la web "Precios del Campo". Una misma maquina para varios paises.

Uso (desde la carpeta del proyecto):
    python tools/datos.py      # Colombia: precios del DANE-SIPSA
    python tools/datos_mx.py   # Mexico (prueba): precios del SNIIM
    python tools/build.py      # arma las paginas de cada pais que tenga datos
"""
import html
import json
import os
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "datos"                # lo dejan tools/datos.py y tools/datos_mx.py

MARCA = "Precios del Campo"      # nombre provisional
VERSION = "20261214"             # subir en cada publicacion (rompe la cache)
# ej. "https://midominio.com". Vacio = sin canonical ni sitemap.
# En GitHub se pone como variable del repositorio (gh variable set DOMINIO), sin tocar el codigo.
DOMINIO = os.environ.get("DOMINIO", "").strip().rstrip("/")

# Lo unico que cambia de un pais a otro: la fuente, las palabras y las unidades.
PAISES = {
    "co": {
        "nombre": "Colombia", "lang": "es-CO", "carpeta": "", "cache": "precios.json", "decimales": 0,
        "plaza": "plaza", "plazas": "plazas", "Plaza": "Plaza", "Plazas": "Plazas", "plazas_largo": "plazas mayoristas",
        "fuente": "DANE-SIPSA", "publica": "El DANE",
        "fuente_larga": "DANE, Sistema de Información de Precios y Abastecimiento del Sector Agropecuario (SIPSA)",
        "sin_relacion": "el DANE ni con las plazas de mercado",
        "de_donde": ("Del DANE. Su sistema SIPSA registra a diario a cómo se venden los productos en las plazas "
                     "mayoristas del país y los publica como datos abiertos."),
        "ref": "promedio", "Ref": "Promedio",
        "unidades": [("libra", "Libra (500 g)", 0.5), ("kilo", "Kilo", 1), ("arroba", "Arroba (12,5 kg)", 12.5),
                     ("bulto", "Bulto de 50 kg", 50), ("tonelada", "Tonelada", 1000)],
        "unidad_def": "bulto", "titulo_unidades": "Por libra, arroba, bulto y tonelada",
        "carga": "bulto", "faq_unidad": ("el bulto", "El bulto de 50 kilos", 50),
        "clases": "frutas, verduras y tubérculos", "producto_def": "papa-negra",
    },
    "mx": {
        "nombre": "México", "lang": "es-MX", "carpeta": "mx", "cache": "precios-mx.json", "decimales": 2,
        "plaza": "central", "plazas": "centrales", "Plaza": "Central", "Plazas": "Centrales",
        "plazas_largo": "centrales de abasto",
        "fuente": "SNIIM", "publica": "El SNIIM",
        "fuente_larga": "SNIIM, Sistema Nacional de Información e Integración de Mercados (Secretaría de Economía)",
        "sin_relacion": "la Secretaría de Economía ni con las centrales de abasto",
        "de_donde": ("Del SNIIM, el sistema de la Secretaría de Economía que registra a diario a cómo se venden "
                     "los productos en las centrales de abasto del país."),
        "ref": "frecuente", "Ref": "Frecuente",
        "unidades": [("kilo", "Kilo", 1), ("caja", "Caja de 10 kg", 10), ("caja20", "Caja de 20 kg", 20),
                     ("costal", "Costal de 50 kg", 50), ("tonelada", "Tonelada", 1000)],
        "unidad_def": "caja", "titulo_unidades": "Por kilo, caja, costal y tonelada",
        "carga": "caja", "faq_unidad": ("la caja", "La caja de 10 kilos", 10),
        "clases": "frutas y hortalizas", "producto_def": "aguacate-hass",
    },
}
P = PAISES["co"]                 # pais que se esta armando

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
NOMBRES_PROPIOS = {"tahití": "Tahití", "castilla": "Castilla", "hass": "Hass", "ataulfo": "Ataulfo",
                   "valencia": "Valencia", "tabasco": "Tabasco", "red delicious": "Red Delicious",
                   "cantaloupe": "Cantaloupe", "sangría": "Sangría", "maradol": "Maradol"}
FEMENINOS_RAROS = {"col", "coliflor", "nuez"}


# ---------------------------------------------------------------- formato

def e(s):
    return html.escape(str(s), quote=True)


def cop(n):
    """Dinero con el formato del pais: $3.650 en Colombia, $31.50 en Mexico."""
    if P["decimales"]:
        return "$" + f"{n:,.2f}"
    return "$" + f"{round(n):,}".replace(",", ".")


def pct(x):
    s = f"{abs(x) * 100:.1f}"
    return s + "%" if P["decimales"] else s.replace(".", ",") + " %"


def kilos(n):
    s = f"{n:g}"
    return s if P["decimales"] else s.replace(".", ",")


def d(iso):
    return date.fromisoformat(iso)


def fecha_larga(iso):
    f = d(iso)
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"


def fecha_media(iso):
    f = d(iso)
    return f"{DIAS[f.weekday()][:3]} {f.day} {MESES[f.month - 1][:3]}"


def fecha_corta(iso):
    f = d(iso)
    return f"{f.day} {MESES[f.month - 1][:3]}"


def minus(nombre):
    s = nombre.lower()
    for a, b in NOMBRES_PROPIOS.items():
        s = s.replace(a, b)
    return s


def es_fem(p):
    primera = p["nombre"].split()[0].lower()
    return primera.endswith("a") or primera in FEMENINOS_RAROS


def de_prod(p):
    return f"de la {minus(p['nombre'])}" if es_fem(p) else f"del {minus(p['nombre'])}"


def delta_html(var):
    if var is None:
        return '<span class="delta delta-na">sin dato anterior</span>'
    if abs(var) < 0.0005:
        return '<span class="delta delta-igual"><span aria-hidden="true">=</span> sin cambio</span>'
    if var > 0:
        return f'<span class="delta delta-sube"><span aria-hidden="true">▲</span> sube {pct(var)}</span>'
    return f'<span class="delta delta-baja"><span aria-hidden="true">▼</span> baja {pct(var)}</span>'


def nota_precio():
    return (f"Es el precio mayorista: a como se vende el producto dentro de la {P['plaza']}. Al productor suelen pagarle "
            "menos, porque falta descontar el transporte y el margen del comerciante. Úsalo como referencia para negociar.")


# ---------------------------------------------------------------- datos

def punto_hace(serie, dias, holgura=10):
    objetivo = d(serie[-1][0]) - timedelta(days=dias)
    piso = (objetivo - timedelta(days=holgura)).isoformat()
    techo = objetivo.isoformat()
    cand = [f for f in serie if piso <= f[0] <= techo]
    return cand[-1] if cand else None


def variacion(nuevo, viejo):
    if not viejo or viejo[3] <= 0:
        return None
    return nuevo[3] / viejo[3] - 1


def creible(c):
    """Para las listas de 'lo que mas subio/bajo': fuera saltos que casi seguro son errores del dato
    (mas del doble o menos de la mitad de un reporte a otro). El dato sigue en su pagina."""
    return c["var"] is not None and 0.0005 <= abs(c["var"]) and -0.5 <= c["var"] <= 1.0


def puntos_90(c):
    ini = (d(c["serie"][-1][0]) - timedelta(days=90)).isoformat()
    return [f for f in c["serie"] if f[0] >= ini]


def cargar():
    D = json.loads((CACHE / P["cache"]).read_text(encoding="utf-8"))
    prods = {p["slug"]: p for p in D["productos"]}
    plazas = {p["slug"]: p for p in D["plazas"]}
    ultima = D["ultima_fecha"]
    fresca = (d(ultima) - timedelta(days=7)).isoformat()
    combos = []
    for clave, serie in D["series"].items():
        ps, zs = clave.split("|")
        ult = serie[-1]
        prev = serie[-2] if len(serie) > 1 and (d(ult[0]) - d(serie[-2][0])).days <= 10 else None
        combos.append({
            "ps": ps, "zs": zs, "serie": serie, "ult": ult, "prev": prev,
            "var": variacion(ult, prev),
            "sem": punto_hace(serie, 7, 6), "mes": punto_hace(serie, 30, 10), "anio": punto_hace(serie, 365, 12),
            "fresco": ult[0] >= fresca,
            "url": f"precio/{ps}-{zs}.html",
        })
    for p in prods.values():
        p["url"] = f"productos/{p['slug']}.html"
        p["combos"] = sorted((c for c in combos if c["ps"] == p["slug"]), key=lambda c: -c["ult"][3])
        frescos = [c["ult"][3] for c in p["combos"] if c["fresco"]]
        p["prom"] = sum(frescos) / len(frescos) if frescos else None
        p["n"] = len(frescos)
    for z in plazas.values():
        z["url"] = f"plazas/{z['slug']}.html"
        z["combos"] = sorted((c for c in combos if c["zs"] == z["slug"]), key=lambda c: prods[c["ps"]]["nombre"])
        z["ultima"] = max(c["ult"][0] for c in z["combos"])
        z["depto"] = z["depto"].replace(" De ", " de ").replace(" Del ", " del ")
        sola = z["plaza"] == z["ciudad"]
        z["rotulo"] = z["ciudad"] if sola else f'{z["ciudad"]} · {z["plaza"]}'
        z["bajo"] = z["depto"] if sola else z["ciudad"]
        z["lugar"] = z["depto"] if z["depto"].startswith(z["ciudad"]) else f'{z["ciudad"]} · {z["depto"]}'
    return prods, plazas, combos, ultima


# ---------------------------------------------------------------- piezas

def rutas(nivel):
    """base = portada del pais; raiz = raiz del sitio (donde estan styles.css y main.js)."""
    base = "../" * nivel
    return base, base + ("../" if P["carpeta"] else "")


def cabecera(nivel, activo):
    base, raiz = rutas(nivel)
    enlaces = [("inicio", base + "index.html", "Inicio"),
               ("productos", base + "index.html#productos", "Productos"),
               ("plazas", base + "index.html#plazas", P["Plazas"]),
               ("leer", base + "index.html#como-leer", "Cómo leer")]
    nav = "".join(f'<a href="{u}"{" aria-current=\"page\"" if k == activo else ""}>{t}</a>' for k, u, t in enlaces)
    listos = [v for v in PAISES.values() if v.get("listo")]
    paises = ""
    if len(listos) > 1:
        paises = '<span class="paises" aria-label="País">' + "".join(
            f'<a href="{raiz}{v["carpeta"] + "/" if v["carpeta"] else ""}index.html"'
            f'{" aria-current=\"true\"" if v is P else ""}>{v["nombre"]}</a>' for v in listos) + "</span>"
    return (
        '<a class="saltar" href="#contenido">Saltar al contenido</a>'
        f'<header class="cab"><a class="logo" href="{base}index.html">'
        '<svg class="logo-m" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="7"/>'
        '<path d="M7 22l6-7 5 4 7-9" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        f'{e(MARCA)}</a><nav class="nav" aria-label="Principal">{nav}{paises}</nav></header>'
    )


def pie(ultima):
    return (
        f'<footer class="pie"><p class="pie-marca">{e(MARCA)} · {e(P["nombre"])}</p>'
        f'<p>Último dato publicado: {fecha_larga(ultima)}.</p>'
        f'<p>Fuente: {e(P["fuente_larga"])}. '
        'Son precios mayoristas de referencia: no son una oferta de compra ni de venta.</p>'
        f'<p>Sitio independiente, sin relación con {e(P["sin_relacion"])}.</p></footer>'
    )


def pagina(*, titulo, desc, ruta, cuerpo, nivel, activo, ultima):
    base, raiz = rutas(nivel)
    canon = ""
    if DOMINIO:
        url = "/".join(x for x in (DOMINIO, P["carpeta"], "" if ruta == "index.html" else ruta) if x) + ("/" if ruta == "index.html" else "")
        canon = f'<link rel="canonical" href="{e(url)}" />\n<meta property="og:url" content="{e(url)}" />\n'
    return f"""<!DOCTYPE html>
<html lang="{P['lang']}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{e(titulo)} | {e(MARCA)}</title>
<meta name="description" content="{e(desc)}" />
{canon}<meta property="og:type" content="website" />
<meta property="og:title" content="{e(titulo)}" />
<meta property="og:description" content="{e(desc)}" />
<meta name="theme-color" content="#1f7a3a" />
<link rel="icon" href="{raiz}assets/favicon.svg?v={VERSION}" type="image/svg+xml" />
<link rel="stylesheet" href="{raiz}styles.css?v={VERSION}" />
<script>document.documentElement.className += " js";</script>
<script defer src="{base}lib/manifest.js?v={VERSION}"></script>
<script defer src="{raiz}main.js?v={VERSION}"></script>
</head>
<body data-base="{base}" data-dec="{P['decimales']}">
{cabecera(nivel, activo)}
<main id="contenido">
{cuerpo}
</main>
{pie(ultima)}
</body>
</html>
"""


def calculadora(mn, pr, mx, titulo):
    f_def = next(f for k, _, f in P["unidades"] if k == P["unidad_def"])
    opciones = "".join(f'<option value="{f}"{" selected" if k == P["unidad_def"] else ""}>{e(t)}</option>'
                       for k, t, f in P["unidades"])
    return (
        f'<div class="calc" data-calc data-min="{mn}" data-prom="{pr}" data-max="{mx}">'
        f'<h2 class="sec-h">{e(titulo)}</h2>'
        '<div class="calc-campos"><label>Cantidad<input type="number" inputmode="decimal" min="0" step="any" value="1" data-calc-cant /></label>'
        f'<label>Unidad<select data-calc-uni>{opciones}</select></label></div>'
        '<dl class="calc-res" aria-live="polite">'
        f'<div><dt>Al precio mínimo</dt><dd data-calc-min>{cop(mn * f_def)}</dd></div>'
        f'<div class="calc-fuerte"><dt>Al precio {P["ref"]}</dt><dd data-calc-prom>{cop(pr * f_def)}</dd></div>'
        f'<div><dt>Al precio máximo</dt><dd data-calc-max>{cop(mx * f_def)}</dd></div></dl>'
        f'<p class="calc-nota" data-calc-kg>Son {kilos(f_def)} kilos.</p></div>'
    )


def faq(items):
    return '<div class="faq">' + "".join(
        f'<details class="faq-item"><summary>{e(p)}</summary><p>{e(r)}</p></details>' for p, r in items) + "</div>"


def grafica(c, prod, plaza):
    """Solo el marco: main.js dibuja la grafica con las filas de la tabla [data-hist]."""
    pts = puntos_90(c)
    if len(pts) < 3:
        return ""
    dias = (d(pts[-1][0]) - d(pts[0][0])).days
    resumen = (f"Gráfica del precio {P['ref']} por kilo {de_prod(prod)} en {plaza['nombre']}, últimos {dias} días: "
               f"pasó de {cop(pts[0][3])} el {fecha_corta(pts[0][0])} a {cop(pts[-1][3])} el {fecha_corta(pts[-1][0])}.")
    return (
        '<figure class="grafica" data-grafica hidden>'
        f'<div class="grafica-caja" tabindex="0" role="group" aria-label="{e(resumen)} '
        'Con las flechas izquierda y derecha recorres los días.">'
        '<svg class="grafica-svg" aria-hidden="true"></svg>'
        '<div class="tip" hidden><b></b><span></span><span></span></div>'
        '<span class="vh" aria-live="polite" data-vivo></span></div>'
        f'<figcaption>Precio {P["ref"]} por kilo, últimos {dias} días. La franja clara va del mínimo al máximo de cada día. '
        'Los mismos datos están en la tabla de abajo.</figcaption></figure>'
    )


def cabeza_tabla(primera, extra=()):
    cols = [primera, "Mínimo", P["Ref"], "Máximo", *extra]
    return "<thead><tr>" + "".join(f'<th scope="col">{c}</th>' for c in cols) + "</tr></thead>"


# ---------------------------------------------------------------- paginas

def pagina_combo(c, prods, plazas, ultima):
    p, z = prods[c["ps"]], plazas[c["zs"]]
    base = "../"
    fch, mn, mx, pr = c["ult"]
    dp = de_prod(p)

    def tile(etq, viejo):
        if not viejo:
            return f'<div class="tile"><p class="tile-l">{etq}</p><p class="tile-v tile-vacio">sin dato</p></div>'
        return (f'<div class="tile"><p class="tile-l">{etq} · {fecha_corta(viejo[0])}</p>'
                f'<p class="tile-v">{cop(viejo[3])}</p><p class="tile-d">Desde entonces {delta_html(variacion(c["ult"], viejo))}</p></div>')

    filas_uni = "".join(
        f'<tr><th scope="row">{e(t)}</th><td>{cop(mn * f)}</td><td class="fuerte">{cop(pr * f)}</td><td>{cop(mx * f)}</td></tr>'
        for _, t, f in P["unidades"])

    pts = puntos_90(c)
    filas_hist = "".join(
        f'<tr data-d="{f[0]}" data-n="{f[1]},{f[3]},{f[2]}"><th scope="row">{fecha_media(f[0])}</th>'
        f'<td>{cop(f[1])}</td><td class="fuerte">{cop(f[3])}</td><td>{cop(f[2])}</td></tr>'
        for f in reversed(pts))
    dias = (d(pts[-1][0]) - d(pts[0][0])).days

    otras = [o for o in p["combos"] if o["fresco"] and o["zs"] != z["slug"]]
    filas_otras = ""
    for o in otras:
        dif = o["ult"][3] / pr - 1
        txt = "igual" if abs(dif) < 0.005 else (f"{pct(dif)} más caro" if dif > 0 else f"{pct(dif)} más barato")
        filas_otras += (f'<tr><th scope="row"><a href="{base}{o["url"]}">{e(plazas[o["zs"]]["nombre"])}</a></th>'
                        f'<td class="fuerte">{cop(o["ult"][3])}</td><td>{txt}</td><td>{fecha_corta(o["ult"][0])}</td></tr>')
    sec_otras = ""
    if otras:
        cara, barata = otras[0], otras[-1]
        sec_otras = f"""
<section class="sec">
  <h2 class="sec-h">{e(p['nombre'])} en otras {P['plazas']}</h2>
  <p class="sec-lead">Entre las otras {P['plazas']}, la más cara es {e(plazas[cara['zs']]['nombre'])} ({cop(cara['ult'][3])}) y la más barata {e(plazas[barata['zs']]['nombre'])} ({cop(barata['ult'][3])}).</p>
  <div class="tabla-caja"><table class="tabla"><thead><tr><th scope="col">{P['Plaza']}</th><th scope="col">Precio por kilo</th><th scope="col">Frente a esta</th><th scope="col">Dato del</th></tr></thead><tbody>{filas_otras}</tbody></table></div>
</section>
"""

    chips = "".join(f'<a href="{base}{o["url"]}">{e(prods[o["ps"]]["nombre"])}</a>' for o in z["combos"] if o["ps"] != p["slug"])
    viejo = "" if c["fresco"] else (f'<p class="aviso">Este dato tiene varios días. {P["publica"]} no ha publicado uno '
                                    f'más reciente para esta {P["plaza"]}.</p>')
    prev_txt = f' frente al reporte anterior ({fecha_corta(c["prev"][0])})' if c["prev"] else ""
    art, Art, f_faq = P["faq_unidad"]

    preguntas = [
        (f"¿Cuánto vale {art} de {minus(p['nombre'])} en {z['nombre']}?",
         f"{Art} sale a {cop(pr * f_faq)} al precio {P['ref']}, entre {cop(mn * f_faq)} y {cop(mx * f_faq)}, según el dato del {fecha_larga(fch)}. Si la tuya pesa distinto, usa la calculadora."),
        ("¿Es lo que le pagan al productor?", "No exactamente. " + nota_precio()),
        ("¿Cada cuánto cambia este precio?",
         f"{P['publica']} lo publica los días de mercado de cada {P['plaza']}. Aquí ves el último dato publicado: {fecha_larga(fch)}."),
    ]
    cuerpo = f"""
<nav class="miga" aria-label="Ruta"><a href="{base}index.html">Inicio</a><span aria-hidden="true">/</span><a href="{base}{p['url']}">{e(p['nombre'])}</a><span aria-hidden="true">/</span><a href="{base}{z['url']}">{e(z['nombre'])}</a></nav>
<section class="hero">
  <p class="eyebrow">Precio mayorista · {e(P['fuente'])}</p>
  <h1>Precio {e(dp)} hoy en {e(z['nombre'])}</h1>
  <div class="cifra">
    <p class="cifra-n">{cop(pr)}<span class="cifra-u">por kilo</span></p>
    <p class="cifra-r">Entre {cop(mn)} y {cop(mx)} · Dato del {fecha_larga(fch)}</p>
    <p class="cifra-d">{delta_html(c['var'])}{prev_txt}</p>
  </div>
  {viejo}
  <div class="tiles">{tile('Hace una semana', c['sem'])}{tile('Hace un mes', c['mes'])}{tile('Hace un año', c['anio'])}</div>
</section>

<section class="sec dos">
  <div>
    <h2 class="sec-h">{P['titulo_unidades']}</h2>
    <div class="tabla-caja"><table class="tabla">{cabeza_tabla('Unidad')}<tbody>{filas_uni}</tbody></table></div>
  </div>
  {calculadora(mn, pr, mx, '¿Cuánto vale mi carga?')}
</section>

<section class="sec">
  <h2 class="sec-h">Cómo se ha movido</h2>
  {grafica(c, p, z)}
  <div class="tabla-caja"><table class="tabla" data-hist><caption>Reportes de los últimos {dias} días, precio por kilo</caption>{cabeza_tabla('Día')}<tbody>{filas_hist}</tbody></table></div>
</section>
{sec_otras}
<section class="sec">
  <h2 class="sec-h">Otros precios en {e(z['nombre'])}</h2>
  <div class="chips">{chips}</div>
</section>

<section class="sec">
  <h2 class="sec-h">Preguntas rápidas</h2>
  {faq(preguntas)}
</section>
"""
    return pagina(
        titulo=f"Precio {dp} hoy en {z['nombre']}: {cop(pr)} el kilo",
        desc=(f"{p['nombre']} en {z['nombre']}: {cop(pr)} por kilo (entre {cop(mn)} y {cop(mx)}) el {fecha_larga(fch)}. "
              f"Precio por {P['carga']} y tonelada, gráfica y comparación con otras {P['plazas']}."),
        ruta=c["url"], cuerpo=cuerpo, nivel=1, activo="", ultima=ultima)


def pagina_producto(p, prods, plazas, ultima):
    base = "../"
    dp = de_prod(p)
    frescos = [c for c in p["combos"] if c["fresco"]]
    viejos = [c for c in p["combos"] if not c["fresco"]]
    filas = ""
    for c in frescos + viejos:
        filas += (f'<tr><th scope="row"><a href="{base}{c["url"]}">{e(plazas[c["zs"]]["nombre"])}</a></th><td>{cop(c["ult"][1])}</td>'
                  f'<td class="fuerte">{cop(c["ult"][3])}</td><td>{cop(c["ult"][2])}</td><td>{delta_html(c["var"])}</td>'
                  f'<td>{fecha_corta(c["ult"][0])}</td></tr>')
    cara, barata = frescos[0], frescos[-1]
    prom = round(p["prom"], P["decimales"])
    mn = min(c["ult"][1] for c in frescos)
    mx = max(c["ult"][2] for c in frescos)
    chips = "".join(f'<a href="{base}{o["url"]}">{e(o["nombre"])}</a>' for o in prods.values() if o["slug"] != p["slug"] and o["prom"])
    art, caro = ("la", "cara") if es_fem(p) else ("el", "caro")
    preguntas = [
        (f"¿Dónde está más {caro} {art} {minus(p['nombre'])} hoy?",
         f"En {plazas[cara['zs']]['nombre']}, a {cop(cara['ult'][3])} el kilo. El precio más bajo está en {plazas[barata['zs']]['nombre']}, a {cop(barata['ult'][3])}."),
        ("¿Es lo que le pagan al productor?", "No exactamente. " + nota_precio()),
        (f"¿Por qué cambia tanto de una {P['plaza']} a otra?",
         f"Por la distancia a las zonas de cultivo, el costo del transporte y cuánto producto llegó ese día a cada {P['plaza']}."),
    ]
    cuerpo = f"""
<nav class="miga" aria-label="Ruta"><a href="{base}index.html">Inicio</a><span aria-hidden="true">/</span><a href="{base}index.html#productos">Productos</a><span aria-hidden="true">/</span><span>{e(p['nombre'])}</span></nav>
<section class="hero">
  <p class="eyebrow">{e(p['grupo'])} · Precio mayorista</p>
  <h1>Precio {e(dp)} hoy en {e(P['nombre'])}</h1>
  <div class="cifra">
    <p class="cifra-n">{cop(prom)}<span class="cifra-u">por kilo</span></p>
    <p class="cifra-r">Promedio de {len(frescos)} {P['plazas']} · Último dato: {fecha_larga(max(c['ult'][0] for c in frescos))}</p>
  </div>
  <div class="tiles">
    <div class="tile"><p class="tile-l">{P['Plaza']} más cara</p><p class="tile-v">{cop(cara['ult'][3])}</p><p class="tile-d"><a href="{base}{cara['url']}">{e(plazas[cara['zs']]['nombre'])}</a></p></div>
    <div class="tile"><p class="tile-l">{P['Plaza']} más barata</p><p class="tile-v">{cop(barata['ult'][3])}</p><p class="tile-d"><a href="{base}{barata['url']}">{e(plazas[barata['zs']]['nombre'])}</a></p></div>
    <div class="tile"><p class="tile-l">Diferencia entre las dos</p><p class="tile-v">{cop(cara['ult'][3] - barata['ult'][3])}</p><p class="tile-d">por cada kilo</p></div>
  </div>
</section>

<section class="sec">
  <h2 class="sec-h">{P['Plaza']} por {P['plaza']}</h2>
  <p class="sec-lead">De la más cara a la más barata. Toca una {P['plaza']} para ver su gráfica y el precio por {P['carga']}.</p>
  <div class="tabla-caja"><table class="tabla t-ancha">{cabeza_tabla(P['Plaza'], ('Cambio', 'Dato del'))}<tbody>{filas}</tbody></table></div>
</section>

<section class="sec dos">
  {calculadora(mn, prom, mx, '¿Cuánto vale mi carga?')}
  <div>
    <h2 class="sec-h">Qué significa este precio</h2>
    <p class="sec-lead">{e(nota_precio())}</p>
    <p class="sec-lead">La calculadora usa el promedio de las {P['plazas']}. Para el precio exacto de la tuya, entra a su página.</p>
  </div>
</section>

<section class="sec">
  <h2 class="sec-h">Preguntas rápidas</h2>
  {faq(preguntas)}
</section>

<section class="sec">
  <h2 class="sec-h">Otros productos</h2>
  <div class="chips">{chips}</div>
</section>
"""
    return pagina(
        titulo=f"Precio {dp} hoy en {P['nombre']}, {P['plaza']} por {P['plaza']}",
        desc=(f"{p['nombre']}: {cop(prom)} por kilo en promedio. Compara {len(frescos)} {P['plazas_largo']} de {P['nombre']}: "
              f"la más cara es {plazas[cara['zs']]['nombre']} y la más barata {plazas[barata['zs']]['nombre']}."),
        ruta=p["url"], cuerpo=cuerpo, nivel=1, activo="productos", ultima=ultima)


def pagina_plaza(z, prods, plazas, ultima):
    base = "../"
    con_var = [c for c in z["combos"] if c["ult"][0] == z["ultima"] and creible(c)]
    suben = sorted((c for c in con_var if c["var"] > 0), key=lambda c: -c["var"])[:5]
    bajan = sorted((c for c in con_var if c["var"] < 0), key=lambda c: c["var"])[:5]

    def lista(cs, vacio):
        if not cs:
            return f'<p class="sec-lead">{vacio}</p>'
        return '<ul class="mov">' + "".join(
            f'<li><a href="{base}{c["url"]}"><span class="mov-n">{e(prods[c["ps"]]["nombre"])}</span>'
            f'<span class="mov-p">{cop(c["ult"][3])}</span>{delta_html(c["var"])}</a></li>' for c in cs) + "</ul>"

    grupos = {}
    for c in z["combos"]:
        grupos.setdefault(prods[c["ps"]]["grupo"], []).append(c)
    tablas = ""
    for grupo in sorted(grupos):
        filas = "".join(
            f'<tr><th scope="row"><a href="{base}{c["url"]}">{e(prods[c["ps"]]["nombre"])}</a></th><td>{cop(c["ult"][1])}</td>'
            f'<td class="fuerte">{cop(c["ult"][3])}</td><td>{cop(c["ult"][2])}</td><td>{delta_html(c["var"])}</td>'
            f'<td>{fecha_corta(c["ult"][0])}</td></tr>' for c in grupos[grupo])
        tablas += (f'<h3 class="grupo-h">{e(grupo)}</h3><div class="tabla-caja"><table class="tabla t-ancha">'
                   f'{cabeza_tabla("Producto", ("Cambio", "Dato del"))}<tbody>{filas}</tbody></table></div>')
    chips = "".join(f'<a href="{base}{o["url"]}">{e(o["nombre"])}</a>' for o in plazas.values() if o["slug"] != z["slug"])
    aviso = "" if z["ultima"] >= (d(ultima) - timedelta(days=7)).isoformat() else (
        f'<p class="aviso">Esta {P["plaza"]} lleva varios días sin dato nuevo.</p>')
    cuerpo = f"""
<nav class="miga" aria-label="Ruta"><a href="{base}index.html">Inicio</a><span aria-hidden="true">/</span><a href="{base}index.html#plazas">{P['Plazas']}</a><span aria-hidden="true">/</span><span>{e(z['nombre'])}</span></nav>
<section class="hero">
  <p class="eyebrow">{e(z['lugar'])}</p>
  <h1>Precios de hoy en {e(z['nombre'])}</h1>
  <p class="lead">{len(z['combos'])} productos, precio mayorista por kilo. Último dato: {fecha_larga(z['ultima'])}.</p>
  {aviso}
</section>

<section class="sec dos">
  <div><h2 class="sec-h">Lo que más subió</h2>{lista(suben, 'Nada subió frente al reporte anterior.')}</div>
  <div><h2 class="sec-h">Lo que más bajó</h2>{lista(bajan, 'Nada bajó frente al reporte anterior.')}</div>
</section>

<section class="sec">
  <h2 class="sec-h">Todos los precios</h2>
  <p class="sec-lead">Toca un producto para ver su gráfica y el precio por {P['carga']} y tonelada.</p>
  {tablas}
</section>

<section class="sec">
  <h2 class="sec-h">Otras {P['plazas']}</h2>
  <div class="chips">{chips}</div>
</section>
"""
    return pagina(
        titulo=f"Precios de hoy en {z['nombre']}: lista por producto",
        desc=(f"Precios mayoristas de {len(z['combos'])} {P['clases']} en {z['nombre']}, por kilo, "
              f"con lo que subió y bajó. Último dato: {fecha_larga(z['ultima'])}. Fuente: {P['fuente']}."),
        ruta=z["url"], cuerpo=cuerpo, nivel=1, activo="plazas", ultima=ultima)


def pagina_inicio(prods, plazas, combos, ultima):
    hoy = [c for c in combos if c["ult"][0] == ultima and creible(c)]
    suben = sorted((c for c in hoy if c["var"] > 0), key=lambda c: -c["var"])[:6]
    bajan = sorted((c for c in hoy if c["var"] < 0), key=lambda c: c["var"])[:6]

    def lista(cs, vacio):
        if not cs:
            return f'<p class="sec-lead">{vacio}</p>'
        return '<ul class="mov">' + "".join(
            f'<li><a href="{c["url"]}"><span class="mov-n">{e(prods[c["ps"]]["nombre"])}<small>{e(plazas[c["zs"]]["nombre"])}</small></span>'
            f'<span class="mov-p">{cop(c["ult"][3])}</span>{delta_html(c["var"])}</a></li>' for c in cs) + "</ul>"

    mezcla = [c for par in zip(suben, bajan) for c in par]
    cinta_items = "".join(
        f'<span class="cinta-item"><b>{e(prods[c["ps"]]["nombre"])}</b><small>{e(plazas[c["zs"]]["plaza"])}</small>'
        f'{cop(c["ult"][3])} {delta_html(c["var"])}</span>' for c in mezcla)
    cinta = f'<div class="cinta" aria-hidden="true"><div class="cinta-pista">{cinta_items}{cinta_items}</div></div>' if mezcla else ""

    op_prod = "".join(f'<option value="{p["slug"]}"{" selected" if p["slug"] == P["producto_def"] else ""}>{e(p["nombre"])}</option>'
                      for p in prods.values() if p["prom"])
    op_plaza = f'<option value="">Todas las {P["plazas"]}</option>' + "".join(
        f'<option value="{z["slug"]}">{e(z["rotulo"])}</option>' for z in plazas.values())

    tarjetas_p = ""
    for grupo in sorted({p["grupo"] for p in prods.values()}):
        items = "".join(
            f'<a class="ficha reveal" href="{p["url"]}"><span class="ficha-n">{e(p["nombre"])}</span>'
            f'<span class="ficha-p">{cop(p["prom"])}<small>/kg</small></span><span class="ficha-s">{p["n"]} {P["plazas"]}</span></a>'
            for p in prods.values() if p["grupo"] == grupo and p["prom"])
        tarjetas_p += f'<h3 class="grupo-h">{e(grupo)}</h3><div class="fichas">{items}</div>'
    tarjetas_z = "".join(
        f'<a class="ficha reveal" href="{z["url"]}"><span class="ficha-n">{e(z["plaza"])}</span>'
        f'<span class="ficha-c">{e(z["bajo"])}</span><span class="ficha-s">{len(z["combos"])} productos · {fecha_corta(z["ultima"])}</span></a>'
        for z in plazas.values())
    preguntas = [
        ("¿De dónde salen estos precios?", P["de_donde"]),
        ("¿Es lo que le pagan al productor?", "No exactamente. " + nota_precio()),
        ("¿Cada cuánto se actualiza?",
         f"Cada día de mercado. No todas las {P['plazas']} reportan todos los días, así que cada precio muestra la fecha de su último dato."),
        (f"¿Por qué no aparece mi producto o mi {P['plaza']}?",
         f"Aquí están los productos principales de las {P['plazas_largo']} que reportan a {P['fuente']}. Si no está ahí, aquí tampoco."),
    ]
    cuerpo = f"""
<section class="portada">
  <div class="portada-in">
    <p class="eyebrow">{e(P['nombre'])} · Actualizado: {fecha_larga(ultima)}</p>
    <h1>Precios del campo, hoy</h1>
    <p class="lead">A cómo está el kilo en {len(plazas)} {P['plazas_largo']} de {e(P['nombre'])}. Para vender, comprar o negociar sabiendo el precio.</p>
    <form class="buscador" data-buscador action="#productos">
      <label>Producto<select data-b-prod>{op_prod}</select></label>
      <label>{P['Plaza']}<select data-b-plaza>{op_plaza}</select></label>
      <button type="submit" class="btn">Ver precio</button>
    </form>
  </div>
  <svg class="lomas" viewBox="0 0 1200 160" preserveAspectRatio="none" aria-hidden="true">
    <path class="loma-1" d="M0 90C200 30 380 40 600 85S1000 130 1200 60V160H0Z"/>
    <path class="loma-2" d="M0 122C250 72 450 152 700 107S1050 62 1200 112V160H0Z"/>
    <path class="loma-3" d="M0 142C300 112 520 162 800 137S1100 122 1200 142V160H0Z"/>
  </svg>
</section>
{cinta}
<section class="sec dos">
  <div><h2 class="sec-h">Lo que más subió</h2>{lista(suben, 'Nada subió frente al reporte anterior.')}</div>
  <div><h2 class="sec-h">Lo que más bajó</h2>{lista(bajan, 'Nada bajó frente al reporte anterior.')}</div>
</section>

<section class="sec" id="productos">
  <h2 class="sec-h">Productos</h2>
  <p class="sec-lead">Precio por kilo, promedio entre las {P['plazas']} con dato reciente.</p>
  {tarjetas_p}
</section>

<section class="sec" id="plazas">
  <h2 class="sec-h">{P['Plazas']}</h2>
  <div class="fichas">{tarjetas_z}</div>
</section>

<section class="sec" id="como-leer">
  <h2 class="sec-h">Cómo leer estos precios</h2>
  <ol class="pasos">
    <li class="reveal"><span class="paso-n">1</span><h3>Es precio mayorista</h3><p>A como se vende dentro de la {P['plaza']}, por kilo. No es el precio de la tienda ni el de la finca.</p></li>
    <li class="reveal"><span class="paso-n">2</span><h3>Mínimo, {P['ref']} y máximo</h3><p>El mismo día el producto se vende a varios precios según calidad y tamaño. El {P['ref']} es la referencia.</p></li>
    <li class="reveal"><span class="paso-n">3</span><h3>Compara antes de vender</h3><p>Mira la misma carga en dos o tres {P['plazas']}. A veces el viaje más largo se paga solo.</p></li>
  </ol>
</section>

<section class="sec">
  <h2 class="sec-h">Preguntas</h2>
  {faq(preguntas)}
</section>
"""
    return pagina(
        titulo=f"Precios del campo hoy: a cómo está el kilo en las {P['plazas_largo']} de {P['nombre']}",
        desc=(f"Precios mayoristas de {len(prods)} {P['clases']} en {len(plazas)} {P['plazas_largo']} de {P['nombre']}, "
              f"actualizados con los datos de {P['fuente']}. Por kilo, {P['carga']} y tonelada."),
        ruta="index.html", cuerpo=cuerpo, nivel=0, activo="inicio", ultima=ultima)


def manifest_js(prods, plazas):
    orden = list(plazas)
    datos = {
        "name": MARCA,
        "pais": P["nombre"],
        "plazas": orden,
        "tiene": {p["slug"]: sorted(orden.index(c["zs"]) for c in p["combos"]) for p in prods.values()},
    }
    return ('(function () {\n  "use strict";\n  window.__BRAND__ = '
            + json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + ";\n})();\n")


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")


def armar_pais():
    """Arma las paginas del pais P. Devuelve {ruta desde la raiz del sitio: fecha}."""
    salida = RAIZ / P["carpeta"] if P["carpeta"] else RAIZ
    prods, plazas, combos, ultima = cargar()
    for carpeta in ("precio", "productos", "plazas"):
        if (salida / carpeta).exists():
            shutil.rmtree(salida / carpeta)
    paginas = {"index.html": pagina_inicio(prods, plazas, combos, ultima)}
    for p in prods.values():
        if p["prom"]:
            paginas[p["url"]] = pagina_producto(p, prods, plazas, ultima)
    for z in plazas.values():
        paginas[z["url"]] = pagina_plaza(z, prods, plazas, ultima)
    for c in combos:
        paginas[c["url"]] = pagina_combo(c, prods, plazas, ultima)
    for ruta, texto in paginas.items():
        escribir(salida / ruta, texto)
    escribir(salida / "lib" / "manifest.js", manifest_js(prods, plazas))
    pesos = sum(len(t.encode("utf-8")) for t in paginas.values())
    print(f"{P['nombre']}: {len(paginas)} paginas ({pesos // 1024} KB), {len(prods)} productos, "
          f"{len(plazas)} {P['plazas']}. Ultimo dato: {ultima}.")
    pre = P["carpeta"] + "/" if P["carpeta"] else ""
    return {pre + ("" if r == "index.html" else r): ultima for r in paginas}


def main():
    global P
    for v in PAISES.values():
        v["listo"] = (CACHE / v["cache"]).exists()
    if not PAISES["co"]["listo"]:
        sys.exit("Falta datos/precios.json. Ejecuta antes: python tools/datos.py")
    todas = {}
    for v in PAISES.values():
        if v["listo"]:
            P = v
            todas.update(armar_pais())
    if DOMINIO:
        urls = "".join(f"<url><loc>{e(DOMINIO + '/' + r)}</loc><lastmod>{f}</lastmod></url>\n" for r, f in todas.items())
        escribir(RAIZ / "sitemap.xml",
                 '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
        escribir(RAIZ / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {DOMINIO}/sitemap.xml\n")
    else:
        escribir(RAIZ / "robots.txt", "User-agent: *\nAllow: /\n")
    print(f"Total: {len(todas)} paginas. Version {VERSION}.")


if __name__ == "__main__":
    main()
