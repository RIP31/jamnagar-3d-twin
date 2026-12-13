# Landmark corrections from imagery and OSM checks (Dec 2026):
#  - infra: rebuild flyovers from OSM bridges WITHOUT the Saat Rasta ring (imagery shows a ground-level circle)
#  - Town Hall: footprint traced from Esri imagery replaces the placeholder octagon and grass disc
#  - Lakhota: east jetty with round platform, west island and south islet traced from imagery
import sys, json, math, heapq, collections, numpy as np, shapely, mapbox_earcut as earcut
sys.path.insert(0,'/tmp/work'); from glbw import GLB
from shapely.geometry import Polygon, Point, LineString
from pyproj import Transformer
LON0,LAT0=70.065,22.468; REPO='/home/user/repo-twin'
T=Transformer.from_crs('EPSG:4326',f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m',always_xy=True)
INV=Transformer.from_crs(f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m','EPSG:4326',always_xy=True)
TM=json.load(open(REPO+'/data/terrain_meta.json')); TG=np.fromfile(REPO+'/data/terrain.bin','<f4').reshape(TM['height'],TM['width'])
def terr(lon,lat):
    fx=(np.asarray(lon)-TM['west'])/TM['dx']-0.5; fy=(np.asarray(lat)-TM['north'])/TM['dy']-0.5
    fx=np.clip(fx,0,TM['width']-1.001); fy=np.clip(fy,0,TM['height']-1.001)
    x0=np.floor(fx).astype(int); y0=np.floor(fy).astype(int); tx=fx-x0; ty=fy-y0
    return TG[y0,x0]*(1-tx)*(1-ty)+TG[y0,x0+1]*tx*(1-ty)+TG[y0+1,x0]*(1-tx)*ty+TG[y0+1,x0+1]*tx*ty
def th_enu(x,y): lon,lat=INV.transform(x,y); return terr(lon,lat)
def tri_flat(tris):
    tris=np.asarray(tris,np.float64).reshape(-1,3,3); n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]); l=np.linalg.norm(n,axis=1,keepdims=True); l[l==0]=1; n/=l
    return tris.reshape(-1,3),np.repeat(n,3,axis=0)
def to_gltf(p): p=np.asarray(p); return np.c_[p[:,0],p[:,2],-p[:,1]]
def ring_ccw(c):
    c=np.asarray(c)[:-1]; a=np.sum(c[:,0]*np.roll(c[:,1],-1)-np.roll(c[:,0],-1)*c[:,1]); return c if a>0 else c[::-1]
def prism(poly,z0,z1,roof=True):
    tris=[]; rings=[ring_ccw(poly.exterior.coords)]+[ring_ccw(i.coords)[::-1] for i in poly.interiors]
    for r in rings:
        n=len(r)
        for i in range(n):
            a=r[i]; b=r[(i+1)%n]
            tris+=[[(a[0],a[1],z0),(b[0],b[1],z0),(b[0],b[1],z1)],[(a[0],a[1],z0),(b[0],b[1],z1),(a[0],a[1],z1)]]
    if roof:
        verts=np.vstack(rings); rl=np.cumsum([len(r) for r in rings]).astype(np.uint32)
        for t in earcut.triangulate_float64(verts,rl).reshape(-1,3): tris.append([(verts[k][0],verts[k][1],z1) for k in t])
    return tris
def save(parts,fn):
    g=GLB()
    for tris,col,nm,dbl in parts:
        if tris: pos,nrm=tri_flat(tris); g.mesh(to_gltf(pos),to_gltf(nrm),np.arange(len(pos)),g.material(col,0.92,double=dbl,name=nm))
    g.save(fn)
lakes=json.load(open(REPO+'/data/lakes.geojson'))['features']; LAKE_LEVEL=max(f['properties']['level'] for f in lakes)
# ---------- infra without the Saat Rasta ring ----------
roads=json.load(open('/tmp/work/osm_roads.json'))['elements']
nodeuse=collections.defaultdict(set); bridges=[]
DROP={224941995}   # M.P. Shah Circle (Saat Rasta) tagged bridge=yes in OSM; Esri and Google Earth imagery show a ground-level circle
for e in roads:
    if 'geometry' not in e: continue
    isb=e['tags'].get('bridge') not in (None,'no') and e['id'] not in DROP
    for nid in e['nodes']: nodeuse[nid].add(isb)
    if isb: bridges.append(e)
