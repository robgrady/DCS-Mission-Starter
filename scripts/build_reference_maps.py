"""Offline build: python scripts/build_reference_maps.py SOURCE_DIRECTORY

Requires shapely 2, pyshp 3, numpy, Pillow, pyproj, vendored PyDCS.
Source files from naturalearthdata.com (1:10m shapefile ZIPs named below,
SR_HR.zip) and ourairports.com/data/runways.csv.
Both datasets are public domain. Only projected extracts are distributed.
"""
import csv
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import shapefile
from PIL import Image
from shapely import make_valid
from shapely.geometry import shape, box
from shapely.ops import transform

from missiongen.map_bounds import _frame
from missiongen.resolver import DATA_DIR, load_json, resolve_terrain

CHARTS = Path('frontend/assets/charts')


def parts(geometry):
    if geometry.is_empty:
        return
    if hasattr(geometry, 'geoms'):
        for g in geometry.geoms:
            yield from parts(g)
    else:
        yield geometry


def lines(geometry):
    for g in parts(geometry):
        if g.geom_type == 'Polygon':
            if g.area < 500000:
                continue
            yield g.exterior
            yield from (r for r in g.interiors if r.length > 5000)
        elif g.geom_type == 'LineString' and g.length > 1200:
            yield g


def points(path):
    return [[round(x), round(y)] for x,y in path.coords]


def reference_strips(airport, runways, project):
    """Conservative endpoint match. Never move a stand to match real geography."""
    ll = airport.position.latlng()
    pairs = {frozenset((r.main.name.lstrip('0'), r.opposite.name.lstrip('0'))) for r in airport.runways}
    for ident, lo, hi, lat, lon, lat2, lon2, width in runways:
        if (abs(lat-ll.lat) > .08 or abs(lon-ll.lng) > .18
                or frozenset((lo.lstrip('0'), hi.lstrip('0'))) not in pairs):
            continue
        a, b = project.transform([lat, lat2], [lon, lon2])
        if math.hypot(sum(a)/2-airport.position.x, sum(b)/2-airport.position.y) > 1650:
            continue
        if not 450 < math.hypot(a[0]-a[1], b[0]-b[1]) < 6500:
            continue
        yield dict(ident=ident, width=width, ends=[
            dict(name=name, x=round(y,1), y=round(-x,1)) for name,x,y in zip((lo,hi),a,b)])


def main(source):
    CHARTS.mkdir(parents=True, exist_ok=True)
    refs = {}
    runways = []
    with (source/'runways.csv').open(encoding='utf8') as file:
        for r in csv.DictReader(file):
            try:
                if r['closed']=='0':
                    runways.append((r['airport_ident'], r['le_ident'], r['he_ident'],
                        *[float(r[end+'_'+axis+'_deg']) for end in ('le','he') for axis in ('latitude','longitude')],
                        round(float(r['width_ft'])*.3048) if r['width_ft'] else None))
            except ValueError:
                continue
    readers = {k:shapefile.Reader(str(source/f'ne_10m_{v}.zip')) for k,v in
               dict(land='land', lakes='lakes', rivers='rivers_lake_centerlines', cities='populated_places_simple').items()}
    land = [make_valid(shape(s.__geo_interface__)) for s in readers['land'].iterShapes()]
    with zipfile.ZipFile(source/'SR_HR.zip') as z:
        # SR_HR is a known 21,600 x 10,800 single-band geographic grid.
        Image.MAX_IMAGE_PIXELS = 21600 * 10800
        relief = np.asarray(Image.open(z.open('SR_HR.tif')).convert('L'))
    for key, cfg in load_json('maps').items():
        terrain = resolve_terrain(cfg['terrain_class'])()
        (bottom, top, left, right), project = _frame(key)
        if key=='marianas':
            top = 1000000  # Limit the projection to the island chain.
        bottom,top,left,right = bottom-145000,top+145000,left-145000,right+145000
        frame = box(bottom,left,top,right)
        size = 820
        w,h = round((right-left)/size), round((top-bottom)/size)
        xs,ys = np.meshgrid(np.linspace(left,right,w), np.linspace(top,bottom,h))
        lat,lon = project.transform(ys,xs,direction='INVERSE')
        south,north,west,east = lat.min()-.05, lat.max()+.05, lon.min()-.05, lon.max()+.05
        crop = box(west,south,east,north)
        rows,cols = relief.shape
        # Bilinear reprojection with samples at the centres of the source cells.
        r = np.clip((90-lat)*rows/180-.5, 0, rows-1.01)
        c = np.clip((lon+180)*cols/360-.5, 0, cols-1.01)
        i, j = r.astype(int), c.astype(int)
        dr, dc = r-i, c-j
        shade = ((1-dr)*((1-dc)*relief[i,j]+dc*relief[i,j+1])
                 + dr*((1-dc)*relief[i+1,j]+dc*relief[i+1,j+1]))
        Image.fromarray(shade.astype('uint8')).save(CHARTS/f'{key}.webp',quality=85)
        chart = dict(bounds=[bottom,top,left,right],cities=[])
        for c in readers['cities'].iterRecords():
            if south<c.latitude<north and west<c.longitude<east:
                x,y=project.transform(c.latitude,c.longitude)
                if bottom<x<top and left<y<right:
                    chart['cities'].append([round(x),round(y),c.name,c.pop_max])
        chart['cities'].sort(key=lambda c:-c[3])
        for name in ('land','lakes','rivers'):
            paths = chart[name] = []
            shapes = land if name=='land' else (make_valid(shape(s.__geo_interface__))
                        for s in readers[name].iterShapes(bbox=crop.bounds))
            def forward(lons,lats):
                return project.transform(lats,lons)
            for g in shapes:
                if g.intersects(crop):
                    local = transform(forward,g.intersection(crop))
                    if not local.is_valid:
                        local=make_valid(local)
                    paths.extend(points(r) for r in lines(local.intersection(frame).simplify(260)))
        refs[key]={}
        for a in terrain.airports.values():
            strips=list(reference_strips(a,runways,project))
            if strips:
                refs[key][a.id]=strips
                if any(name in a.name for name in ('Kutaisi','Nellis','Cairo West')):
                    print(a.name,strips)
        print(key,len(refs[key]),len(terrain.airports),len(chart['cities']), flush=True)
        (CHARTS/f'{key}.json').write_text(json.dumps(chart,separators=(',',':')))
    (DATA_DIR/'airfield_references.json').write_text(json.dumps(refs, indent=2)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
