# Población cerca de las 19 estaciones: guía paso a paso

**Objetivo:** reemplazar las fracciones supuestas del método 1 ("qué parte de cada departamento vive cerca del tren") por personas contadas en un mapa, a 800 m y a 1.000 m de cada estación.

Son 3 pasos. El 1 se hace con Google Maps y una planilla. El 2 es bajar un archivo. El 3 se puede hacer con el script (`poblacion_estaciones.py`) o a mano en QGIS (opción B).

## Las 19 estaciones (fuente: Diario UNO, 27/07/2026)

Ya están cargadas en orden en `estaciones_tren_este.csv`:

La Colonia (Junín) · Palmira · Barcala · Fray Luis Beltrán · Rodeo del Medio · General Ortega · Coquimbito · **Gutiérrez** (combina con el Metrotranvía) · Maza · Juan B. Justo · Parque Metropolitano · Rivadavia · Videla Castillo · Club FADEP · Manuel A. Sáez · Vieytes · Terrada · Bulnes · **Pueyrredón** (Luján de Cuyo, combina con el Metrotranvía)

Las nuevas (de Maza a Bulnes) llevan nombres de calles. Hay que ubicarlas donde esa calle cruza la vía.

## Paso 1: coordenadas de cada estación (unos 15 minutos)

1. Abrí `estaciones_tren_este.csv` en Google Sheets o Excel.
2. En Google Maps, activá **Capas → Transporte público** para ver la traza del ferrocarril.
3. Buscá cada estación sobre la vía y hacé **clic derecho** justo encima. El primer renglón del menú son las coordenadas, por ejemplo `-33.0491, -68.5602`. Un clic las copia.
4. Pegá el primer número en la columna `lat` y el segundo en `lon`.
5. Completá la columna `departamento` con uno de estos cuatro valores, escritos exactamente así: `Junín`, `San Martín`, `Maipú` o `Luján de Cuyo`. Si no sabés en qué departamento cae una estación, mirá la dirección que muestra Google Maps al hacer clic.
6. Guardá como CSV, con el mismo nombre y separado por comas.

**Error común:** en una planilla en español, el punto decimal se puede convertir en coma o en miles. Formateá las columnas `lat` y `lon` como **texto plano** antes de pegar.

## Paso 2: capa de población

Dos opciones:

- **Kontur Population** (la más fácil): población en hexágonos de 400 m, derivada de imágenes satelitales y calibrada con datos oficiales. Está en [HDX](https://data.humdata.org/dataset/kontur-population-dataset) con licencia CC BY. El archivo global pesa más de 1 GB. Buscá en HDX "Kontur Population Argentina", que debería tener un archivo solo del país (`.gpkg.gz`). Descomprimilo y guardalo en esta carpeta como `kontur_population_AR.gpkg`. La columna de población se llama `population`.
- **Radios censales 2022 de INDEC** (la más oficial): la cartografía está publicada en el [repositorio del CONICET](https://ri.conicet.gov.ar/handle/11336/149711) y la población por radio sale de INDEC (REDATAM). Lleva más trabajo, porque hay que unir dos tablas.

Recomendación: arrancá con Kontur. Si el análisis va a circular, mencioná la fuente y la fecha del archivo.

## Paso 3, opción A: el script (2 minutos)

Con los dos archivos en la carpeta `gis/`, abrí una terminal en esa carpeta y corré:

```
pip install geopandas pandas
python poblacion_estaciones.py
```

Genera `poblacion_por_estacion.csv` y `poblacion_por_departamento.csv`, y muestra en pantalla un bloque como este:

```
    "frac_influencia_tren": {
        "Junín": (0.036, 0.055, 0.075),
        ...
    },
```

Copiá ese bloque y reemplazá el que está dentro de `SUPUESTOS` en `proyeccion_tren_este.py`. Después corré otra vez ese archivo para regenerar los gráficos. El valor pesimista es la población a 800 m, el optimista a 1.000 m y el medio es el promedio de los dos.

## Paso 3, opción B: todo en QGIS (sin código)

1. **Cargar las estaciones:** menú *Capa → Añadir capa → Añadir capa de texto delimitado*. Elegí el CSV. En *Definición de geometría*, marcá *Coordenadas de punto*, con Campo X = `lon`, Campo Y = `lat` y SRC = `EPSG:4326`. Clic en *Añadir*.
2. **Cargar la población:** arrastrá `kontur_population_AR.gpkg` al mapa.
3. **Pasar a metros:** *Vectorial → Herramientas de gestión de datos → Reproyectar capa*. Hacelo con las dos capas y elegí SRC de destino `EPSG:32719` (UTM 19 Sur). Sin este paso, el buffer se mide en grados y no en metros.
4. **Centros de los hexágonos:** *Vectorial → Herramientas de geometría → Centroides*, sobre la capa de población reproyectada.
5. **Círculos de 800 m:** *Vectorial → Herramientas de geoproceso → Buffer*, sobre las estaciones reproyectadas. Usá Distancia = `800`. Si tildás *Disolver resultado*, la población cerca de dos estaciones vecinas no se cuenta dos veces.
   - Para el total por departamento, tildá *Disolver* y después usá *Vectorial → Herramientas de geoproceso → Disolver* con el campo `departamento`.
6. **Sumar personas:** *Vectorial → Herramientas de gestión de datos → Unir atributos por localización (resumen)*. Capa base: los círculos. Capa a unir: los centroides. Predicado: *contiene*. Campo a resumir: `population`. Resumen: *suma*. Esto agrega la columna `population_sum`.
7. **Repetir con 1.000 m:** volvé al paso 5 con Distancia = `1000`.
8. **Exportar:** clic derecho en la capa resultado → *Exportar → Guardar objetos como…*, formato CSV.
9. **Fracción:** dividí cada total por la población del departamento (Censo 2022: Junín 46.604, San Martín 139.792, Maipú 219.402 y Luján de Cuyo 175.056). Pasame los números y actualizo el modelo.

## Limitaciones de este paso

- Distancia en línea recta, no a pie por calle. A 800 m en línea recta suele haber 1.000 m o más de caminata real.
- Un hexágono cuenta entero si su centro cae adentro del círculo. Con hexágonos de 400 m, el error en el borde es chico.
- Kontur es una estimación satelital, no el censo. Los radios de INDEC son más precisos, pero cuesta más armarlos.
- No contempla gente que llega en bici, en colectivo o en auto hasta la estación. Ese efecto lo cubre el método 2.
