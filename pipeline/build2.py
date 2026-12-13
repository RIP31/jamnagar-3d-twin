import json, pickle, math, os, zlib, collections, heapq, numpy as np, shapely
from shapely.geometry import Point, Polygon, LineString, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree
import mapbox_earcut as earcut
from pyproj import Transformer
from glbw import GLB
from prep_T import T, LON0, LAT0, P
from th import h as TH
Ti=Transformer.from_crs(f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m','EPSG:4326',always_xy=True)
def th_enu(x,y):
    lo,la=Ti.transform(np.asarray(x,float),np.asarray(y,float)); return TH(lo,la)
OUT='site'; os.makedirs(OUT+'/tiles',exist_ok=True); os.makedirs(OUT+'/data',exist_ok=True)
B=pickle.load(open('/tmp/work/out/buildings.pkl','rb'))
LM=json.load(open('/tmp/work/landmarks.json'))
excl=[Point(LM['lakhota']['x'],LM['lakhota']['y']).buffer(31),Point(LM['townhall']['x'],LM['townhall']['y']).buffer(LM['townhall']['r']+1),
      Point(LM['saatrasta']['x'],LM['saatrasta']['y']).buffer(LM['saatrasta']['r']+2),Point(LM['bedi']['x'],LM['bedi']['y']).buffer(11)]
B=[b for b in B if not any(b['poly'].intersects(e) and b['poly'].intersection(e).area>0.3*b['poly'].area for e in excl)]
for b in B:
    c=np.array(b['poly'].exterior.coords); b['base']=float(np.min(th_enu(c[:,0],c[:,1])))
    b['hsrc']='verified (OSM/Overture)' if b.get('verified') else 'estimated'
print('buildings',len(B))
def tri_flat(tris):
    tris=np.asarray(tris,np.float64).reshape(-1,3,3)
    n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]); l=np.linalg.norm(n,axis=1,keepdims=True); l[l==0]=1; n/=l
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
# grid
xs=[b['poly'].centroid.x for b in B]; ys=[b['poly'].centroid.y for b in B]
X0,X1,Y0,Y1=min(xs),max(xs),min(ys),max(ys); NX,NY=4,3
def cellxy(x,y): return min(NX-1,max(0,int((x-X0)/(X1-X0+1e-6)*NX))),min(NY-1,max(0,int((y-Y0)/(Y1-Y0+1e-6)*NY)))
cells=collections.defaultdict(list)
for b in B: c=b['poly'].centroid; cells[cellxy(c.x,c.y)].append(b)
def props_table(g,blds):
    def strcol(vals):
        bs=[v.encode() for v in vals]; offs=np.zeros(len(bs)+1,np.uint32); offs[1:]=np.cumsum([len(x) for x in bs])
        return {'values':g.view(b''.join(bs)),'stringOffsets':g.view(offs.tobytes())}
    props={'name':strcol([b['name'] for b in blds]),'type':strcol([b['type'] for b in blds]),'source':strcol([b['src'] for b in blds]),
           'heightSource':strcol([b['hsrc'] for b in blds]),
           'height':{'values':g.view(np.array([b['h'] for b in blds],np.float32).tobytes())},
           'ground':{'values':g.view(np.array([b['base'] for b in blds],np.float32).tobytes())},
           'floors':{'values':g.view(np.array([b['floors'] for b in blds],np.uint8).tobytes())}}
    g.g['extensionsUsed']=['EXT_mesh_features','EXT_structural_metadata']
    g.g['extensions']={'EXT_structural_metadata':{'schema':{'id':'jamnagar','classes':{'building':{'properties':{
        'name':{'type':'STRING'},'type':{'type':'STRING'},'source':{'type':'STRING'},'heightSource':{'type':'STRING'},
        'height':{'type':'SCALAR','componentType':'FLOAT32'},'ground':{'type':'SCALAR','componentType':'FLOAT32'},'floors':{'type':'SCALAR','componentType':'UINT8'}}}}},
        'propertyTables':[{'class':'building','count':len(blds),'properties':props}]}}
