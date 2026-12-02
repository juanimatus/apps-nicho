# Tren de Cercanías del Este (Mendoza): escenarios de uso

**No es un pronóstico.** El tren todavía no opera. Son escenarios (bajo, medio y alto) armados con supuestos explícitos que se pueden editar en el bloque `SUPUESTOS` de cada script.

- `informe_tecnico_tren_este.docx`: el informe técnico completo.
- `resumen_tren_este.md`: el resumen con método, resultados y fuentes.
- `proyeccion_tren_este.py`: método 1, por analogía con el Metrotranvía (gráficos `t1` a `t4`).
- `migracion_colectivos.py`: método 2, por migración desde el colectivo y el auto (gráficos `m1` a `m3`).
- `gis/`: ubicación de las 19 estaciones y de las 25 paradas del Metrotranvía, más la población que vive a 800 y 1.000 m de cada una.

## Datos que hay que bajar aparte

No están en el repo por su tamaño:

- `dat-ab-usos-2026.csv`: validaciones SUBE 2026, de datos.gob.ar. Va en esta carpeta.
- Kontur Population Argentina 2023 y Kontur Boundaries Argentina, de [HDX](https://data.humdata.org/dataset/kontur-population-argentina). Van descomprimidos en `gis/`.
- HOTOSM Argentina Railways y Populated Places, de [HDX](https://data.humdata.org/dataset/hotosm_arg_railways). Solo los necesita `gis/ubicar_estaciones.py`.

Necesita: `pip install numpy pandas matplotlib seaborn geopandas pyarrow`

Los datos de estaciones y paradas son de © colaboradores de OpenStreetMap, con licencia ODbL.
