# City-wide trees: one instanced tree per ESA WorldCover 2021 tree-cover pixel (10 m), skipping buildings and water.
import sys, json, math, zlib, pickle, collections, numpy as np, shapely
sys.path.insert(0,'/tmp/work'); from glbw import GLB
from shapely.geometry import Point
from shapely.strtree import STRtree
from pyproj import Transformer
import pyarrow.parquet as pq
LON0,LAT0=70.065,22.468; R_E=6371000.0; REPO='/home/user/repo-twin'; OUT=REPO+'/city'
T=Transformer.from_crs('EPSG:4326',f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m',always_xy=True)
TM=json.load(open(REPO+'/data/terrain_meta.json')); TG=np.fromfile(REPO+'/data/terrain.bin','<f4').reshape(TM['height'],TM['width'])
def terr(lon,lat):
    fx=(np.asarray(lon)-TM['west'])/TM['dx']-0.5; fy=(np.asarray(lat)-TM['north'])/TM['dy']-0.5
    fx=np.clip(fx,0,TM['width']-1.001); fy=np.clip(fy,0,TM['height']-1.001)
    x0=np.floor(fx).astype(int); y0=np.floor(fy).astype(int); tx=fx-x0; ty=fy-y0
    return TG[y0,x0]*(1-tx)*(1-ty)+TG[y0,x0+1]*tx*(1-ty)+TG[y0+1,x0]*(1-tx)*ty+TG[y0+1,x0+1]*tx*ty
a=np.load('/tmp/city/wc.npy'); t=eval(open('/tmp/city/wc_t.txt').read())
rr,cc=np.nonzero(a==10); lon=t[2]+(cc+0.5)*t[0]; lat=t[5]+(rr+0.5)*t[4]
# jitter inside the pixel (deterministic) so rows do not look gridded
j=np.array([(zlib.crc32(f'{r},{c}'.encode())%1000)/1000 for r,c in zip(rr,cc)])
lon=lon+(j-0.5)*t[0]*0.7; lat=lat+((j*7.3)%1-0.5)*t[4]*0.7
x,y=T.transform(lon,lat)
B=pickle.load(open('/tmp/city/out/raw.pkl','rb'))
obst=[b['poly'].buffer(1.5) for b in B]
import shapely.wkb
for r in pq.read_table('/tmp/city/water.parquet').to_pylist():
    g=shapely.from_wkb(r['geometry'])
    if g.geom_type in('Polygon','MultiPolygon'): obst.append(shapely.transform(g,lambda c: np.c_[T.transform(c[:,0],c[:,1])]))
for l in json.load(open(REPO+'/data/lakes.geojson'))['features']:
    c=np.array(l['geometry']['coordinates'][0]); obst.append(shapely.Polygon(np.c_[T.transform(c[:,0],c[:,1])]))
tree=STRtree(obst)
pts=shapely.points(np.c_[x,y]); hit=tree.query(pts,predicate='intersects')
bad=np.zeros(len(x),bool); bad[hit[0]]=True
x,y,lon,lat,j=x[~bad],y[~bad],lon[~bad],lat[~bad],j[~bad]
z=terr(lon,lat)-(x*x+y*y)/(2*R_E)
print('trees',len(x))
def to_gltf(p): p=np.asarray(p); return np.c_[p[:,0],p[:,2],-p[:,1]]
def tri_flat(tris):
    tris=np.asarray(tris,np.float64).reshape(-1,3,3); n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]); l=np.linalg.norm(n,axis=1,keepdims=True); l[l==0]=1; n/=l
    return tris.reshape(-1,3),np.repeat(n,3,axis=0)
