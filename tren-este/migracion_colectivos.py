"""Método 2: demanda del Tren del Este por MIGRACIÓN desde los colectivos del Este y desde el auto.

Idea: parte de la gente que hoy viaja en Nueva Generación y Dicetours (datos SUBE 2026)
podría pasarse al tren. Se estima así:

    viajes en tren = viajes de colectivo por día hábil
                   × % de esos viajes que corren por el corredor del tren
                   × % que efectivamente se pasaría al tren
                   + personas que hoy van en auto por la Ruta 7 × % que dejaría el auto

Igual que en el método 1, NO es pronóstico: son escenarios con supuestos editables.

Uso: python migracion_colectivos.py   (necesita dat-ab-usos-2026.csv en la misma carpeta
y proyeccion_tren_este.py para el gráfico comparativo)
Necesita: pip install numpy pandas matplotlib seaborn
"""
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import pyplot as plt

from proyeccion_tren_este import (ProyectorTrenEste, ESCENARIOS, COLORES, elegir,
                                  sortear_triangular, VALIDACIONES_HABIL_METRO)

EMPRESAS_ESTE = ("NUEVA GENERACION", "DI CE TOURS")

# SUBE empieza a registrar a estas empresas el 29/04/2026 (llegada de SUBE al Este).
# Usamos solo meses completos y definitivos.
MESES_COMPLETOS = (5, 6, 7, 8, 9, 10)

SUPUESTOS_MIGRACION = {
    # (pesimista, medio, optimista)
    # % de los viajes de colectivo que hacen un recorrido que el tren podría reemplazar
    # (origen y destino cerca de estaciones entre Junín, San Martín, Maipú y Luján).
    # Se usa SOLO si LINEAS_CORREDOR está vacío.
    "share_corredor_general": (0.15, 0.25, 0.35),

    # % de esos viajes que se pasaría al tren. Lo baja el transbordo obligado al metro para
    # llegar al centro; lo sube si el tren es más rápido o más barato que el colectivo.
    "tasa_migracion": (0.10, 0.20, 0.35),

    "simulaciones": 10_000,
    "semilla": 42,
}

# OPCIONAL, y es lo que más mejora el modelo: completá qué líneas corren por el corredor
# y qué parte de sus pasajeros (pesimista, medio, optimista). Ejemplo de formato:
#   "760 B": (0.3, 0.5, 0.7),
# Si queda vacío, se usa share_corredor_general sobre el total de las dos empresas.
# Confirmado por Juani (02/12/2026): estas líneas viajan del Este al Gran Mendoza.
# Se aceptan prefijos: "760" incluye 760 A, 760 B, etc.
# El triple es qué parte de sus pasajeros sube y baja cerca de estaciones del tren (supuesto).
LINEAS_CORREDOR: dict[str, tuple] = {
    "720 L": (0.4, 0.6, 0.8),
    "707 B": (0.4, 0.6, 0.8),
    "712 C": (0.4, 0.6, 0.8),
    "760": (0.4, 0.6, 0.8),
    "758": (0.4, 0.6, 0.8),
    "762": (0.4, 0.6, 0.8),
    "768": (0.4, 0.6, 0.8),
}

# Componente AUTO: el tren también busca competirle al auto particular.
# Dato: Ruta 7, tramo Variante Palmira - Arturo González (Maipú), TMDA ~35.000 vehículos/día
# (Los Andes y El Sol, 28/10/2025; año del aforo no informado).
TMDA_RUTA7_MAIPU = 35_000
SUPUESTOS_AUTO = {
    "share_autos_particulares": (0.70, 0.75, 0.80),  # resto: camiones, colectivos, utilitarios
    "share_viajes_corredor": (0.20, 0.30, 0.40),     # viajes recurrentes Este <-> Gran Mendoza que el tren cubre
    "ocupacion_por_auto": (1.2, 1.3, 1.4),           # personas por auto
    "captura_modal": (0.01, 0.03, 0.06),             # % de esas personas que deja el auto por el tren
}

FUENTE = ("Fuente: SUBE 2026 (datos.gob.ar), may–oct, días hábiles. "
          "Escenarios con supuestos, no pronóstico.")


def es_empresa_este(serie: pd.Series) -> pd.Series:
    s = serie.astype(str).str.upper()
    return s.str.contains("|".join(EMPRESAS_ESTE), na=False)