def box3(mn,mx): return [(mn[0]+mx[0])/2,(mn[1]+mx[1])/2,(mn[2]+mx[2])/2,(mx[0]-mn[0])/2+1,0,0,0,(mx[1]-mn[1])/2+1,0,0,0,(mx[2]-mn[2])/2+1]
children=[]
for (i,j),blds in sorted(cells.items()):
    P_=[];N_=[];F_=[]
    for k,b in enumerate(blds):
        pos,nrm=tri_flat(prism(b['poly'],b['base']-1.5,b['base']+b['h'])); P_.append(pos);N_.append(nrm);F_.append(np.full(len(pos),k,np.float32))
    pos=np.vstack(P_);nrm=np.vstack(N_);fid=np.concatenate(F_)
    g=GLB(); m=g.material((0.93,0.91,0.87,1),0.9); props_table(g,blds)
    g.mesh(to_gltf(pos),to_gltf(nrm),np.arange(len(pos)),m,extra_attr={'_FEATURE_ID_0':(fid,5126)},
           prim_ext={'EXT_mesh_features':{'featureIds':[{'featureCount':len(blds),'attribute':0,'propertyTable':0}]}})
    fn=f'tiles/b_{i}_{j}.glb'; g.save(OUT+'/'+fn)
    children.append({'boundingVolume':{'box':box3(pos.min(0),pos.max(0))},'geometricError':0,'content':{'uri':fn}})
# ---------- flyover ----------
roads=json.load(open('/tmp/work/osm_roads.json'))['elements']
nodeuse=collections.defaultdict(set); bridges=[]
for e in roads:
    if 'geometry' not in e: continue
    isb=e['tags'].get('bridge') not in (None,'no')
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
def boxt(cx,cy,s,z0,z1):
    c=[(cx-s,cy-s),(cx+s,cy-s),(cx+s,cy+s),(cx-s,cy+s)]; return prism(Polygon(c),z0,z1)
