"""Ubica las 19 estaciones del Tren del Este con OpenStreetMap y completa estaciones_tren_este.csv.

Uso: python ubicar_estaciones.py CARPETA_DATOS salida.csv
CARPETA_DATOS tiene osm/railways.geojson y osm/places.parquet (HOTOSM Argentina, HDX) y kontur/bnd.gpkg (Kontur Boundaries AR, HDX).
General Ortega se toma de la API de OSM (estación en desuso, no viene en el extracto).
"""
import sys, geopandas as gpd, pandas as pd
from shapely.ops import nearest_points
D = sys.argv[1]
est = pd.read_csv('estaciones_tren_este.csv')
r = gpd.read_file(f'{D}/osm/railways.geojson', bbox=(-69.0,-33.2,-68.3,-32.9))
st = r[(r.railway=='station')]
# corredor Coquimbito–Rodeo del Medio (se excluye el ramal que sube a Guaymallén)
lines = r[r.id.isin(['way/1183788512','way/123256297','way/675416488'])].to_crs('EPSG:32719')
pl = gpd.read_parquet(f'{D}/osm/places.parquet').set_geometry('geom')
bnd = gpd.read_file(f'{D}/kontur/bnd.gpkg', bbox=(-69.0,-33.3,-68.3,-32.85))
deps = bnd[bnd.admin_level==5][['name','geometry']].copy()
deps['name'] = deps['name'].str.replace('Departamento ','')
alias = {'Manuel A. Sáez':'Manuel Antonio Sáez','Club FADEP':'1085 - FADEP',
         'Libertador General San Martín (La Colonia)':'Libertador General San Martín'}
# Estaciones que el extracto de HOTOSM no trae porque en OSM están como "disused:railway=station".
# Verificado en la API de OpenStreetMap el 02/12/2026.
FUERA_DEL_EXTRACTO = {
    'General Ortega': ('node/12311813739', -32.9828207, -68.7214244),
}
rows=[]
for _,e in est.iterrows():
    # de la nota original solo se conserva la combinación con el Metrotranvía (el resto lo regenera este script)
    base = 'Combina con Metrotranvía' if 'Metrotranvía' in str(e.nota) else ''
    nm = alias.get(e.estacion, e.estacion)
    m = st[st.name==nm]
    if nm in FUERA_DEL_EXTRACTO:
        oid, la, lo = FUERA_DEL_EXTRACTO[nm]
        p = gpd.GeoSeries.from_xy([lo],[la],crs=4326).to_crs('EPSG:32719').iloc[0]
        fuente=f'OSM {oid}'; aprox='sitio previo'
        nota='Estación en desuso del FC San Martín en OSM (disused:railway=station); se asume el mismo sitio'
    elif len(m):
        p = m.to_crs('EPSG:32719').geometry.union_all().centroid
        ids = ';'.join(m.id); fuente=f'OSM {ids}'
        nuevo = any(i.startswith('node/13806') for i in m.id)
        aprox = 'no' if nuevo else 'sitio previo'
        nota = '' if nuevo else 'Estación del FC San Martín ya mapeada en OSM antes del proyecto; se asume el mismo sitio'
    else:
        q = pl[pl.name==nm]
        q = q.to_crs('EPSG:32719')
        pp = q.geometry.iloc[0]
        p = nearest_points(lines.geometry.union_all(), pp)[0]
        fuente=f'OSM {q.id.iloc[0]} (localidad) proyectada sobre la vía del corredor'; aprox='sí'
        nota=f'Sin estación en OSM: se proyectó el centro de la localidad sobre la vía ({pp.distance(p):.0f} m). Ubicación real sin publicar'
    g = gpd.GeoSeries([p], crs='EPSG:32719').to_crs(4326).iloc[0]
    dep = deps[deps.contains(g)]['name']
    rows.append(dict(orden=e.orden, estacion=e.estacion, tramo=e.tramo,
        departamento=dep.iloc[0] if len(dep) else '', lat=round(g.y,5), lon=round(g.x,5),
        aproximada=aprox, fuente_coord=fuente, nota=' | '.join(x for x in (base, nota) if x)))
out = pd.DataFrame(rows)
print(out.to_string())
out.to_csv(sys.argv[2], index=False)