class AnalizadorMigracion:

    def __init__(self, ruta_csv: str = "dat-ab-usos-2026.csv",
                 supuestos: dict = SUPUESTOS_MIGRACION, lineas_corredor: dict = LINEAS_CORREDOR):
        self.ruta_csv = ruta_csv
        self.s = supuestos
        self.lineas_corredor = lineas_corredor
        self.df_diario: pd.DataFrame | None = None
        self.df_lineas: pd.DataFrame | None = None
        self.df_escenarios: pd.DataFrame | None = None

    def cargar_y_transformar(self) -> pd.DataFrame:
        crudo = pd.read_csv(self.ruta_csv)
        df = crudo[(crudo["PROVINCIA"].astype(str).str.strip().str.upper() == "MENDOZA")
                   & es_empresa_este(crudo["NOMBRE_EMPRESA"])].copy()
        df["fecha"] = pd.to_datetime(df["DIA_TRANSPORTE"], errors="coerce")
        df["pasajes"] = pd.to_numeric(df["CANTIDAD"].astype(str).str.replace(",", ".", regex=False),
                                      errors="coerce")
        df["empresa"] = np.where(df["NOMBRE_EMPRESA"].str.upper().str.contains("NUEVA"),
                                 "Nueva Generación", "Dicetours")
        df["LINEA"] = df["LINEA"].astype(str).str.strip().str.upper()
        df = df.dropna(subset=["fecha", "pasajes"])
        df = df[df["fecha"].dt.month.isin(MESES_COMPLETOS) & (df["fecha"].dt.dayofweek < 5)]
        self.df_diario = df

        # promedio por día hábil de cada línea (días sin registro cuentan como 0)
        n_dias = df["fecha"].nunique()
        self.df_lineas = (df.groupby(["empresa", "LINEA"])["pasajes"].sum() / n_dias).round() \
            .rename("prom_dia_habil").reset_index().sort_values("prom_dia_habil", ascending=False)
        return self.df_lineas

    def viajes_lineas_corredor(self, esc: str | None = None, rng=None, n: int = 0):
        """Suma por prefijo de línea; con rng sortea, si no usa el escenario."""
        total = 0
        for pref, v in self.lineas_corredor.items():
            viajes = self.df_lineas.loc[self.df_lineas["LINEA"].str.startswith(pref), "prom_dia_habil"].sum()
            total = total + viajes * (sortear_triangular(rng, v, n) if rng is not None else elegir(v, esc))
        return total

    def demanda_desde_auto(self, esc: str | None = None, rng=None, n: int = 0):
        out = TMDA_RUTA7_MAIPU
        for v in SUPUESTOS_AUTO.values():
            out = out * (sortear_triangular(rng, v, n) if rng is not None else elegir(v, esc))
        return out

    def total_habil(self) -> float:
        return float(self.df_lineas["prom_dia_habil"].sum())

    def base_corredor(self, esc: str) -> float:
        """Viajes por día hábil que corren por el corredor del tren."""
        if self.lineas_corredor:
            return self.viajes_lineas_corredor(esc)
        return self.total_habil() * elegir(self.s["share_corredor_general"], esc)

    def escenarios_por_migracion(self) -> pd.DataFrame:
        if self.df_lineas is None:
            self.cargar_y_transformar()
        filas = []
        for esc in ESCENARIOS:
            base = self.base_corredor(esc)
            tasa = elegir(self.s["tasa_migracion"], esc)
            desde_colectivo = base * tasa
            desde_auto = self.demanda_desde_auto(esc)
            filas.append({"escenario": esc, "viajes_colectivo_habil": round(self.total_habil()),
                          "viajes_en_corredor": round(base), "tasa_migracion": tasa,
                          "desde_colectivo": round(desde_colectivo), "desde_auto": round(desde_auto),
                          "viajes_tren_dia_habil": round(desde_colectivo + desde_auto)})
        self.df_escenarios = pd.DataFrame(filas)
        return self.df_escenarios

    def simular(self) -> np.ndarray:
        rng = np.random.default_rng(self.s["semilla"])
        n = self.s["simulaciones"]
        tasa = sortear_triangular(rng, self.s["tasa_migracion"], n)
        if self.lineas_corredor:
            base = self.viajes_lineas_corredor(rng=rng, n=n)
        else:
            base = self.total_habil() * sortear_triangular(rng, self.s["share_corredor_general"], n)
        return base * tasa + self.demanda_desde_auto(rng=rng, n=n)

    # ---- gráficos ----
    def generar_graficos(self, proyector: ProyectorTrenEste) -> list[str]:
        if self.df_escenarios is None:
            self.escenarios_por_migracion()
        sns.set_theme(style="whitegrid")
        archivos = []

        # M1: dónde está la demanda hoy (top 15 líneas)
        top = self.df_lineas.head(15).copy()
        top["etiqueta"] = top["LINEA"] + " (" + top["empresa"] + ")"
        fig, ax = plt.subplots(figsize=(10, 5.5))
        sns.barplot(data=top, y="etiqueta", x="prom_dia_habil", hue="empresa", dodge=False, ax=ax)
        ax.set_title(f"Colectivos del Este: las 15 líneas más usadas\n"
                     f"(total ambas empresas: {self.total_habil():,.0f} validaciones/día hábil)".replace(",", "."))
        ax.set_xlabel("Validaciones promedio por día hábil (may–oct 2026)"); ax.set_ylabel("")
        ax.legend(title="")
        fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.text(0.01, 0.005, FUENTE, fontsize=7, color="gray")
        archivos.append("m1_lineas_este.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)

        # M2: comparación de los dos métodos
        if proyector.df_escenarios is None:
            proyector.calcular_escenarios()
        sim1 = proyector.simular()["viajes_dia_habil"].to_numpy()
        sim2 = self.simular()
        comp = pd.concat([
            proyector.df_escenarios[["escenario", "viajes_dia_habil"]].assign(metodo="1. Analogía con el Metrotranvía"),
            self.df_escenarios[["escenario", "viajes_tren_dia_habil"]]
                .rename(columns={"viajes_tren_dia_habil": "viajes_dia_habil"}).assign(metodo="2. Migración (colectivo + auto)"),
        ])
        fig, ax = plt.subplots(figsize=(10, 5))
        sns.barplot(data=comp, x="metodo", y="viajes_dia_habil", hue="escenario", palette=COLORES, ax=ax)
        for i, sim in enumerate((sim1, sim2)):
            p10, p50, p90 = np.percentile(sim, [10, 50, 90])
            ax.errorbar(i + 0.42, p50, yerr=[[p50 - p10], [p90 - p50]], fmt="o", color="black", capsize=5)
            ax.text(i + 0.46, p50, f" P10–P90\n {p10:,.0f}–{p90:,.0f}".replace(",", "."), fontsize=8, va="center")
        for c in [c for c in ax.containers if hasattr(c, "datavalues")]:
            ax.bar_label(c, labels=[f"{v:,.0f}".replace(",", ".") for v in c.datavalues], fontsize=8, padding=2)
        ax.axhline(VALIDACIONES_HABIL_METRO, color="tab:blue", ls=":", lw=1.5, label="Metrotranvía hoy")
        ax.set_xlim(-0.5, 1.95)
        ax.set_title("Dos métodos distintos: viajes por día hábil en el Tren del Este")
        ax.set_xlabel(""); ax.set_ylabel("Viajes por día hábil")
        ax.legend(title="", fontsize=8, loc="upper left")
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        fig.text(0.01, 0.005, "Fuentes: Censo 2022 (INDEC); SUBE 2026 (datos.gob.ar); Kontur Population 2023 y OpenStreetMap (HDX). Escenarios con supuestos, no pronóstico.",
                 fontsize=7, color="gray")
        archivos.append("m2_comparacion_metodos.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)

        # M3: de dónde vendrían los pasajeros (colectivo vs. auto)
        e = self.df_escenarios
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.bar(e["escenario"], e["desde_colectivo"], color="#4c72b0", label="Vienen del colectivo")
        ax.bar(e["escenario"], e["desde_auto"], bottom=e["desde_colectivo"], color="#dd8452", label="Vienen del auto")
        for i, r in e.iterrows():
            pct = r["desde_auto"] / r["viajes_tren_dia_habil"] * 100
            ax.text(i, r["viajes_tren_dia_habil"] + 60, f"{r['viajes_tren_dia_habil']:,.0f}\n({pct:.0f}% del auto)".replace(",", "."),
                    ha="center", fontsize=9)
        ax.set_ylim(0, e["viajes_tren_dia_habil"].max() * 1.2)
        ax.set_title("Método 2: ¿de dónde saldrían los pasajeros del tren?")
        ax.set_ylabel("Viajes por día hábil"); ax.legend(loc="upper left")
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        fig.text(0.01, 0.005, "Fuentes: SUBE 2026 (datos.gob.ar); TMDA Ruta 7 Maipú ~35.000 veh/día (Los Andes, 28/10/2025). Supuestos editables.",
                 fontsize=7, color="gray")
        archivos.append("m3_origen_pasajeros.png"); fig.savefig(archivos[-1], dpi=150); plt.close(fig)
        return archivos


if __name__ == "__main__":
    m = AnalizadorMigracion()
    m.cargar_y_transformar()
    m.df_lineas.to_csv("lineas_este_promedio_habil.csv", index=False)
    print(m.escenarios_por_migracion().to_string(index=False))
    print("Gráficos:", m.generar_graficos(ProyectorTrenEste()))
