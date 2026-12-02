"""Análisis proyectivo de uso del Tren de Cercanías del Este (Mendoza).

IMPORTANTE: esto NO es un pronóstico. El tren no opera todavía (obras desde julio 2026,
primera formación prevista para pruebas en junio 2027) y no existen datos de uso propios.
Lo que hace el script es armar ESCENARIOS (bajo / medio / alto) a partir de supuestos
explícitos, usando como analogía la tasa de uso por habitante del Metrotranvía (datos SUBE 2026
de tu TP). Todos los supuestos están en el bloque SUPUESTOS y se pueden cambiar.

Uso: python proyeccion_tren_este.py   (genera 4 gráficos PNG + un CSV con resultados)
Necesita: pip install numpy pandas matplotlib seaborn
Mantiene la misma estructura que tu TP: funciones sueltas + una clase con métodos.
"""
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import pyplot as plt

# =====================================================================
# 1) DATOS CON FUENTE (no se tocan salvo que cambie la fuente)
# =====================================================================

# Población Censo 2022, resultados definitivos INDEC.
# Fuente: citypopulation.de (cita INDEC) y Los Andes, 21/11/2023.
POBLACION_2022 = {
    "Capital": 127_160,
    "Godoy Cruz": 195_159,
    "Guaymallén": 321_966,
    "Las Heras": 234_401,
    "Maipú": 219_402,
    "Luján de Cuyo": 175_056,
    "San Martín": 139_792,
    "Junín": 46_604,
    "Rivadavia": 63_724,
    "Santa Rosa": 19_382,
    "La Paz": 12_086,
}

# Metrotranvía 2026 (tu TP, SUBE datos.gob.ar): validaciones promedio por día.
VALIDACIONES_HABIL_METRO = 4_950
VALIDACIONES_FINDE_METRO = 1_600

# Tren del Este (fuentes de prensa, 2026): 45 km, 19 estaciones, 3 triplas CRRC
# de 506 pasajeros cada una. Departamentos servidos: Junín, San Martín, Maipú, Luján de Cuyo.
CAPACIDAD_POR_FORMACION = 506

# =====================================================================
# 2) SUPUESTOS EDITABLES: cada uno es (pesimista, medio, optimista)
#    "pesimista" = el valor que da MENOS demanda, aunque sea el número más grande.
# =====================================================================
SUPUESTOS = {
    # Departamentos que consideramos "área de servicio" del Metrotranvía
    # y qué fracción de su población vive cerca de una parada.
    # Una fracción más grande hace que la tasa por habitante sea MÁS CHICA (pesimista).
    # CALCULADO con mapas (gis/poblacion_metrotranvia.py, 02/12/2026), igual que el tren:
    # pesimista = a 1.000 m de alguna de las 25 paradas, optimista = a 800 m, medio = promedio.
    # Paradas: rutas 100/101 de OpenStreetMap. Antes era el supuesto (0.35, 0.25, 0.18).
    "deptos_metro": ["Capital", "Godoy Cruz", "Las Heras", "Maipú"],
    "frac_influencia_metro": (0.252, 0.225, 0.198),

    # Fracción de la población de cada departamento que vive cerca de una estación del tren.
    # CALCULADO con mapas (gis/poblacion_estaciones.py, 02/12/2026): pesimista = a 800 m de
    # alguna estación, optimista = a 1.000 m, medio = promedio. Población: Kontur Population
    # Argentina 2023-11-01 (hexágonos de 400 m, HDX); estaciones: OpenStreetMap (snapshot
    # 07/10/2026 vía HOTOSM/HDX); límites de departamento: Kontur Boundaries (OSM).
    # General Ortega: estación en desuso del FC San Martín en OSM. Antes eran supuestos a ojo:
    # Junín (0.15, 0.25, 0.35), San Martín (0.20, 0.30, 0.40), Maipú (0.10, 0.15, 0.20),
    # Luján de Cuyo (0.05, 0.08, 0.12).
    "frac_influencia_tren": {
        "Junín": (0.072, 0.085, 0.099),
        "San Martín": (0.053, 0.068, 0.083),
        "Maipú": (0.147, 0.174, 0.201),
        "Luján de Cuyo": (0.042, 0.051, 0.059),
    },

    # Cuánto se usa el tren por habitante cercano, comparado con el Metrotranvía (1 = igual).
    # Menor densidad y menor frecuencia empujan para abajo; viajes largos al Gran Mendoza, para arriba.
    "factor_relativo_uso": (0.40, 0.70, 1.10),

    # Meses hasta llegar al uso "en régimen" y % del régimen que tiene el primer mes.
    "meses_rampa": (36, 24, 12),
    "inicio_rampa": 0.40,

    # Relación fin de semana / hábil: se copia del Metrotranvía (1.600 / 4.950).
    "ratio_finde": VALIDACIONES_FINDE_METRO / VALIDACIONES_HABIL_METRO,

    # Chequeo de capacidad en hora pico (la frecuencia real NO está publicada):
    # qué parte de los viajes del día cae en la hora pico y cuánta va en el sentido cargado.
    "share_hora_pico": 0.12,
    "share_sentido_cargado": 0.60,

    "dias_habiles_anio": 250,
    "dias_no_habiles_anio": 115,
    "simulaciones": 10_000,
    "semilla": 42,
}

