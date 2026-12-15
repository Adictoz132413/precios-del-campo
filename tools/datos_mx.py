# -*- coding: utf-8 -*-
"""
PRUEBA de otro pais: precios de las centrales de abasto de Mexico (SNIIM, Secretaria de Economia).
Deja el resumen en datos/precios-mx.json con la misma forma que el de Colombia.

Uso (desde la carpeta del proyecto):
    python tools/datos_mx.py
"""
import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "datos"                # resumen pequeno que se sube a GitHub
URL = ("http://www.economia-sniim.gob.mx/NUEVO/Consultas/MercadosNacionales/PreciosDeMercado/Agricolas/"
       "ResultadosConsultaFechaFrutasYHortalizas.aspx")
TRAMOS = 3               # consultas por producto
DIAS_TRAMO = 34          # dias de cada consulta (3 x 34 = unos 100 dias de historia)
DIAS_VIVA = 21

# (id del SNIIM, nombre que mostramos, grupo). Solo calidad "Primera". Es una seleccion para la prueba.
PRODUCTOS = [
    (133, "Aguacate Hass", "Frutas"), (358, "Fresa", "Frutas"), (378, "Guayaba", "Frutas"),
    (419, "Limón con semilla", "Frutas"), (426, "Limón sin semilla", "Frutas"), (465, "Mango Ataulfo", "Frutas"),
    (522, "Manzana Red Delicious", "Frutas"), (516, "Melón Cantaloupe", "Frutas"), (551, "Naranja Valencia", "Frutas"),
    (609, "Papaya Maradol", "Frutas"), (651, "Piña", "Frutas"), (732, "Plátano Tabasco", "Frutas"),
    (787, "Sandía Sangría", "Frutas"),
    (142, "Ajo blanco", "Hortalizas"), (162, "Brócoli", "Hortalizas"), (170, "Calabacita italiana", "Hortalizas"),
    (183, "Cebolla bola", "Hortalizas"), (272, "Chayote", "Hortalizas"), (233, "Chile jalapeño", "Hortalizas"),
    (242, "Chile poblano", "Hortalizas"), (246, "Chile serrano", "Hortalizas"), (208, "Cilantro", "Hortalizas"),
    (308, "Elote", "Hortalizas"), (839, "Jitomate saladette", "Hortalizas"), (409, "Lechuga romanita", "Hortalizas"),
    (560, "Nopal", "Hortalizas"), (740, "Papa alpha", "Hortalizas"), (771, "Pepino", "Hortalizas"),
    (842, "Tomate verde", "Hortalizas"), (880, "Zanahoria", "Hortalizas"),
]
ESTADOS = {"DF": "Ciudad de México", "México": "Estado de México"}


def slug(texto):
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def pedir(pid, ini, fin):
    url = (f"{URL}?fechaInicio={ini:%d/%m/%Y}&fechaFinal={fin:%d/%m/%Y}&ProductoId={pid}&OrigenId=-1&Origen=Todos"
           "&DestinoId=-1&Destino=Todos&PreciosPorId=2&RegistrosPorPagina=5000")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for intento in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                texto = r.read().decode("utf-8", "replace")
            break
        except Exception as err:
            if intento == 2:
                print(f"  ! sin respuesta ({pid}, {ini}): {err!r}"[:160])
                return []
            time.sleep(3)
    pag = re.search(r"P[aá]gina\s+1\s+de\s+(\d+)", html.unescape(texto))
    if pag and int(pag.group(1)) > 1:
        print(f"  ! la consulta {pid} {ini} trae {pag.group(1)} paginas; solo se lee la primera")
    filas = []
    for f in re.findall(r"<tr[^>]*>(.*?)</tr>", texto, flags=re.S | re.I):
        c = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", f, flags=re.S | re.I)]
        if len(c) >= 7 and re.fullmatch(r"\d\d/\d\d/\d{4}", c[0]):
            try:
                filas.append((f"{c[0][6:]}-{c[0][3:5]}-{c[0][:2]}", c[3], float(c[4]), float(c[5]), float(c[6])))
            except ValueError:
                pass
    return filas


def partes_destino(crudo):
    estado, _, plaza = crudo.partition(":")
    estado = ESTADOS.get(estado.strip(), estado.strip())
    plaza = re.sub(r"\s+", " ", plaza).strip()
    plaza = re.sub(r"\s+DF$", "", plaza)
    return estado, plaza or estado


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    hoy = date.today()
    crudo = {}        # (slug producto, destino crudo, fecha) -> lista de (min, max, frec) por origen
    productos = []
    for pid, nombre, grupo in PRODUCTOS:
        ps = slug(nombre)
        n = 0
        for t in range(TRAMOS):
            fin = hoy - timedelta(days=t * DIAS_TRAMO)
            ini = fin - timedelta(days=DIAS_TRAMO - 1)
            for fecha, destino, mn, mx, fr in pedir(pid, ini, fin):
                if fr > 0:
                    crudo.setdefault((ps, destino, fecha), []).append((mn, mx, fr))
                    n += 1
            time.sleep(0.4)
        print(f"{nombre:<24} {n} filas")
        if n:
            productos.append({"slug": ps, "nombre": nombre, "grupo": grupo})
    if not crudo:
        sys.exit("El SNIIM no devolvio datos; no se toca precios-mx.json")

    ultima = max(k[2] for k in crudo)
    viva_desde = (date.fromisoformat(ultima) - timedelta(days=DIAS_VIVA)).isoformat()

    plazas = {}
    usados = set()
    for destino in sorted({k[1] for k in crudo}):
        estado, plaza = partes_destino(destino)
        s = slug(plaza)[:60].strip("-")
        if s in usados:
            s = slug(f"{plaza} {estado}")[:70].strip("-")
        usados.add(s)
        dentro = slug(estado) in slug(plaza)
        plazas[destino] = {"id": destino, "slug": s, "ciudad": estado, "plaza": plaza, "depto": estado,
                           "nombre": plaza if dentro else f"{plaza} ({estado})"}

    series = {}
    for (ps, destino, fecha), filas in crudo.items():
        mn = min(f[0] for f in filas)
        mx = max(f[1] for f in filas)
        fr = sum(f[2] for f in filas) / len(filas)
        series.setdefault(f'{ps}|{plazas[destino]["slug"]}', {})[fecha] = [fecha, round(mn, 2), round(mx, 2), round(fr, 2)]

    salida = {}
    for clave, por_fecha in series.items():
        lista = [por_fecha[k] for k in sorted(por_fecha)]
        if lista[-1][0] >= viva_desde:
            salida[clave] = lista

    vivas = sorted((p for p in plazas.values() if any(k.endswith("|" + p["slug"]) for k in salida)),
                   key=lambda p: (slug(p["ciudad"]), slug(p["plaza"])))
    for p in vivas:
        p["ultima"] = max(v[-1][0] for k, v in salida.items() if k.endswith("|" + p["slug"]))
    prods = sorted((p for p in productos if any(k.startswith(p["slug"] + "|") for k in salida)), key=lambda p: p["slug"])

    datos = {"generado": datetime.now().isoformat(timespec="seconds"), "ultima_fecha": ultima,
             "productos": prods, "plazas": vivas, "series": salida}
    destino = CACHE / "precios-mx.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"\nUltima fecha: {ultima}. Productos: {len(prods)}; centrales: {len(vivas)}; precios: {len(salida)}")
    for p in vivas:
        print(f"  {p['slug']:<62} {p['nombre'][:60]}")
    print(f"Guardado: {destino} ({destino.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
