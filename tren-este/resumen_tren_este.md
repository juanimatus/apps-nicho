# Tren de Cercanías del Este: escenarios de uso

**Esto no es un pronóstico.** El tren no funciona todavía y no hay ningún dato de uso propio. Son escenarios armados con supuestos explícitos, y todos se pueden cambiar en el bloque `SUPUESTOS` de `proyeccion_tren_este.py`.

## Qué es hoy el proyecto

- **Estado:** adjudicado en mayo de 2026 (infraestructura y operación por 15 años a CEOSA, trenes a CRRC). Las obras arrancaron formalmente el 1 de julio de 2026. La primera formación tiene que llegar a la estación San Martín **para pruebas** en junio de 2027. Ninguna fuente publica una fecha de servicio comercial.
- **Trazado:** 45 km, desde La Colonia (Junín) hasta la nueva estación Pueyrredón (Luján de Cuyo), pasando por Gutiérrez (Maipú), donde empalma con el Metrotranvía. Son 19 estaciones (8 + 8 + 3 por tramo), listadas en orden por [Diario UNO (27/07/2026)](https://www.diariouno.com.ar/sociedad/la-mendoza-rieles-asi-se-construyen-los-45-kilometros-del-nuevo-tren-cercanias-n1579047). Están cargadas en `gis/estaciones_tren_este.csv`, con coordenadas de OpenStreetMap (ver abajo).
- **Departamentos:** Junín, San Martín, Maipú y Luján de Cuyo. **Rivadavia, Santa Rosa y La Paz no están en el trazado** según las fuentes que leí, así que quedan afuera del modelo.
- **Trenes:** 3 formaciones diésel de 3 coches, con 506 lugares cada una (210 sentados).
- **Frecuencia, tiempos de viaje y demanda oficial estimada:** no aparecen en ninguna fuente.

## Cómo está armado el modelo

```
viajes por día hábil = población cerca de las estaciones
                     × tasa de uso del Metrotranvía por habitante cercano
                     × factor de uso relativo (tren vs. metro)
```

1. **Tasa del Metrotranvía:** 4.950 validaciones por día hábil (tu TP) divididas por la población que vive cerca de las paradas. Para eso tomé Capital, Godoy Cruz, Las Heras y Maipú (776.122 habitantes) y medí con mapas qué parte vive a 800 m o 1.000 m de alguna de las 25 paradas: entre el 19,8 % y el 25,2 % (antes suponía 18–35 %). Eso da entre 25 y 32 validaciones por cada 1.000 habitantes cercanos.
2. **Población cerca del tren (medida con mapas, 02/12/2026):** la parte de cada departamento que vive a 800 m (escenario bajo) o a 1.000 m (escenario alto) de alguna estación. Junín: 7,2 a 9,9 %. San Martín: 5,3 a 8,3 %. Maipú: 14,7 a 20,1 %. Luján: 4,2 a 5,9 %. Antes eran supuestos a ojo (Junín 15–35 %, San Martín 20–40 %, Maipú 10–20 %, Luján 5–12 %), bastante inflados en Junín y San Martín. Detalle en la sección "Población cerca de las estaciones".
3. **Factor relativo:** entre 0,4 y 1,1, con 0,7 en el escenario medio. Lo bajan la menor densidad y una frecuencia que seguramente va a ser menor. Lo suben los viajes largos hacia el Gran Mendoza.
4. **Fines de semana:** la misma proporción que tiene el Metrotranvía, 1.600 / 4.950, o sea 32 %.
5. **Rampa:** el primer mes arranca en el 40 % del régimen y lo alcanza en 36, 24 o 12 meses según el escenario.

## Resultados (en régimen)

| Escenario | Población cercana | Viajes por día hábil | Viajes por día de finde | Viajes por año |
|---|---|---|---|---|
| Bajo | 50.369 | 510 | 165 | ~146.000 |
| Medio | 60.571 | 1.202 | 388 | ~345.000 |
| Alto | 70.645 | 2.503 | 809 | ~720.000 |

Simulé 10.000 combinaciones de supuestos (Monte Carlo). En el 80 % de los casos el resultado queda entre **936 y 1.619 viajes por día hábil**, y la mediana es 1.251. (Con las fracciones supuestas de antes daba 1.291–2.494 y mediana 1.809: medir la población del tren y del metro bajó el método 1 cerca de un 33 %.) El rango simulado es más angosto que el que va de bajo a alto, porque que todos los supuestos salgan pesimistas (u optimistas) al mismo tiempo es poco probable.

**¿Alcanzan los trenes?** Supuse que el 12 % de los viajes del día caen en la hora pico y que el 60 % de ellos va en el sentido más cargado. Con eso, incluso el escenario alto pide unos 180 lugares por hora en ese sentido, que es menos de una formación llena (506). Según este modelo, la capacidad no sería el cuello de botella. Lo que manda es la frecuencia que pueda dar con solo 3 trenes en 45 km.

## Población cerca de las estaciones (GIS)

Script: `gis/poblacion_estaciones.py` (clase `CalculadorPoblacionEstaciones`). Salidas: `gis/poblacion_por_estacion.csv` y `gis/poblacion_por_departamento.csv`.

- **Estaciones:** 18 de las 19 están mapeadas en OpenStreetMap (extracto de HOTOSM del 07/10/2026, publicado en HDX). 12 son nodos nuevos del proyecto; 6 (La Colonia, Palmira, Barcala, Fray Luis Beltrán, Rodeo del Medio y Coquimbito) son la estación vieja del FC San Martín y se asume el mismo sitio. General Ortega no viene en ese extracto porque en OSM figura como estación en desuso (`disused:railway=station`, node/12311813739); la tomé de la API de OSM. En total: 12 nodos nuevos y 7 sitios de estación vieja, marcados en la columna `aproximada` del CSV.
- **Población:** Kontur Population Argentina 2023 (hexágonos de unos 400 m). Cada hexágono suma en proporción a la parte que cae dentro del círculo y se asigna al departamento donde está (límites de Kontur Boundaries, que salen de OSM). La estación de La Colonia, por ejemplo, queda en Junín pero su círculo toma gente de San Martín.
- **Por qué fracciones y no personas:** Kontur da menos gente que el Censo 2022 en estos departamentos (Maipú 188.271 contra 219.402, Luján 146.747 contra 175.056). Por eso la fracción se calcula contra el total de Kontur y se aplica al Censo.

| Departamento | A 800 m | A 1.000 m | Fracción 800 m | Fracción 1.000 m |
|---|---|---|---|---|
| Junín | 3.433 | 4.738 | 7,2 % | 9,9 % |
| San Martín | 7.133 | 11.077 | 5,3 % | 8,3 % |
| Maipú | 27.685 | 37.756 | 14,7 % | 20,1 % |
| Luján de Cuyo | 6.159 | 8.596 | 4,2 % | 5,9 % |

(Personas según Kontur, sin contar dos veces a quien vive cerca de dos estaciones.) Las estaciones con más gente alrededor son Maza, Gutiérrez y La Colonia (unas 6.000 a 800 m cada una). Las de menos son Manuel A. Sáez, Club FADEP y General Ortega (menos de 800).

**Metrotranvía, mismo método** (`gis/poblacion_metrotranvia.py`, paradas en `gis/paradas_metrotranvia.csv`): las 25 paradas de las rutas 100 y 101 de OpenStreetMap (Gutiérrez–Avellaneda). Viven 156.240 personas a 800 m y 199.413 a 1.000 m (Kontur), o sea el 19,8 % y el 25,2 % de Capital, Godoy Cruz, Las Heras y Maipú. El supuesto anterior (18–35 %) era razonable en el piso pero muy alto en el techo.

## Gráficos

- `t1_escenarios_dia_habil.png`: los 3 escenarios, el rango P10–P90 y el Metrotranvía como referencia.
- `t2_distribucion_simulada.png`: la distribución de las 10.000 simulaciones.
- `t3_sensibilidad_tornado.png`: qué supuesto mueve más el resultado. Con las dos poblaciones medidas, el que más pesa por lejos es el **factor relativo**; después vienen el área del metro y la de Maipú. Eso dice dónde conviene conseguir mejores datos.
- `t4_rampa_adopcion.png`: la curva de los primeros 4 años de servicio.

## Método 2: migración desde el colectivo y el auto

Script: `migracion_colectivos.py` (clase `AnalizadorMigracion`). Usa el mismo `dat-ab-usos-2026.csv` del TP.

```
viajes en tren = viajes de las líneas del Este al Gran Mendoza × % cerca de estaciones × % que se pasa al tren
               + personas en auto por la Ruta 7 × % que deja el auto por el tren
```

**Colectivo.** Nueva Generación y Dicetours suman 37.319 validaciones por día hábil (promedio de mayo a octubre de 2026). Recién aparecen en SUBE desde el 29/04/2026, así que el CSV de 2025 no las tiene. Las líneas que según Juani van al Gran Mendoza (720 L, 707 B, 712 C, 760, 758, 762 y 768) suman **19.774** de esas validaciones. Supuse que entre el 40 y el 80 % de esos pasajeros sube y baja cerca de una estación, y que entre el 10 y el 35 % se pasaría al tren.

**Auto.** La Ruta 7 tiene unos 35.000 vehículos por día en el tramo de Maipú (Los Andes y El Sol, 28/10/2025; no informan el año del aforo). Supuse que entre el 70 y el 80 % son autos particulares, que entre el 20 y el 40 % son viajes recurrentes que el tren podría cubrir, que van entre 1,2 y 1,4 personas por auto y que entre el 1 y el 6 % dejaría el auto. Es un aporte chico porque el tren tiene desventajas frente al auto: no llega al centro (termina en Gutiérrez o Luján y hay que transbordar al Metrotranvía) y va a tener frecuencias bajas con solo 3 formaciones. Para que le compita en serio al auto haría falta algo más, como estacionamiento en las estaciones o un viaje más rápido que la ruta en hora pico.

| Escenario | Desde el colectivo | Desde el auto | Total por día hábil |
|---|---|---|---|
| Bajo | 791 | 59 | 850 |
| Medio | 2.373 | 307 | 2.680 |
| Alto | 5.537 | 941 | 6.478 |

En las simulaciones, el rango P10–P90 va de 2.087 a 3.791.

**Comparación** (`m2_comparacion_metodos.png`): el método 2 da bastante más que el método 1 (2.680 contra 1.202 en el escenario medio) y, desde que la población se mide con mapas, los rangos P10–P90 ya no se solapan (936–1.619 contra 2.087–3.791). Es esperable que el método 2 dé más, porque parte de gente que ya hace ese viaje, pero una brecha así dice que alguno de los dos tiene un supuesto flojo: en el método 1, el factor relativo (el único supuesto grande que le queda); en el método 2, la tasa de migración. Lo honesto es mostrar el rango completo, de unos 1.200 a 2.700 viajes por día hábil en los escenarios medios. **Capacidad:** con el escenario alto (6.478), la hora pico en el sentido más cargado llega a unos 466 pasajeros, cerca de los 506 lugares de una formación. Si el uso alcanza ese nivel, la frecuencia pasa a ser un problema real.

**Ojo:** este método subestima el tramo Maipú–Luján, porque esa zona la cubren otras empresas que no entran en el cálculo.

## Limitaciones (para poner en el TP)

- Se toma un medio de transporte (el tranvía urbano) como analogía de otro distinto (un tren suburbano). Es la debilidad principal del modelo.
- Las validaciones SUBE cuentan viajes, no personas, y pueden incluir transbordos.
- La población cerca del tren y del metro ya está medida, pero con Kontur (estimación 2023 en hexágonos, no radios censales).
- El cálculo del metro incluye unos 7.000 a 9.000 vecinos de Guaymallén que viven cerca de paradas, aunque Guaymallén no esté entre los 4 departamentos de referencia.
- Ahora el supuesto que más pesa, por lejos, es el **factor relativo** (tren vs. metro). Es el próximo dato a mejorar.
- No contempla tarifa, frecuencia real, integración con colectivos ni la competencia de la Ruta 7. Tampoco el crecimiento de la población después de 2022.
- La tasa del metro mezcla meses antes y después del escalón de julio, y noviembre es un dato preliminar.

## Fuentes

- Censo 2022, resultados definitivos INDEC: [citypopulation.de](https://www.citypopulation.de/en/argentina/admin/50__mendoza/) · [Los Andes, 21/11/2023](https://www.losandes.com.ar/sociedad/el-indec-publico-los-datos-definitivos-del-censo-2022-cuantos-habitantes-tiene-mendoza-y-cual-es-el-departamento-mas-poblado)
- Proyecto: [enelSubte, 05/05/2026](https://enelsubte.com/noticias/mendoza-adjudico-el-proyecto-del-tren-de-cercanias/) · [ADN País, 01/07/2026](https://adnpais.com/mendoza/99318-El-Gobierno-de-Mendoza-inicia-las-obras-del-Tren-de-Cercanias-del-Este-conectara-cuatro-departamentos-y-sumara-12-kilometros-a-su-recorrido-original) · [InfoMendoza, 03/07/2026](https://infomendoza.info/nota-principal/con-una-inversion-que-supera-219-mil-millones-el-tren-de-cercanias-del-este-esta-cada-vez-mas-cerca) · [Railway Gazette, 07/09/2026](https://www.railwaygazette.com/suburban-commuter-rail/2026/09/07/mendoza-suburban-rail-construction-starts-as-rolling-stock-contract-signed/) · [Los Andes, 09/09/2026](https://www.losandes.com.ar/politica/tren-cercanias-el-gobierno-oficializo-cambios-las-vias-y-nuevas-obras-avanzar-el-proyecto-n6005485)
- Tránsito Ruta 7: [Los Andes, 28/10/2025](https://www.losandes.com.ar/politica/anunciaron-la-licitacion-la-megaobra-el-acceso-este-que-tramos-abarca-y-que-plazos-ejecucion-tiene-n5968039) · [El Sol, 28/10/2025](https://www.elsol.com.ar/mendoza/como-sera-la-megaobra-sobre-la-ruta-7-que-transformara-el-transito-en-el-gran-mendoza/)
- Población y estaciones: [Kontur Population Argentina](https://data.humdata.org/dataset/kontur-population-argentina) · [Kontur Boundaries Argentina](https://data.humdata.org/dataset/kontur-boundaries-argentina) · [HOTOSM Argentina Railways (OpenStreetMap, ODbL)](https://data.humdata.org/dataset/hotosm_arg_railways) · [Metrotranvía en OpenStreetMap](https://www.openstreetmap.org/relation/2119332)
- Metrotranvía: SUBE, datos.gob.ar (`dat-ab-usos-2026.csv`), procesado en tu TP.
