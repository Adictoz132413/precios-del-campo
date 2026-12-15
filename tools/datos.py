# -*- coding: utf-8 -*-
"""
Baja los precios mayoristas del SIPSA (DANE) y los deja resumidos en
datos/precios.json para que build.py arme las paginas.
Ojo: el servidor del DANE no responde a los servidores de GitHub; esto se ejecuta en el PC (tools/actualizar.ps1).

Uso (desde la carpeta del proyecto):
    python tools/datos.py                 # baja del DANE (unos 300 MB, 1 minuto)
    python tools/datos.py --xml ruta.xml  # usa un XML ya bajado

Fuente: servicio web publico del SIPSA, operacion promediosSipsaParcial.
"""
import argparse
import json
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "tools" / "cache"      # descarga grande (no se sube)
DATOS = RAIZ / "datos"                # resumen pequeno que se sube a GitHub
URL = "https://appweb.dane.gov.co/sipsaWS/SrvSipsaUpraBeanService"
DIAS_HISTORIA = 420      # cuanto pasado guardamos (para comparar con hace un anio)
DIAS_VIVA = 21           # una plaza o un precio sin datos en estos dias no se publica

CIUDADES = {
    "BOGOTÁ, D.C.": "Bogotá", "MEDELLÍN": "Medellín", "PEREIRA": "Pereira",
    "BUCARAMANGA": "Bucaramanga", "CALI": "Cali", "BARRANQUILLA": "Barranquilla",
    "VILLAVICENCIO": "Villavicencio", "NEIVA": "Neiva", "ARMENIA": "Armenia",
    "TUNJA": "Tunja", "VALLEDUPAR": "Valledupar", "MONTERÍA": "Montería",
    "IBAGUÉ": "Ibagué", "SAN JOSÉ DE CÚCUTA": "Cúcuta", "CÚCUTA": "Cúcuta",
    "SINCELEJO": "Sincelejo", "PASTO": "Pasto", "MANIZALES": "Manizales",
    "CARTAGENA DE INDIAS": "Cartagena", "POPAYÁN": "Popayán", "SANTA MARTA": "Santa Marta",
}
GRUPOS = {
    "FRUTAS": "Frutas",
    "VERDURAS Y HORTALIZAS": "Verduras y hortalizas",
    "TUBERCULOS, RAICES Y PLATANOS": "Tubérculos, raíces y plátanos",
}


def slug(texto):
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def bajar(destino):
    sobre = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" '
        'xmlns:ser="http://servicios.sipsa.co.gov.dane/"><soap:Header/>'
        "<soap:Body><ser:promediosSipsaParcial/></soap:Body></soap:Envelope>"
    ).encode("utf-8")
    req = urllib.request.Request(URL, data=sobre, headers={
        "Content-Type": "application/soap+xml; charset=utf-8",
        "User-Agent": "Mozilla/5.0 (precios-del-campo)",
    })
    with urllib.request.urlopen(req, timeout=300) as r, open(destino, "wb") as f:
        while True:
            trozo = r.read(1 << 16)
            if not trozo:
                break
            f.write(trozo)


def leer(ruta_xml, desde):
    """Recorre el XML sin cargarlo entero. Devuelve filas recientes."""
    filas = []
    total = 0
    for _, elem in ET.iterparse(str(ruta_xml), events=("end",)):
        if elem.tag != "return":
            continue
        total += 1
        d = {h.tag: (h.text or "") for h in elem}
        elem.clear()
        fecha = d.get("enmaFecha", "")[:10]
        if fecha >= desde:
            filas.append(d)
    return filas, total


def nombre_producto(crudo):
    n = re.sub(r"\s+", " ", crudo.replace("*", " ")).strip()
    return n[:1].upper() + n[1:]


