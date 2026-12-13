import json, pickle, zlib, numpy as np, pyarrow.parquet as pq, shapely
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
from pyproj import Transformer
LON0,LAT0=70.065,22.468
T=Transformer.from_crs('EPSG:4326',f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m',always_xy=True)
def P(g): return shapely.transform(g, lambda c: np.c_[T.transform(c[:,0],c[:,1])])
def rnd(s): return (zlib.crc32(s.encode())%10000)/10000
# OSM buildings
osm=[]
for e in json.load(open('osm_bld.json'))['elements']:
    if e['type']!='way' or 'geometry' not in e: continue
    c=[(q['lon'],q['lat']) for q in e['geometry']]
    if len(c)<4: continue
    g=Polygon(c)
    if not g.is_valid: g=g.buffer(0)
    osm.append((P(g),e['tags']))
otree=STRtree([o[0] for o in osm])
places=[]
for r in pq.read_table('places.parquet').to_pylist():
    pt=shapely.from_wkb(r['geometry']); n=(r['names'] or {}).get('primary')
    if n: places.append((P(pt),n,r['basic_category'] or ''))
ptree=STRtree([p[0] for p in places])
def cat_from_place(c):
    c=c or ''
    if any(k in c for k in ['worship','temple','mosque','church','gurdwara','jain','religious']): return 'Religious'
    if any(k in c for k in ['school','college','university','education','library']): return 'Education'
    if any(k in c for k in ['hospital','clinic','doctor','medical','pharmacy','health','dentist']): return 'Health'
    if any(k in c for k in ['government','police','post_office','court','office_of','civic','fire']): return 'Government'
    if any(k in c for k in ['hotel','resort','lodging','guest']): return 'Hotel'
    if any(k in c for k in ['historic','monument','museum','landmark']): return 'Heritage'
    return 'Commercial'
def cat_from_osm(t):
    b=t.get('building',''); a=t.get('amenity','')
    if b in('temple','mosque','church') or a=='place_of_worship' or t.get('religion'): return 'Religious'
    if b in('school','university','college') or a in('school','college','university'): return 'Education'
    if b=='hospital' or a in('hospital','clinic'): return 'Health'
    if b in('government','public','civic') or a in('townhall','police','courthouse'): return 'Government'
    if b in('commercial','retail','office','shop') or t.get('shop'): return 'Commercial'
    if b=='hotel': return 'Hotel'
    if t.get('historic'): return 'Heritage'
    if b in('house','residential','apartments','detached'): return 'Residential'
    return None
oldcity=P(Polygon([(70.0712,22.456),(70.09,22.456),(70.09,22.482),(70.0712,22.482)]))
out=[]
for r in pq.read_table('bld.parquet').to_pylist():
    g=P(shapely.from_wkb(r['geometry']))
    for p in (g.geoms if g.geom_type=='MultiPolygon' else [g]):
        if p.geom_type!='Polygon' or p.area<10: continue
        p=p.simplify(0.35)
        if not p.is_valid: p=p.buffer(0)
        if p.geom_type!='Polygon' or p.area<10: continue
        name=None; typ=None; tags={}; src=(r['sources'] or [{}])[0].get('dataset','')
        for i in otree.query(p):
            og,ot=osm[i]
            if og.is_valid and p.intersection(og).area>0.5*min(p.area,og.area): tags=ot; break
        name=tags.get('name:en') or tags.get('name')
        typ=cat_from_osm(tags) if tags else None
        cands=[places[i] for i in ptree.query(p) if p.contains(places[i][0])]
        if cands:
            if not name: name=cands[0][1]
            if not typ: typ=cat_from_place(cands[0][2])
        if not typ: typ='Residential' if p.area<350 else 'Commercial' if p.area<3000 else 'Other'
        lv=tags.get('building:levels'); h=None; fl=None
        try: fl=int(float(lv)) if lv else None
        except: fl=None
        if not fl and r['num_floors']: fl=int(r['num_floors'])
        if tags.get('height'):
            try: h=float(tags['height'].split()[0])
            except: pass
        rid=r['id']; u=rnd(rid); ver=bool(fl or tags.get('height'))
        if not fl:
            inold=oldcity.contains(p.centroid)
            A=p.area
            base=[1,2,2,2,3,3,3,4] if not inold else [2,2,3,3,3,4,4,5]
            fl=base[int(u*len(base))]
            if A>600: fl=max(fl,3)
            if A>2500: fl=max(fl,4)
            if typ=='Religious': fl=min(fl,2)
        if not h: h=fl*3.2+0.6+u*1.2
        out.append(dict(poly=p,h=round(h,1),floors=fl,type=typ,name=name or '',src=src,id=rid,verified=ver))
pickle.dump(out,open('out/buildings.pkl','wb'))
import collections
print(len(out),collections.Counter(o['type'] for o in out),sum(1 for o in out if o['name']))