def tree_mesh():
    tr=[];n=6
    for i in range(n):
        a0=2*math.pi*i/n;a1=2*math.pi*(i+1)/n; p0=(0.22*math.cos(a0),0.22*math.sin(a0));p1=(0.22*math.cos(a1),0.22*math.sin(a1))
        tr+=[[(*p0,-0.5),(*p1,-0.5),(*p1,3.0)],[(*p0,-0.5),(*p1,3.0),(*p0,3.0)]]
    cr=[];S,Rg=8,5;R=2.6;cz=4.4
    def pt(i,jj): th=math.pi*jj/Rg; ph=2*math.pi*i/S; return (R*math.sin(th)*math.cos(ph),R*math.sin(th)*math.sin(ph),cz+0.8*R*math.cos(th))
    for jj in range(Rg):
        for i in range(S):
            p_,q_,r_,s_=pt(i,jj),pt(i+1,jj),pt(i+1,jj+1),pt(i,jj+1)
            for tri in ([p_,s_,r_],[p_,r_,q_]):
                v=np.array(tri); nn=np.cross(v[1]-v[0],v[2]-v[0])
                if np.linalg.norm(nn)<1e-6: continue
                if np.dot(nn,v.mean(0)-np.array([0,0,cz]))<0: tri=[tri[0],tri[2],tri[1]]
                cr.append(tri)
    return tr,cr
trunk,crown=tree_mesh()
X0,Y0,S=-6800.0,-5400.0,800.0
cells=collections.defaultdict(list)
for i in range(len(x)): cells[(int((x[i]-X0)//S),int((y[i]-Y0)//S))].append(i)
import os; os.makedirs(OUT+'/trees',exist_ok=True)
kids=[]
for (ci,cj),idx in sorted(cells.items()):
    idx=np.array(idx); g=GLB(); tr=np.c_[x[idx],y[idx],z[idx]]
    sc=(0.7+0.6*j[idx]).astype(np.float32)
    ta=g.accessor(to_gltf(tr).astype(np.float32),5126,'VEC3',None,True); sa=g.accessor(np.repeat(sc[:,None],3,1),5126,'VEC3')
    prims=[]
    for tris,col in ((trunk,(0.36,0.26,0.17,1)),(crown,(0.22,0.36,0.16,1))):
        pos,nrm=tri_flat(tris); pos=to_gltf(pos); nrm=to_gltf(nrm)
        pa=g.accessor(pos.astype(np.float32),5126,'VEC3',34962,True); na=g.accessor(nrm.astype(np.float32),5126,'VEC3',34962)
        ia=g.accessor(np.arange(len(pos)).astype(np.uint16),5123,'SCALAR',34963)
        prims.append({'attributes':{'POSITION':pa,'NORMAL':na},'indices':ia,'material':g.material(col,0.95),'mode':4})
    g.g['meshes'].append({'primitives':prims}); g.g['nodes'].append({'mesh':0,'extensions':{'EXT_mesh_gpu_instancing':{'attributes':{'TRANSLATION':ta,'SCALE':sa}}}})
    g.g['scenes'][0]['nodes'].append(0); g.g['extensionsUsed']=['EXT_mesh_gpu_instancing']; g.g['extensionsRequired']=['EXT_mesh_gpu_instancing']
    fn=f'trees/{ci}_{cj}.glb'; g.save(OUT+'/'+fn)
    mn=tr.min(0)-[4,4,1]; mx=tr.max(0)+[4,4,9]; box=[*((mn+mx)/2),(mx-mn)[0]/2,0,0,0,(mx-mn)[1]/2,0,0,0,(mx-mn)[2]/2]
    # empty parent with a geometric error so trees only stream in within about 600 m
    kids.append({'boundingVolume':{'box':box},'geometricError':10,'refine':'ADD','children':[{'boundingVolume':{'box':box},'geometricError':0,'content':{'uri':fn}}]})
ts=json.load(open(OUT+'/tileset.json'))
json.dump({'asset':{'version':'1.1','tilesetVersion':'trees-1'},'geometricError':400,'root':{'transform':ts['root']['transform'],'boundingVolume':ts['root']['boundingVolume'],'geometricError':120,'refine':'ADD','children':kids}},open(OUT+'/trees.json','w'))
print('tiles',len(kids))
