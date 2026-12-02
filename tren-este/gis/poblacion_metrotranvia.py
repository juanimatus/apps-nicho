"""Población cerca de las 25 paradas del Metrotranvía (Gutiérrez–Avellaneda).

Mide lo mismo que poblacion_estaciones.py pero para el metro, así el método 1 compara
peras con peras: la tasa de uso del metro sale de gente medida igual que la del tren.

Qué necesita (en esta misma carpeta):
  1. paradas_metrotranvia.csv -> paradas de las rutas 100 y 101 de OpenStreetMap
     (relaciones 2119332 y 3413331, bajadas de la API de OSM el 02/12/2026).
  2. Los mismos archivos de Kontur que poblacion_estaciones.py.

Uso:  python poblacion_metrotranvia.py
Salida: poblacion_metrotranvia.csv y, en pantalla, el bloque frac_influencia_metro para pegar.
Ojo con el orden: en el metro, más gente cerca = tasa por habitante MÁS CHICA = pesimista.
Por eso el pesimista es 1.000 m y el optimista 800 m (al revés que en el tren).
"""
import geopandas as gpd
import pandas as pd

from poblacion_estaciones import CalculadorPoblacionEstaciones, RADIOS_METROS, CRS_METRICO

PARADAS_CSV = "paradas_metrotranvia.csv"
DEPTOS_METRO = ("Capital", "Godoy Cruz", "Las Heras", "Maipú")   # igual que en proyeccion_tren_este.py


class CalculadorPoblacionMetro(CalculadorPoblacionEstaciones):

    def cargar(self):
        df = pd.read_csv(PARADAS_CSV).rename(columns={"parada": "estacion"})
        df["departamento"] = ""
        df["aproximada"] = "no"
        df.to_csv("_paradas_tmp.csv", index=False)
        self.estaciones_csv = "_paradas_tmp.csv"
        super().cargar()

    def resumen(self) -> pd.DataFrame:
        filas = []
        total_deptos = sum(self.total_departamento(d) for d in DEPTOS_METRO)
        for r in RADIOS_METROS:
            area = self.estaciones.buffer(r).union_all()
            cerca = self.poblacion[self.poblacion.intersects(area)].copy()
            cerca["parte"] = cerca.intersection(area).area / cerca["area_hex"] * cerca[self.columna]
            por_dep = cerca.groupby("departamento")["parte"].sum().round()
            fila = {"radio_m": r, "pob_cerca_total": round(cerca["parte"].sum()),
                    "pob_kontur_4_deptos": round(total_deptos),
                    "frac": round(cerca["parte"].sum() / total_deptos, 3)}
            fila.update({f"de_{d}": int(v) for d, v in por_dep.items()})
            filas.append(fila)
        return pd.DataFrame(filas)


if __name__ == "__main__":
    c = CalculadorPoblacionMetro()
    c.cargar()
    res = c.resumen()
    res.to_csv("poblacion_metrotranvia.csv", index=False)
    print(res.T.to_string())
    f800, f1000 = res.set_index("radio_m")["frac"][800], res.set_index("radio_m")["frac"][1000]
    print("\nPegá esto en SUPUESTOS de proyeccion_tren_este.py:\n")
    print(f'    "frac_influencia_metro": ({f1000}, {round((f800 + f1000) / 2, 3)}, {f800}),')