for e in bridges:
    t=e['tags']; path=t.get('highway','') in('footway','path','pedestrian','steps','cycleway')
    w=3.5 if path else (8.5 if t.get('oneway')=='yes' else 13)
    pts=np.array([coord[n] for n in e['nodes']]); gnd=th_enu(pts[:,0],pts[:,1])
    rel=np.array([1.6 if path else min(7.5,1.2+0.06*dist.get(n,0)) for n in e['nodes']]); hs=gnd+rel
    if path: hs=np.maximum(hs,max(l['level'] for l in json.load(open('lakes.json')))+1.0)
    seg=np.diff(pts,axis=0); L=np.linalg.norm(seg,axis=1); L[L==0]=1; dirs=seg/L[:,None]; nr=np.c_[-dirs[:,1],dirs[:,0]]
    vn=np.vstack([nr[:1],(nr[:-1]+nr[1:]),nr[-1:]]); vn/=np.linalg.norm(vn,axis=1,keepdims=True)
    le=pts+vn*w/2; ri=pts-vn*w/2; th=0.9 if path else 1.3
    for k in range(len(pts)-1):
        a,b=k,k+1
        deck+=[[(*ri[a],hs[a]),(*ri[b],hs[b]),(*le[b],hs[b])],[(*ri[a],hs[a]),(*le[b],hs[b]),(*le[a],hs[a])]]
        for S_ in (ri,le):
            side+=[[(*S_[a],hs[a]-th),(*S_[b],hs[b]-th),(*S_[b],hs[b]+0.9)],[(*S_[a],hs[a]-th),(*S_[b],hs[b]+0.9),(*S_[a],hs[a]+0.9)]]
        side+=[[(*le[a],hs[a]-th),(*le[b],hs[b]-th),(*ri[b],hs[b]-th)],[(*le[a],hs[a]-th),(*ri[b],hs[b]-th),(*ri[a],hs[a]-th)]]
        n=int(L[k]//28)
        for s in range(n+1):
            f=(s+0.5)/(n+1); c=pts[a]+(pts[b]-pts[a])*f; z=hs[a]+(hs[b]-hs[a])*f; gz=float(th_enu(c[0],c[1]))
            if z-gz>3.5: pier+=boxt(c[0],c[1],0.9,gz-1,z-th)
g=GLB()
for tris,col,nm in ((deck,(0.36,0.36,0.37,1),'asphalt'),(side,(0.78,0.76,0.72,1),'concrete'),(pier,(0.70,0.68,0.64,1),'pier')):
    if tris: pos,nrm=tri_flat(tris); g.mesh(to_gltf(pos),to_gltf(nrm),np.arange(len(pos)),g.material(col,0.95,double=True,name=nm))
g.save(OUT+'/tiles/infra.glb')
# ---------- lake shoreline edge ----------
lakes=json.load(open('lakes.json')); edge=[]
for lk in lakes:
    ring=P(Polygon(lk['coords']))
    band=ring.buffer(1.2).difference(ring)
    for p in (band.geoms if band.geom_type=='MultiPolygon' else [band]):
        edge+=prism(p,lk['level']-1.0,lk['level']+0.6)
g=GLB(); pos,nrm=tri_flat(edge); g.mesh(to_gltf(pos),to_gltf(nrm),np.arange(len(pos)),g.material((0.74,0.68,0.58,1),0.95,name='stone_edge')); g.save(OUT+'/tiles/shore.glb')
# ---------- roads (ground polygons) ----------
DEF={'trunk':14,'primary':12,'primary_link':7,'secondary':10,'secondary_link':6,'tertiary':8,'tertiary_link':6,'unclassified':6,'residential':5,'living_street':4,'service':3.5,'pedestrian':4,'path':1.8,'footway':1.8,'cycleway':2,'steps':1.8}
veh=[];foot=[];marks=[]; widths=collections.Counter()
for e in roads:
    t=e['tags']; hw=t.get('highway')
    if hw not in DEF or 'geometry' not in e or t.get('bridge') not in(None,'no'): continue
    w=None
    try: w=float(t['width'].split()[0]) if 'width' in t else None
    except: w=None
    if w: widths['width tag']+=1
    elif t.get('lanes','').isdigit(): w=int(t['lanes'])*3.2+1.0; widths['lanes tag']+=1
    else: w=DEF[hw]; widths['class default']+=1
    ls=P(LineString([(q['lon'],q['lat']) for q in e['geometry']]))
    (foot if hw in('path','footway','cycleway','steps','pedestrian') else veh).append(ls.buffer(w/2,quad_segs=4))
    if hw in('primary','secondary','tertiary') and t.get('oneway')!='yes': marks.append(e['geometry'])
print('road width sources',widths)
def to_ll(geom):
    return shapely.transform(geom, lambda c: np.c_[Ti.transform(c[:,0],c[:,1])])
def fc(geoms,props):
    feats=[]
    for g_,p_ in zip(geoms,props): feats.append({'type':'Feature','properties':p_,'geometry':mapping(g_)})
    return {'type':'FeatureCollection','features':feats}
def polys(u):
    u=u.simplify(0.25); return list(u.geoms) if u.geom_type=='MultiPolygon' else [u]
V=unary_union(veh); Fo=unary_union(foot).difference(V)
rd=[to_ll(p) for p in polys(V)]; fo=[to_ll(p) for p in polys(Fo) if p.area>2]
json.dump(fc(rd+fo,[{'k':'road'}]*len(rd)+[{'k':'path'}]*len(fo)),open(OUT+'/data/roads.geojson','w'),separators=(',',':'))
json.dump({'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':{'type':'LineString','coordinates':[[q['lon'],q['lat']] for q in gm]}} for gm in marks]},open(OUT+'/data/markings.geojson','w'),separators=(',',':'))
# ---------- parks ----------
land=json.load(open('/tmp/work/osm_land.json'))['elements']; pk=[];pp=[]
for e in land:
    t=e.get('tags',{}); gm=e.get('geometry')
    if e['type']!='way' or not gm or len(gm)<4: continue
    k=None
    if t.get('leisure') in('park','garden','recreation_ground','common') or t.get('landuse') in('grass','recreation_ground','village_green') or t.get('natural') in('wood','scrub','grassland') or t.get('landuse')=='forest': k='park'
    elif t.get('leisure') in('pitch','stadium','sports_centre'): k='pitch'
    elif t.get('leisure')=='swimming_pool': k='pool'
    if k:
        p=Polygon([(q['lon'],q['lat']) for q in gm])
        if p.is_valid: pk.append(p); pp.append({'k':k,'name':t.get('name','')})
