"""Población cerca de las 19 estaciones del Tren del Este.

Reemplaza los supuestos de "frac_influencia_tren" del método 1 por un cálculo con mapas.

Qué necesita (en esta misma carpeta):
  1. estaciones_tren_este.csv  -> con lat y lon (WGS84) de cada estación.
  2. Kontur Population Argentina (hexágonos H3 de ~400 m, columna "population"):
     https://data.humdata.org/dataset/kontur-population-argentina  (archivo 2023-11-01, descomprimido)
  3. Kontur Boundaries Argentina (límites de departamentos, de OpenStreetMap):
     https://data.humdata.org/dataset/kontur-boundaries-argentina  (archivo 2023-06-28, descomprimido)

Cómo cuenta:
  - Cada hexágono aporta en proporción a la parte de su superficie que queda dentro del círculo
    (800 m o 1.000 m). Ejemplo: si medio hexágono cae dentro, suma la mitad de su gente.
    Supone que la gente está repartida pareja dentro de cada hexágono.
  - Cada hexágono se asigna al departamento donde cae su centro (no al de la estación),
    porque varios círculos cruzan límites (por ejemplo La Colonia, entre Junín y San Martín).
  - La fracción se calcula contra el total de Kontur del mismo departamento, no contra el Censo,
    para comparar peras con peras: Kontur subestima algunos departamentos frente al Censo 2022.

Uso:  python poblacion_estaciones.py
Necesita: pip install geopandas pandas
Salida: poblacion_por_estacion.csv, poblacion_por_departamento.csv y, en pantalla,
        el bloque frac_influencia_tren listo para pegar en proyeccion_tren_este.py.
"""
import geopandas as gpd
import pandas as pd

ESTACIONES_CSV = "estaciones_tren_este.csv"
CAPA_POBLACION = "kontur_population_AR_20231101.gpkg"
CAPA_LIMITES = "kontur_boundaries_AR_20230628.gpkg"
COLUMNA_POBLACION = "population"
RADIOS_METROS = (800, 1000)
CRS_METRICO = "EPSG:32719"   # UTM 19 Sur: mide en metros en Mendoza
CAJA_ESTE_MENDOZA = (-69.2, -33.4, -68.1, -32.7)   # lon/lat: recorta el país para ir rápido
DEPARTAMENTOS = ("Junín", "San Martín", "Maipú", "Luján de Cuyo")

# Censo 2022 (INDEC), solo como referencia para comparar con Kontur.
POBLACION_2022 = {"Junín": 46_604, "San Martín": 139_792, "Maipú": 219_402, "Luján de Cuyo": 175_056}


class CalculadorPoblacionEstaciones:

    def __init__(self, estaciones_csv=ESTACIONES_CSV, capa_poblacion=CAPA_POBLACION,
                 capa_limites=CAPA_LIMITES, columna=COLUMNA_POBLACION):
        self.estaciones_csv = estaciones_csv
        self.capa_poblacion = capa_poblacion
        self.capa_limites = capa_limites
        self.columna = columna
        self.estaciones: gpd.GeoDataFrame | None = None
        self.poblacion: gpd.GeoDataFrame | None = None

    def cargar(self):
        df = pd.read_csv(self.estaciones_csv)
        faltan = df[df["lat"].isna() | df["lon"].isna()]
        if len(faltan):
            raise ValueError(f"Faltan coordenadas en: {', '.join(faltan['estacion'])}")
        self.estaciones = gpd.GeoDataFrame(
            df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs="EPSG:4326").to_crs(CRS_METRICO)

        caja = gpd.GeoSeries.from_xy([CAJA_ESTE_MENDOZA[0], CAJA_ESTE_MENDOZA[2]],
                                     [CAJA_ESTE_MENDOZA[1], CAJA_ESTE_MENDOZA[3]], crs="EPSG:4326")
        caja_3857 = tuple(caja.to_crs("EPSG:3857").total_bounds)
        pob = gpd.read_file(self.capa_poblacion, bbox=caja_3857).to_crs(CRS_METRICO)
        pob["area_hex"] = pob.geometry.area

        lim = gpd.read_file(self.capa_limites, bbox=CAJA_ESTE_MENDOZA)
        lim = lim[lim["admin_level"] == 5].copy()
        lim["departamento"] = lim["name"].str.replace("Departamento ", "", regex=False)
        lim = lim[["departamento", "geometry"]].to_crs(CRS_METRICO)

        centros = pob[["geometry"]].copy()
        centros["geometry"] = pob.geometry.centroid
        dep = gpd.sjoin(centros, lim, predicate="within", how="left")["departamento"]
        pob["departamento"] = dep.groupby(level=0).first()
        self.poblacion = pob[[self.columna, "area_hex", "departamento", "geometry"]]

    def gente_dentro(self, pob: gpd.GeoDataFrame, area) -> float:
        """Suma la población de los hexágonos, ponderada por la parte de cada uno que cae en el área."""
        cerca = pob[pob.intersects(area)]
        parte = cerca.intersection(area).area / cerca["area_hex"]
        return float((cerca[self.columna] * parte).sum())

    def total_departamento(self, dep: str) -> float:
        return self.poblacion.loc[self.poblacion["departamento"] == dep, self.columna].sum()

    def por_estacion(self) -> pd.DataFrame:
        """Personas a 800 y 1.000 m de cada estación (con superposición entre estaciones vecinas)."""
        out = self.estaciones[["orden", "estacion", "departamento", "aproximada"]].copy()
        for r in RADIOS_METROS:
            out[f"pob_{r}m"] = [round(self.gente_dentro(self.poblacion, g.buffer(r)))
                                for g in self.estaciones.geometry]
        return out

    def por_departamento(self) -> pd.DataFrame:
        """Personas a menos de X m de alguna estación, sin contar dos veces (se unen los círculos)."""
        filas = []
        areas = {r: self.estaciones.buffer(r).union_all() for r in RADIOS_METROS}
        for dep in DEPARTAMENTOS:
            p = self.poblacion[self.poblacion["departamento"] == dep]
            total = p[self.columna].sum()
            fila = {"departamento": dep, "pob_kontur": round(total), "pob_censo_2022": POBLACION_2022[dep]}
            for r, area in areas.items():
                dentro = self.gente_dentro(p, area)
                fila[f"pob_{r}m"] = round(dentro)
                fila[f"frac_{r}m"] = round(dentro / total, 3)
            filas.append(fila)
        return pd.DataFrame(filas)

    def bloque_para_pegar(self, df_dep: pd.DataFrame) -> str:
        """Arma frac_influencia_tren: pesimista = 800 m, optimista = 1.000 m, medio = promedio."""
        lineas = ['    "frac_influencia_tren": {']
        for _, f in df_dep.iterrows():
            lo, hi = f["frac_800m"], f["frac_1000m"]
            lineas.append(f'        "{f["departamento"]}": ({lo}, {round((lo + hi) / 2, 3)}, {hi}),')
        lineas.append("    },")
        return "\n".join(lineas)


if __name__ == "__main__":
    c = CalculadorPoblacionEstaciones()
    c.cargar()
    est = c.por_estacion()
    dep = c.por_departamento()
    est.to_csv("poblacion_por_estacion.csv", index=False)
    dep.to_csv("poblacion_por_departamento.csv", index=False)
    print(est.to_string(index=False))
    print()
    print(dep.to_string(index=False))
    print("\nPegá esto en SUPUESTOS de proyeccion_tren_este.py:\n")
    print(c.bloque_para_pegar(dep))