def partes_plaza(fuente, muni):
    ciudad = CIUDADES.get(muni.strip().upper(), muni.strip().title())
    if "," in fuente:
        plaza = fuente.split(",")[-1].strip()
    else:
        plaza = re.sub(r"\s*\(.*?\)", "", fuente).strip()
    return ciudad, plaza


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", help="XML ya descargado")
    args = ap.parse_args()

    CACHE.mkdir(parents=True, exist_ok=True)
    if args.xml:
        ruta = Path(args.xml)
    else:
        ruta = CACHE / "parcial.xml"
        print("Bajando del DANE...")
        bajar(ruta)

    desde = (date.today() - timedelta(days=DIAS_HISTORIA)).isoformat()
    filas, total = leer(ruta, desde)
    if not filas:
        sys.exit("El DANE no devolvio filas recientes; no se toca precios.json")
    ultima = max(f["enmaFecha"][:10] for f in filas)
    viva_desde = (date.fromisoformat(ultima) - timedelta(days=DIAS_VIVA)).isoformat()

    # Plazas: una por fuenId; el nombre es el mas reciente que use el DANE.
    plazas = {}
    for f in sorted(filas, key=lambda x: x["enmaFecha"]):
        ciudad, plaza = partes_plaza(f["fuenNombre"], f["muniNombre"])
        plazas[f["fuenId"]] = {
            "id": f["fuenId"], "ciudad": ciudad, "plaza": plaza,
            "depto": f["deptNombre"].strip().title().replace("D. C.", "D.C.").replace(", D.c.", ", D.C."),
            "ultima": f["enmaFecha"][:10],
        }
    for p in plazas.values():
        p["slug"] = slug(p["plaza"]) if slug(p["plaza"]) == slug(p["ciudad"]) else slug(f'{p["plaza"]} {p["ciudad"]}')
        p["nombre"] = p["plaza"] if p["plaza"] == p["ciudad"] else f'{p["plaza"]} ({p["ciudad"]})'

    productos = {}
    series = {}
    for f in filas:
        nombre = nombre_producto(f["artiNombre"])
        ps = slug(nombre)
        productos.setdefault(ps, {"slug": ps, "nombre": nombre, "grupo": GRUPOS.get(f["grupNombre"], f["grupNombre"].title())})
        try:
            fila = [f["enmaFecha"][:10], round(float(f["minimoKg"])), round(float(f["maximoKg"])), round(float(f["promedioKg"]))]
        except (KeyError, ValueError):
            continue
        if fila[3] <= 0:
            continue
        series.setdefault(f'{ps}|{plazas[f["fuenId"]]["slug"]}', {})[fila[0]] = fila

    salida_series = {}
    for clave, por_fecha in series.items():
        lista = [por_fecha[k] for k in sorted(por_fecha)]
        if lista[-1][0] >= viva_desde:
            salida_series[clave] = lista

    plazas_vivas = sorted((p for p in plazas.values() if any(k.endswith("|" + p["slug"]) for k in salida_series)),
                          key=lambda p: (p["ciudad"], p["plaza"]))
    prods_vivos = sorted((p for p in productos.values() if any(k.startswith(p["slug"] + "|") for k in salida_series)),
                         key=lambda p: slug(p["nombre"]))

    datos = {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "ultima_fecha": ultima,
        "productos": prods_vivos,
        "plazas": plazas_vivas,
        "series": salida_series,
    }
    DATOS.mkdir(parents=True, exist_ok=True)
    destino = DATOS / "precios.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print(f"Filas del DANE: {total}; recientes: {len(filas)}; ultima fecha: {ultima}")
    print(f"Productos: {len(prods_vivos)}; plazas: {len(plazas_vivas)}; precios (producto x plaza): {len(salida_series)}")
    for p in plazas_vivas:
        n = sum(1 for k in salida_series if k.endswith("|" + p["slug"]))
        print(f"  {p['slug']:<48} {p['nombre']:<46} ultimo {p['ultima']}  productos {n}")
    print("Productos:", ", ".join(p["nombre"] for p in prods_vivos))
    print(f"Guardado: {destino} ({destino.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