json.dump(fc(pk,pp),open(OUT+'/data/parks.geojson','w'),separators=(',',':'))
json.dump(fc([Polygon(l['coords']) for l in lakes],[{'level':l['level']} for l in lakes]),open(OUT+'/data/lakes.geojson','w'),separators=(',',':'))
print('parks',collections.Counter(p['k'] for p in pp))
# ---------- trees from ESA WorldCover (class 10 = tree cover) ----------
wc=np.load('wc.npy'); wt=eval(open('wc.t').read())
rr,cc=np.nonzero(wc==10)
lon=wt[2]+(cc+0.5)*wt[0]; lat=wt[5]+(rr+0.5)*wt[4]
ex,ey=T.transform(lon,lat)
inb=(ex>X0-50)&(ex<X1+50)&(ey>Y0-50)&(ey<Y1+50); ex,ey,lon,lat=ex[inb],ey[inb],lon[inb],lat[inb]
blk=STRtree([b['poly'] for b in B]+polys(V)+[P(Polygon(l['coords'])) for l in lakes]+excl)
keep=[i for i in range(len(ex)) if len(blk.query(Point(ex[i],ey[i]),predicate='intersects'))==0]
ex,ey,lon,lat=ex[keep],ey[keep],lon[keep],lat[keep]; ez=TH(lon,lat)
print('trees',len(ex))
# tree mesh
def tree_mesh():
    tr=[]
    n=6
    for i in range(n):
        a0=2*math.pi*i/n;a1=2*math.pi*(i+1)/n
        p0=(0.22*math.cos(a0),0.22*math.sin(a0));p1=(0.22*math.cos(a1),0.22*math.sin(a1))
        tr+=[[(*p0,-0.5),(*p1,-0.5),(*p1,3.0)],[(*p0,-0.5),(*p1,3.0),(*p0,3.0)]]
    trunk=tr; cr=[]
    # low-poly crown: 8 segments x 5 rings ellipsoid
    S,Rg=8,5; R=2.6; cz=4.4
    def pt(i,j):
        th=math.pi*j/Rg; ph=2*math.pi*i/S; return (R*math.sin(th)*math.cos(ph),R*math.sin(th)*math.sin(ph),cz+0.8*R*math.cos(th))
    for j in range(Rg):
        for i in range(S):
            a,b,c,d=pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)
            for tri in ([a,d,c],[a,c,b]):
                v=np.array(tri); n=np.cross(v[1]-v[0],v[2]-v[0])
                if np.linalg.norm(n)<1e-6: continue
                if np.dot(n,v.mean(0)-np.array([0,0,cz]))<0: tri=[tri[0],tri[2],tri[1]]
                cr.append(tri)
    return trunk,cr