coord={}; adj=collections.defaultdict(list)
for e in bridges:
    for nid,q in zip(e['nodes'],e['geometry']): coord[nid]=np.array(T.transform(q['lon'],q['lat']))
    for a,b in zip(e['nodes'][:-1],e['nodes'][1:]):
        d=np.linalg.norm(coord[a]-coord[b]); adj[a].append((b,d)); adj[b].append((a,d))
dist={}; pq=[]
for nid in coord:
    if False in nodeuse[nid] or len(adj[nid])==1: dist[nid]=0; heapq.heappush(pq,(0,nid))
while pq:
    d,n=heapq.heappop(pq)
    if d>dist.get(n,1e18): continue
    for m_,w in adj[n]:
        if d+w<dist.get(m_,1e18): dist[m_]=d+w; heapq.heappush(pq,(d+w,m_))
deck=[];side=[];pier=[]
def boxt(cx,cy,s,z0,z1): return prism(Polygon([(cx-s,cy-s),(cx+s,cy-s),(cx+s,cy+s),(cx-s,cy+s)]),z0,z1)
for e in bridges:
    t=e['tags']; path=t.get('highway','') in('footway','path','pedestrian','steps','cycleway')
    w=3.5 if path else (8.5 if t.get('oneway')=='yes' else 13)
    pts=np.array([coord[n] for n in e['nodes']]); gnd=th_enu(pts[:,0],pts[:,1])
    rel=np.array([1.6 if path else min(7.5,1.2+0.06*dist.get(n,0)) for n in e['nodes']]); hs=gnd+rel
    if path: hs=np.maximum(hs,LAKE_LEVEL+1.0)
    seg=np.diff(pts,axis=0); L=np.linalg.norm(seg,axis=1); L[L==0]=1; dirs=seg/L[:,None]; nr=np.c_[-dirs[:,1],dirs[:,0]]
    vn=np.vstack([nr[:1],(nr[:-1]+nr[1:]),nr[-1:]]); vn/=np.maximum(np.linalg.norm(vn,axis=1,keepdims=True),1e-9)
    le=pts+vn*w/2; ri=pts-vn*w/2; thk=0.9 if path else 1.3
    for k in range(len(pts)-1):
        a,b=k,k+1
        deck+=[[(*ri[a],hs[a]),(*ri[b],hs[b]),(*le[b],hs[b])],[(*ri[a],hs[a]),(*le[b],hs[b]),(*le[a],hs[a])]]
        for S_ in (ri,le):
            side+=[[(*S_[a],hs[a]-thk),(*S_[b],hs[b]-thk),(*S_[b],hs[b]+0.9)],[(*S_[a],hs[a]-thk),(*S_[b],hs[b]+0.9),(*S_[a],hs[a]+0.9)]]
        side+=[[(*le[a],hs[a]-thk),(*le[b],hs[b]-thk),(*ri[b],hs[b]-thk)],[(*le[a],hs[a]-thk),(*ri[b],hs[b]-thk),(*ri[a],hs[a]-thk)]]
        n=int(L[k]//28)
        for s in range(n+1):
            f=(s+0.5)/(n+1); c=pts[a]+(pts[b]-pts[a])*f; z=hs[a]+(hs[b]-hs[a])*f; gz=float(th_enu(c[0],c[1]))
            if z-gz>3.5: pier+=boxt(c[0],c[1],0.9,gz-1,z-thk)
save([(deck,(0.36,0.36,0.37,1),'asphalt',True),(side,(0.78,0.76,0.72,1),'concrete',True),(pier,(0.70,0.68,0.64,1),'pier',True)],REPO+'/tiles/infra.glb')
print('bridges',len(bridges))
# ---------- Town Hall from imagery ----------
# traced on a top-down Esri capture centred 70.07051,22.46945 (0.351 m/pixel, calibrated on the OSM ring road radius)
cx,cy=T.transform(70.07051,22.46945); mpp=0.351
px=[(348.3,273.3),(406.7,303.3),(420.0,341.7),(343.3,391.7),(310.0,351.7)]
TH=Polygon([(cx+(u-400)*mpp,cy-(v-300)*mpp) for u,v in px])
g0=float(np.min(th_enu(*np.array(TH.exterior.coords).T)))
H_EST=12.0  # NOT measured: no reliable height source yet
parts=[(prism(TH,g0-1.0,g0+H_EST),(0.93,0.89,0.80,1),'hall_walls_estimated_height',False)]
# low ridge roof along the long axis (form not verified; kept shallow)
inner=TH.buffer(-0.6)
parts.append((prism(inner,g0+H_EST,g0+H_EST+0.8),(0.80,0.76,0.68,1),'roof',False))
save(parts,REPO+'/tiles/lm_townhall_traced.glb')
json.dump({'townhall_footprint_lonlat':[list(INV.transform(x,y)) for x,y in TH.exterior.coords],'area_m2':round(TH.area),'height_m':H_EST,'height_note':'estimated, not measured'},open(REPO+'/pipeline/refs_townhall.json','w'),indent=1)
print('town hall area',round(TH.area),'m2 ground',round(g0,1))
# ---------- Lakhota extras from imagery ----------
# top-down Esri capture centred 70.0696,22.4648 at 330 m altitude: 0.455 m/pixel (checked: palace centre lands on the OSM fort centroid within 1 m)
lx,ly=T.transform(70.0696,22.4648); mp=0.455
def P_(pts): return Polygon([(lx+(u-400)*mp,ly-(v-300)*mp) for u,v in pts])
WL=LAKE_LEVEL
west=P_([(60,240),(85,205),(120,185),(160,190),(172,215),(160,260),(140,290),(100,310),(65,305),(50,280)])
south=P_([(345,485),(375,475),(405,478),(395,492),(360,495)])
pal=Point(lx+(392-400)*mp,ly-(323-300)*mp)
plat=Point(lx+(625-400)*mp,ly-(320-300)*mp).buffer(11.0,32)
jet=LineString([(pal.x+30.0,pal.y+0.6),(plat.centroid.x-11.0,plat.centroid.y)]).buffer(1.8,cap_style=2)
deck=WL+1.6
isl=[]; plt=[]; edge=[]; piers=[]
for poly in (west,south): isl+=prism(poly,WL-2.0,WL+0.9)
plt+=prism(plat,deck-0.6,deck); plt+=prism(jet,deck-0.5,deck)
ring=plat.difference(plat.buffer(-0.35)); edge+=prism(ring,deck,deck+0.9,roof=True)
for side in (1,-1):
    rail=jet.exterior  # simple parapet along the jetty
for k in range(0,int(jet.length/2/6)):
    pass
L=LineString([(pal.x+30.0,pal.y+0.6),(plat.centroid.x-11.0,plat.centroid.y)])
for s in np.arange(0,L.length,6.0):
    q=L.interpolate(s); piers+=boxt(q.x,q.y,0.35,WL-2.0,deck-0.5)
# island trees (imagery shows tree cover on both islands)
import zlib
trees=[]
def tree(x,y,z,s):
    out=[]; n=7
    for i in range(n):
        a0=2*math.pi*i/n;a1=2*math.pi*(i+1)/n
        out+=[[(x,y,z+4.6*s),(x+2.3*s*math.cos(a0),y+2.3*s*math.sin(a0),z+2.6*s),(x+2.3*s*math.cos(a1),y+2.3*s*math.sin(a1),z+2.6*s)]]
        out+=[[(x+2.3*s*math.cos(a1),y+2.3*s*math.sin(a1),z+2.6*s),(x+2.3*s*math.cos(a0),y+2.3*s*math.sin(a0),z+2.6*s),(x,y,z+1.2*s)]]
    return out
for poly in (west,south):
    mnx,mny,mxx,mxy=poly.bounds
    for xx in np.arange(mnx,mxx,4.5):
        for yy in np.arange(mny,mxy,4.5):
            h=(zlib.crc32(f'{xx:.1f},{yy:.1f}'.encode())%1000)/1000
            if poly.buffer(-1.5).contains(Point(xx+h,yy)): trees+=tree(xx+h,yy+(h*3)%2,WL+0.9,0.8+0.5*h)
# Dec 2026: the east causeway and statue bastion now come from the detailed Blender model
# (pipeline/lakhota_palace_bpy.py -> tiles/lm_lakhota.glb), so the extras keep only the islands.
save([(isl,(0.48,0.50,0.34,1),'island_ground',False),(trees,(0.20,0.34,0.15,1),'island_trees',False)],REPO+'/tiles/lm_lakhota_extras.glb')
print('islands m2',round(west.area),round(south.area),'platform r 11 m, jetty',round(L.length),'m')
