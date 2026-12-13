# City-wide building table: footprints (Overture), evidence-only classification, heights with provenance.
import json, pickle, zlib, collections, numpy as np, pyarrow.parquet as pq, shapely
from shapely.geometry import Polygon, Point, shape
from shapely.strtree import STRtree
from pyproj import Transformer
LON0,LAT0=70.065,22.468
T=Transformer.from_crs('EPSG:4326',f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m',always_xy=True)
def P(g): return shapely.transform(g, lambda c: np.c_[T.transform(c[:,0],c[:,1])])
def rnd(s,salt=''): return (zlib.crc32((s+salt).encode())%100000)/100000
W,S,E,N=70.00,22.42,70.12,22.52
# --- OSM building tags
osm=[]
for e in json.load(open('osm_bld.json'))['elements']:
    if e['type']!='way' or 'geometry' not in e: continue
    c=[(q['lon'],q['lat']) for q in e['geometry']]
    if len(c)<4: continue
    g=Polygon(c); g=g if g.is_valid else g.buffer(0)
    if g.area>0: osm.append((P(g),e['tags'],e['id']))
otree=STRtree([o[0] for o in osm])
# --- places
places=[]
for r in pq.read_table('places.parquet').to_pylist():
    n=(r['names'] or {}).get('primary'); tx=r['taxonomy'] or {}
    hier=tx.get('hierarchy') or []; prim=tx.get('primary') or r['basic_category'] or ''
    if (r['confidence'] or 0)<0.5: continue
    places.append((P(shapely.from_wkb(r['geometry'])),n or '',prim,hier))
ptree=STRtree([p[0] for p in places])
# --- land use
lus=[]
for r in pq.read_table('landuse.parquet').to_pylist():
    g=shapely.from_wkb(r['geometry'])
    if g.geom_type in('Polygon','MultiPolygon'): lus.append((P(g),r['subtype'],r['class']))
ltree=STRtree([l[0] for l in lus])
# --- GHSL average net building height, 2018, ~92 m cells
gh=np.load('ghsl_anbh.npy'); gt=eval(open('ghsl_t.txt').read())
def ghsl(lon,lat):
    c=int((lon-gt[2])/gt[0]); r=int((lat-gt[5])/gt[4])
    if 0<=r<gh.shape[0] and 0<=c<gh.shape[1]: return float(gh[r,c])
    return 0.0
INV=Transformer.from_crs(f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m','EPSG:4326',always_xy=True)
def cls_osm(t):
    b=t.get('building',''); a=t.get('amenity','')
    if b in('temple','mosque','church','shrine') or a=='place_of_worship' or t.get('religion'): return 'Religious','osm'
    if b in('school','university','college','kindergarten') or a in('school','college','university'): return 'Public','osm'
    if b in('hospital','clinic') or a in('hospital','clinic'): return 'Public','osm'
    if b in('government','public','civic','fire_station','train_station') or a in('townhall','police','courthouse','fire_station'): return 'Public','osm'
    if b in('industrial','warehouse','factory','hangar','manufacture'): return 'Industrial','osm'
    if b in('commercial','retail','office','shop','supermarket','hotel') or t.get('shop'): return 'Commercial','osm'
    if t.get('historic'): return 'Historical','osm'
    if b in('house','residential','apartments','detached','terrace','bungalow','dormitory'): return 'Residential','osm'
    return None,None
def cls_place(prim,hier):
    s=' '.join([prim]+hier)
    if 'worship' in s or 'religious' in s or 'temple' in s or 'mosque' in s or 'church' in s or 'gurudwara' in s: return 'Religious'
    if 'military' in s: return None
    if any(k in s for k in ['education','school','college','university','learning','library']): return 'Public'
    if any(k in s for k in ['health_care','hospital','clinic']) and 'store' not in s: return 'Public'
    if 'community_and_government' in s or 'government' in s: return 'Public'
    if prim in('historic_site','monument','landmark_and_historical_building','museum','fort','palace'): return 'Historical'
    if 'manufactur' in s or 'industrial' in s or 'factory' in s: return 'Industrial'
    return 'Commercial'
USE={'Religious':'religious','Public':'public','Industrial':'industrial','Commercial':'commercial','Historical':'historic','Residential':'residential'}
oldcity=P(Polygon([(70.0712,22.4585),(70.0855,22.4585),(70.0855,22.4745),(70.0712,22.4745)]))  # walled-city area east of Lakhota (approx, used only for facade style)
# landmark areas handled by hand-built models: exclude procedural buildings there
LM=[P(Point(70.06957,22.46471)).buffer(34),   # Lakhota Palace
    P(Point(70.07051,22.46945)).buffer(52),   # Town Hall island
    P(Point(70.05773,22.47067)).buffer(30)]   # Saat Rasta circle island
LMu=shapely.unary_union(LM)
out=[]; skipped=0
for r in pq.read_table('bld.parquet').to_pylist():
    g0=shapely.from_wkb(r['geometry']); c0=g0.centroid
    if not(W<c0.x<E and S<c0.y<N): continue
    g=P(g0)
    for p in (g.geoms if g.geom_type=='MultiPolygon' else [g]):
        if p.geom_type!='Polygon' or p.area<12: continue
        p=shapely.Polygon(p.exterior).simplify(0.3)
        if not p.is_valid: p=p.buffer(0)
        if p.geom_type!='Polygon' or p.area<12: continue
        if LMu.intersects(p.centroid): skipped+=1; continue
        rid=r['id']; src=(r['sources'] or [{}])[0].get('dataset','') or ''
        tags={}
        for i in otree.query(p):
            og,ot,oid=osm[i]
            if p.intersection(og).area>0.5*min(p.area,og.area): tags=ot; break
        name=tags.get('name:en') or tags.get('name') or ''
        typ,csrc=cls_osm(tags) if tags else (None,None)
        if not typ and r['class']:
            typ,csrc=cls_osm({'building':r['class']}); csrc='overture' if typ else None
        inside=[places[i] for i in ptree.query(p) if p.contains(places[i][0])]
        shops=False
        if inside:
            pc=[cls_place(q[2],q[3]) for q in inside]
            if not name: name=next((q[1] for q in inside if q[1]),'')
            shops=any(c=='Commercial' for c in pc)
            if not typ:
                cnt=collections.Counter(c for c in pc if c)
                if cnt: typ=cnt.most_common(1)[0][0]; csrc='place'
        if not typ:
            for i in ltree.query(p.centroid):
                lg,st,lc=lus[i]
                if lg.contains(p.centroid):
                    if st=='residential': typ,csrc='Residential','landuse'
                    elif lc in('industrial','works'): typ,csrc='Industrial','landuse'
                    elif lc in('commercial','retail'): typ,csrc='Commercial','landuse'
                    elif st=='military': typ,csrc='Public','landuse'
                    break
        conf={'osm':'high','overture':'high','place':'medium','landuse':'low'}.get(csrc,'none')
        if not typ: typ='Unclassified'; csrc='none'
        # heights
        fl=None; h=None; hs=None
        lv=tags.get('building:levels')
        try: fl=int(float(lv)) if lv else None
        except: fl=None
        if tags.get('height'):
            try: h=float(str(tags['height']).split()[0]); hs='OSM height'
            except: pass
        if fl and not hs: hs='OSM floors'
        if not fl and r['num_floors']: fl=int(r['num_floors']); hs=hs or 'Overture floors'
        lon,lat=INV.transform(p.centroid.x,p.centroid.y)
        gav=ghsl(lon,lat)
        out.append(dict(poly=p,id=rid,src=src,name=name,type=typ,csrc=csrc,conf=conf,shops=shops,floors=fl,h=h,hs=hs,ghsl=gav,
                        old=oldcity.contains(p.centroid),u=rnd(rid)))
pickle.dump(out,open('out/raw.pkl','wb'))
print(len(out),'skipped landmark',skipped)
print(collections.Counter(o['type'] for o in out))
print(collections.Counter(o['csrc'] for o in out))
v=[o for o in out if o['floors'] or o['h']]
print('verified',len(v))
for o in v[:60]:
    hh=o['h'] or o['floors']*3.2
    print(round(hh,1),o['floors'],round(o['ghsl'],1),o['type'],o['name'][:25],round(o['poly'].area))
