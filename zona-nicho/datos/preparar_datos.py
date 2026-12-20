"""Genera zona-nicho/datos_oficiales.js a partir de datos abiertos oficiales.

Fuentes (datos.produccion.gob.ar):
  - CEP: Distribución geográfica de los establecimientos productivos (por departamento y CLAE-6, años 2021-2022)
  - RENPI: Registro Nacional de Parques Industriales
Población 2022 (Censo, INDEC): solo los departamentos que ya están en tren-este/gis/poblacion_por_departamento.csv

Uso:  python3 preparar_datos.py            (descarga y genera ../datos_oficiales.js)
Requiere: pandas
"""
import io, json, re, sys, urllib.request, zipfile, csv
from pathlib import Path
import pandas as pd

BASE = "https://cdn.produccion.gob.ar/cdn-cep/establecimientos-productivos/"
RENPI = "https://cdn.produccion.gob.ar/cdn-secind/rempi-datos-abiertos/base-rempi-para-publicar.ods"
OUT = Path(__file__).resolve().parent.parent / "datos_oficiales.js"
POP = Path(__file__).resolve().parents[2] / "tren-este/gis/poblacion_por_departamento.csv"

# rubro de la app -> prefijos de CLAE-6 (como texto de 6 dígitos)
MAP = {
  "carniceria":  ["472130"],
  "verduleria":  ["472160"],
  "panaderia":   ["472171"],
  "super":       ["4711"],
  "ferreteria":  ["475230", "475290", "475250", "475240"],
  "farmacia":    ["477310"],
  "bodega":      ["1102"],
  "insumosagro": ["469010"],
  "frio":        ["522020", "463140", "1030", "829200"],
  "deposito":    ["522010", "522099", "523032", "523039", "523090"],
  "combustible": ["473000", "466110"],
  "taller":      ["452210", "452401", "452800", "452990", "452220", "452600", "452700"],
  "ferro":       ["4912"],
  "transporte":  ["492221", "492229", "492230", "492240", "492250", "492280", "492290"],
  "generacion":  ["3511"],
  "subestacion": ["351201", "351320"],
  "pozo":        ["06", "091"],
  "ducto":       ["493"],
  "tanque":      ["466121", "466129", "1920"],
  "banco":       ["6419"],
}
LETRAS = {}
# localidad del RENPI -> departamento (la base no trae departamento)
LOC2DEPTO = {"GENERAL ALVEAR": "General Alvear", "PERDRIEL": "Luján de Cuyo", "SAN MARTÍN": "San Martín", "SAN CARLOS": "San Carlos",
             "MALARGUE": "Malargüe", "GODOY CRUZ": "Godoy Cruz", "CAPDEVILA": "Las Heras", "CUADRO NACIONAL": "San Rafael",
             "VILLA CABECERA": "Santa Rosa", "GENERAL ORTEGA": "Maipú"}

def get(url):
    with urllib.request.urlopen(url, timeout=120) as r: return r.read()

def load():
    df = pd.read_csv(io.BytesIO(get(BASE + "Datos_por_departamento_y_actividad.csv")))
    act = pd.read_csv(io.BytesIO(get(BASE + "actividades_establecimientos.csv")), dtype={"clae6": str})
    act["clae6"] = act.clae6.str.zfill(6)
    return df, act

def main():
    df, act = load()
    df = df[(df.provincia == "Mendoza") & (df.anio == df.anio.max())].copy()
    anio = int(df.anio.max())
    df["c6"] = df.clae6.astype(str).str.zfill(6)
    for _, r in act.drop_duplicates("letra").iterrows(): LETRAS[r.letra] = r.letra_desc.title()

    def pack(sub):
        out = {"tot": [int(sub.Establecimientos.sum()), int(sub.Empleo.sum())], "r": {}, "l": {}}
        for rid, pre in MAP.items():
            m = sub[sub.c6.str.startswith(tuple(pre))]
            out["r"][rid] = [int(m.Establecimientos.sum()), int(m.Empleo.sum())]
        for l, m in sub.groupby("letra"):
            out["l"][l] = [int(m.Establecimientos.sum()), int(m.Empleo.sum())]
        return out

    deptos = {d: pack(s) for d, s in df.groupby("departamento")}
    if POP.exists():
        for row in csv.DictReader(open(POP, encoding="utf-8")):
            if row["departamento"] in deptos: deptos[row["departamento"]]["pob"] = int(row["pob_censo_2022"])

    # RENPI (el .ods es un zip con content.xml)
    x = zipfile.ZipFile(io.BytesIO(get(RENPI))).read("content.xml").decode()
    parques = []
    for row in re.findall(r"<table:table-row[^>]*>(.*?)</table:table-row>", x, flags=re.S):
        c = [re.sub(r"<[^>]+>", "", m.group(2) or "") for m in re.finditer(r"<table:table-cell([^>]*?)(?:/>|>(.*?)</table:table-cell>)", row, flags=re.S)]
        if len(c) > 4 and c[2].strip().upper() == "MENDOZA":
            parques.append({"n": c[1].title(), "loc": c[3].title(), "car": c[4].title(), "d": LOC2DEPTO.get(c[3].strip().upper())})

    data = {"anio": anio, "prov": pack(df), "deptos": deptos, "letras": LETRAS, "parques": parques,
            "fuentes": ["CEP – Ministerio de Economía: establecimientos productivos por departamento y CLAE (%d)" % anio,
                        "RENPI – Registro Nacional de Parques Industriales",
                        "INDEC – Censo 2022 (población, solo departamentos cargados)"]}
    OUT.write_text("/* generado por datos/preparar_datos.py — no editar a mano */\nconst OFICIAL=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print("OK", OUT, OUT.stat().st_size, "bytes;", len(deptos), "departamentos;", len(parques), "parques")
    # control: qué actividades entran en cada rubro (para revisar el mapeo)
    if "--check" in sys.argv:
        for rid, pre in MAP.items():
            m = act[act.clae6.str.startswith(tuple(pre))]
            print("\n##", rid); [print("  ", r.clae6, r.clae6_desc[:80]) for _, r in m.iterrows()]

main()