trunk,crown=tree_mesh()
tcells=collections.defaultdict(list)
for i in range(len(ex)): tcells[cellxy(ex[i],ey[i])].append(i)
tree_children=[]
for (ci,cj),idx in sorted(tcells.items()):
    g=GLB(); idx=np.array(idx)
    tr=np.c_[ex[idx],ey[idx],ez[idx]]
    sc=np.array([0.75+0.5*((zlib.crc32(f'{ex[k]:.1f},{ey[k]:.1f}'.encode())%1000)/1000) for k in idx],np.float32)
    trans=to_gltf(tr).astype(np.float32); scl=np.repeat(sc[:,None],3,1).astype(np.float32)
    ta=g.accessor(trans,5126,'VEC3',None,True); sa=g.accessor(scl,5126,'VEC3')
    prims=[]
    for tris,col in ((trunk,(0.36,0.26,0.17,1)),(crown,(0.20,0.36,0.15,1))):
        pos,nrm=tri_flat(tris); pos=to_gltf(pos); nrm=to_gltf(nrm)
        pa=g.accessor(pos.astype(np.float32),5126,'VEC3',34962,True); na=g.accessor(nrm.astype(np.float32),5126,'VEC3',34962)
        ia=g.accessor(np.arange(len(pos)).astype(np.uint16),5123,'SCALAR',34963)
        prims.append({'attributes':{'POSITION':pa,'NORMAL':na},'indices':ia,'material':g.material(col,0.95),'mode':4})
    g.g['meshes'].append({'primitives':prims}); g.g['nodes'].append({'mesh':0,'extensions':{'EXT_mesh_gpu_instancing':{'attributes':{'TRANSLATION':ta,'SCALE':sa}}}})
    g.g['scenes'][0]['nodes'].append(0); g.g['extensionsUsed']=['EXT_mesh_gpu_instancing']; g.g['extensionsRequired']=['EXT_mesh_gpu_instancing']
    fn=f'tiles/t_{ci}_{cj}.glb'; g.save(OUT+'/'+fn)
    tree_children.append({'boundingVolume':{'box':box3(tr.min(0)-[4,4,1],tr.max(0)+[4,4,9])},'geometricError':0,'content':{'uri':fn}})
# ---------- tilesets ----------
lon0,lat0=math.radians(LON0),math.radians(LAT0)
a=6378137.0; e2=6.69437999014e-3; Nn=a/math.sqrt(1-e2*math.sin(lat0)**2)
Xc=Nn*math.cos(lat0)*math.cos(lon0); Yc=Nn*math.cos(lat0)*math.sin(lon0); Zc=Nn*(1-e2)*math.sin(lat0)
east=[-math.sin(lon0),math.cos(lon0),0]; north=[-math.sin(lat0)*math.cos(lon0),-math.sin(lat0)*math.sin(lon0),math.cos(lat0)]; up=[math.cos(lat0)*math.cos(lon0),math.cos(lat0)*math.sin(lon0),math.sin(lat0)]
M=east+[0]+north+[0]+up+[0]+[Xc,Yc,Zc,1]
root_box=[(X0+X1)/2,(Y0+Y1)/2,30,(X1-X0)/2+100,0,0,0,(Y1-Y0)/2+100,0,0,0,60]
def tileset(ch,fn): json.dump({'asset':{'version':'1.1'},'geometricError':500,'root':{'transform':M,'boundingVolume':{'box':root_box},'geometricError':300,'refine':'ADD','children':ch}},open(OUT+'/'+fn,'w'))
tileset(children,'buildings.json'); tileset(tree_children,'trees.json')
lmch=[{'boundingVolume':{'box':root_box},'geometricError':0,'content':{'uri':'tiles/infra.glb'}},{'boundingVolume':{'box':root_box},'geometricError':0,'content':{'uri':'tiles/shore.glb'}}]
lakelvl=min(l['level'] for l in lakes)
for k in ['lakhota','bedi','townhall','saatrasta']:
    dz=float(th_enu(LM[k]['x'],LM[k]['y'])) if k!='lakhota' else lakelvl+0.3
    lmch.append({'transform':[1,0,0,0,0,1,0,0,0,0,1,0,0,0,dz,1],'boundingVolume':{'box':[LM[k]['x'],LM[k]['y'],15,70,0,0,0,70,0,0,0,20]},'geometricError':0,'content':{'uri':f'tiles/lm_{k}.glb'}})
    print(k,'dz',round(dz,2))
tileset(lmch,'landmarks.json')
os.system(f'cp lm/*.glb {OUT}/tiles/')