ESCENARIOS = ("Bajo", "Medio", "Alto")
COLORES = {"Bajo": "#d95f02", "Medio": "#1b9e77", "Alto": "#7570b3"}
FUENTE = ("Fuentes: Censo 2022 (INDEC); SUBE 2026 (datos.gob.ar); Kontur Population 2023 y OpenStreetMap (HDX); prensa (2026). "
          "Escenarios con supuestos, no pronóstico.")


# =====================================================================
# 3) FUNCIONES AUXILIARES
# =====================================================================
def elegir(valor_triple: tuple, escenario: str) -> float:
    """Devuelve el valor pesimista, medio u optimista según el escenario."""
    return valor_triple[ESCENARIOS.index(escenario)]


def sortear_triangular(rng, valor_triple: tuple, n: int) -> np.ndarray:
    """Sorteo triangular entre los extremos, con moda en el valor medio."""
    lo, hi = min(valor_triple), max(valor_triple)
    return rng.triangular(lo, valor_triple[1], hi, size=n)


def pie(fig):
    fig.text(0.01, 0.005, FUENTE, fontsize=7, color="gray")


# =====================================================================
# 4) CLASE PRINCIPAL
# =====================================================================
class ProyectorTrenEste:

    def __init__(self, supuestos: dict = SUPUESTOS, poblacion: dict = POBLACION_2022):
        self.s = supuestos
        self.pob = poblacion
        self.df_escenarios: pd.DataFrame | None = None
        self.simulacion: pd.DataFrame | None = None

    # ---- piezas del modelo ----
    def poblacion_area_metro(self, frac: float) -> float:
        return sum(self.pob[d] for d in self.s["deptos_metro"]) * frac

    def tasa_uso_metro(self, frac_metro: float) -> float:
        """Validaciones por día hábil por habitante cercano al Metrotranvía."""
        return VALIDACIONES_HABIL_METRO / self.poblacion_area_metro(frac_metro)

    def poblacion_area_tren(self, fracs: dict) -> float:
        return sum(self.pob[d] * f for d, f in fracs.items())

    def demanda_habil(self, frac_metro, fracs_tren, factor) -> float:
        return self.poblacion_area_tren(fracs_tren) * self.tasa_uso_metro(frac_metro) * factor

    # ---- escenarios deterministas ----
    def calcular_escenarios(self) -> pd.DataFrame:
        filas = []
        for esc in ESCENARIOS:
            frac_metro = elegir(self.s["frac_influencia_metro"], esc)
            fracs = {d: elegir(v, esc) for d, v in self.s["frac_influencia_tren"].items()}
            factor = elegir(self.s["factor_relativo_uso"], esc)
            habil = self.demanda_habil(frac_metro, fracs, factor)
            finde = habil * self.s["ratio_finde"]
            filas.append({
                "escenario": esc,
                "poblacion_area_tren": round(self.poblacion_area_tren(fracs)),
                "tasa_metro_por_1000_hab": round(self.tasa_uso_metro(frac_metro) * 1000, 1),
                "factor_relativo_uso": factor,
                "viajes_dia_habil": round(habil),
                "viajes_dia_finde": round(finde),
                "viajes_anuales": round(habil * self.s["dias_habiles_anio"] + finde * self.s["dias_no_habiles_anio"]),
                "meses_rampa": elegir(self.s["meses_rampa"], esc),
            })
        self.df_escenarios = pd.DataFrame(filas)
        return self.df_escenarios

    # ---- incertidumbre: Monte Carlo ----
    def simular(self) -> pd.DataFrame:
        rng = np.random.default_rng(self.s["semilla"])
        n = self.s["simulaciones"]
        frac_metro = sortear_triangular(rng, self.s["frac_influencia_metro"], n)
        factor = sortear_triangular(rng, self.s["factor_relativo_uso"], n)
        pob_tren = np.zeros(n)
        for d, v in self.s["frac_influencia_tren"].items():
            pob_tren += self.pob[d] * sortear_triangular(rng, v, n)
        tasa = VALIDACIONES_HABIL_METRO / (sum(self.pob[d] for d in self.s["deptos_metro"]) * frac_metro)
        self.simulacion = pd.DataFrame({"viajes_dia_habil": pob_tren * tasa * factor})
        return self.simulacion

    def percentiles(self) -> dict:
        if self.simulacion is None:
            raise RuntimeError("Primero ejecutar simular().")
        v = self.simulacion["viajes_dia_habil"].to_numpy()
        return {f"P{p}": round(float(np.percentile(v, p))) for p in (10, 50, 90)}

    # ---- sensibilidad: qué supuesto mueve más el resultado ----
    def sensibilidad(self) -> pd.DataFrame:
        base = {
            "frac_metro": elegir(self.s["frac_influencia_metro"], "Medio"),
            "fracs": {d: elegir(v, "Medio") for d, v in self.s["frac_influencia_tren"].items()},
            "factor": elegir(self.s["factor_relativo_uso"], "Medio"),
        }
        valor_base = self.demanda_habil(base["frac_metro"], base["fracs"], base["factor"])
        filas = []

        def correr(nombre, **cambios):
            res = []
            for esc in ("Bajo", "Alto"):
                p = {**base, "fracs": dict(base["fracs"])}
                for clave, triple in cambios.items():
                    if clave.startswith("frac_tren:"):
                        p["fracs"][clave.split(":")[1]] = elegir(triple, esc)
                    else:
                        p[clave] = elegir(triple, esc)
                res.append(self.demanda_habil(p["frac_metro"], p["fracs"], p["factor"]))
            filas.append({"supuesto": nombre, "bajo": res[0], "alto": res[1]})

        correr("Uso relativo tren vs. metro", factor=self.s["factor_relativo_uso"])
        correr("Área de influencia del metro", frac_metro=self.s["frac_influencia_metro"])
        for d, v in self.s["frac_influencia_tren"].items():
            correr(f"Área de influencia: {d}", **{f"frac_tren:{d}": v})
        df = pd.DataFrame(filas)
        df["amplitud"] = df["alto"] - df["bajo"]
        df.attrs["base"] = valor_base
        return df.sort_values("amplitud")

    # ---- curva de adopción en el tiempo ----
    def rampa(self, meses: int = 48) -> pd.DataFrame:
        if self.df_escenarios is None:
            self.calcular_escenarios()
        x = np.arange(1, meses + 1)
        out = {"mes": x}
        for _, fila in self.df_escenarios.iterrows():
            m = fila["meses_rampa"]
            share = np.clip(self.s["inicio_rampa"] + (1 - self.s["inicio_rampa"]) * (x - 1) / (m - 1), 0, 1)
            out[fila["escenario"]] = fila["viajes_dia_habil"] * share
        return pd.DataFrame(out)

    # ---- ¿alcanzan los trenes? ----
    def chequeo_capacidad_pico(self) -> pd.DataFrame:
        """Pasajeros en la hora pico y sentido más cargado vs. una formación (506 lugares)."""
        if self.df_escenarios is None:
            self.calcular_escenarios()
        df = self.df_escenarios[["escenario", "viajes_dia_habil"]].copy()
        df["pasajeros_hora_pico_sentido"] = (df["viajes_dia_habil"] * self.s["share_hora_pico"]
                                             * self.s["share_sentido_cargado"]).round()
        df["formaciones_llenas_por_hora"] = (df["pasajeros_hora_pico_sentido"] / CAPACIDAD_POR_FORMACION).round(2)
        return df

    # ---- gráficos ----
    def generar_graficos(self) -> list[str]:
        if self.df_escenarios is None:
            self.calcular_escenarios()
        if self.simulacion is None:
            self.simular()
        sns.set_theme(style="whitegrid")
        archivos = []

        # G1: escenarios + rango Monte Carlo
        pc = self.percentiles()
        fig, ax = plt.subplots(figsize=(10, 5))
        sns.barplot(data=self.df_escenarios, x="escenario", y="viajes_dia_habil",
                    hue="escenario", palette=COLORES, legend=False, ax=ax)
        for i, v in enumerate(self.df_escenarios["viajes_dia_habil"]):
            ax.text(i, v + 80, f"{v:,.0f}".replace(",", "."), ha="center", fontsize=10)
        ax.axhspan(pc["P10"], pc["P90"], color="gray", alpha=0.15,
                   label=f"Rango probable P10–P90 ({pc['P10']:,}–{pc['P90']:,})".replace(",", "."))
        ax.axhline(pc["P50"], color="black", ls="--", lw=1, label=f"Mediana simulada ({pc['P50']:,})".replace(",", "."))
        ax.axhline(VALIDACIONES_HABIL_METRO, color="tab:blue", ls=":", lw=1.5,
                   label="Metrotranvía hoy (4.950 / día hábil)")
        ax.set_title("Tren del Este: viajes por día hábil en régimen, según escenario")
        ax.set_xlabel(""); ax.set_ylabel("Viajes (validaciones) por día hábil")
        ax.legend(loc="upper left", fontsize=8)
        fig.tight_layout(rect=(0, 0.03, 1, 1)); pie(fig)
        archivos.append("t1_escenarios_dia_habil.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)

        # G2: distribución simulada
        fig, ax = plt.subplots(figsize=(10, 5))
        sns.histplot(self.simulacion["viajes_dia_habil"], bins=60, color="slategray", ax=ax)
        for k, ls in (("P10", ":"), ("P50", "--"), ("P90", ":")):
            ax.axvline(pc[k], color="black", ls=ls, lw=1)
            ax.text(pc[k], ax.get_ylim()[1] * 0.92, f" {k}\n {pc[k]:,}".replace(",", "."), fontsize=8)
        ax.set_title(f"{self.s['simulaciones']:,} combinaciones de supuestos: ¿cuántos viajes por día hábil?".replace(",", "."))
        ax.set_xlabel("Viajes por día hábil"); ax.set_ylabel("Cantidad de simulaciones")
        fig.tight_layout(rect=(0, 0.03, 1, 1)); pie(fig)
        archivos.append("t2_distribucion_simulada.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)

        # G3: tornado de sensibilidad
        sens = self.sensibilidad()
        base = sens.attrs["base"]
        fig, ax = plt.subplots(figsize=(10, 5))
        y = np.arange(len(sens))
        ax.barh(y, sens["alto"] - base, left=base, color=COLORES["Alto"], label="Supuesto optimista")
        ax.barh(y, sens["bajo"] - base, left=base, color=COLORES["Bajo"], label="Supuesto pesimista")
        ax.axvline(base, color="black", lw=1)
        ax.set_yticks(y); ax.set_yticklabels(sens["supuesto"])
        ax.set_title(f"¿Qué supuesto pesa más? (base escenario medio: {base:,.0f} viajes/día hábil)".replace(",", "."))
        ax.set_xlabel("Viajes por día hábil, moviendo un supuesto por vez")
        ax.legend(loc="lower right", fontsize=8)
        fig.tight_layout(rect=(0, 0.03, 1, 1)); pie(fig)
        archivos.append("t3_sensibilidad_tornado.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)

        # G4: rampa de adopción en los primeros 4 años
        r = self.rampa()
        fig, ax = plt.subplots(figsize=(11, 5))
        ax.fill_between(r["mes"], r["Bajo"], r["Alto"], color="gray", alpha=0.12, label="Entre escenario bajo y alto")
        for esc in ESCENARIOS:
            ax.plot(r["mes"], r[esc], lw=2.2, color=COLORES[esc], label=f"Escenario {esc.lower()}")
        ax.axhline(VALIDACIONES_HABIL_METRO, color="tab:blue", ls=":", lw=1.5, label="Metrotranvía hoy (4.950 / día hábil)")
        ax.set_xlim(1, 48)
        ax.set_title("Adopción en los primeros 4 años de servicio comercial (rampa supuesta)")
        ax.set_xlabel("Mes desde el inicio del servicio comercial"); ax.set_ylabel("Viajes por día hábil")
        ax.legend(loc="center right", fontsize=8)
        fig.tight_layout(rect=(0, 0.03, 1, 1)); pie(fig)
        archivos.append("t4_rampa_adopcion.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)

        return archivos


if __name__ == "__main__":
    p = ProyectorTrenEste()
    print(p.calcular_escenarios().to_string(index=False))
    p.simular()
    print("Monte Carlo:", p.percentiles())
    print(p.chequeo_capacidad_pico().to_string(index=False))
    p.df_escenarios.to_csv("escenarios_tren_este.csv", index=False)
    print("Gráficos:", p.generar_graficos())
