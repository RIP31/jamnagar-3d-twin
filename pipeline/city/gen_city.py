# Procedural city tileset: 3 levels of detail, textured, quantized GLB, per-building metadata.
import shapely.affinity
import json, math, pickle, zlib, collections, os, sys, struct, numpy as np, shapely, mapbox_earcut as earcut
from shapely.geometry import Polygon, Point, box
from pyproj import Transformer
LON0,LAT0=70.065,22.468; R_E=6371000.0
INV=Transformer.from_crs(f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m','EPSG:4326',always_xy=True)
REPO='/home/user/repo-twin'; OUT=sys.argv[1] if len(sys.argv)>1 else REPO+'/city'
ONLY=None  # optional (x0,y0,x1,y1) local metres to limit the build
if len(sys.argv)>2: ONLY=tuple(map(float,sys.argv[2].split(',')))
# ---------- terrain sampler (same grid the viewer uses) ----------
TM=json.load(open(REPO+'/data/terrain_meta.json')); TG=np.fromfile(REPO+'/data/terrain.bin','<f4').reshape(TM['height'],TM['width'])
def terr(lon,lat):
    fx=(np.asarray(lon)-TM['west'])/TM['dx']-0.5; fy=(np.asarray(lat)-TM['north'])/TM['dy']-0.5
    fx=np.clip(fx,0,TM['width']-1.001); fy=np.clip(fy,0,TM['height']-1.001)
    x0=np.floor(fx).astype(int); y0=np.floor(fy).astype(int); tx=fx-x0; ty=fy-y0
    return TG[y0,x0]*(1-tx)*(1-ty)+TG[y0,x0+1]*tx*(1-ty)+TG[y0+1,x0]*(1-tx)*ty+TG[y0+1,x0+1]*tx*ty
def rnd(s,salt=''): return (zlib.crc32((s+salt).encode())%100000)/100000
# ---------- finish attributes ----------
B=pickle.load(open('/tmp/city/out/raw.pkl','rb'))
NAMEK=[('Religious',['temple','mandir','derasar','derasar','masjid','mosque','church','gurudwara','gurdwara','dargah','jinalay','agiyari','agyari']),
 ('Public',['school','vidyalaya','vidya','college','university','hostel','hospital','clinic','medical','nursing','police','court','municipal','collector','panchayat','post office','government','office of','library']),
 ('Commercial',['hotel','guest house','complex','market','markit','arcade','plaza','mall','bazaar','showroom','shopping','bank','cinema']),
 ('Industrial',['factory','industries','industry','udyog','works','gidc','warehouse','godown']),
 ('Residential',['apartment','appartement','flats','society','residency','heights','quarters','quaters','colony','nagar','vihar','park society'])]
for b in B:
    if b['csrc'] in('none','landuse') and b['name']:
        n=b['name'].lower()
        for t,ks in NAMEK:
            if any(k in n for k in ks): b['type']=t; b['csrc']='name'; b['conf']='medium'; break
CLS_LABEL={'osm':'OpenStreetMap building tag','overture':'Overture building class','place':'Business or place listed inside (Overture places)',
           'name':'Building name','landuse':'Land-use area it stands in','none':'No evidence'}
for b in B:
    p=b['poly']; A=p.area; u=b['u']; t=b['type']
    fh=3.6 if t in('Commercial','Public') else 3.2
    if t=='Industrial': fh=6.0
    if b['h']:
        h=b['h']; fl=b['floors'] or max(1,round(h/fh)); hsrc=b['hs']; hconf='high'
    elif b['floors']:
        fl=b['floors']; h=fl*fh; hsrc=b['hs']; hconf='high'
    else:
        g=b['ghsl']
        if t=='Industrial': fl=1
        elif g>0.5:
            m=[0.55,0.75,0.9,1.0,1.0,1.1,1.25,1.5][int(u*8)]
            fl=max(1,round(g*m/3.2))
            if A<45: fl=min(fl,2)
            if A>600: fl=max(fl,2)
        else:
            fl=[1,1,2,2,2,3][int(u*6)] if A>45 else 1
        if t=='Religious': fl=min(fl,2)
        fl=int(min(fl,10))
        h=fl*fh+(rnd(b['id'],'h')-0.5)*0.4
        hsrc='GHSL 100 m average height (2018), varied per building' if (b['ghsl']>0.5 and t!='Industrial') else 'Typical for its size'
        hconf='low' if b['ghsl']>0.5 else 'none'
    b.update(floors=int(fl),h=float(round(h,1)),fh=h/max(fl,1),hsrc=hsrc,hconf=hconf)
    # facade style (look only; documented as typical)
    if t=='Industrial': st='f_industrial'
    elif t=='Religious': st='f_temple'
    elif t=='Public': st='f_institution'
    elif t=='Commercial': st='f_commercial'
    elif t=='Historical': st='f_old'
    elif b['old']: st='f_old'
    elif fl>=4 or A>500: st='f_apartment'
    else: st='f_house'
    b['style']=st
    pal_new=[(1,1,1),(1,1,1),(1,.97,.9),(1,.95,.82),(1,.92,.74),(1,.88,.8),(.98,.86,.86),(.86,.92,1),(.86,.97,.88),(.9,.9,.92),(.95,.9,1)]
    pal_old=[(1,.93,.78),(1,.9,.7),(.98,.86,.7),(1,.97,.9),(.95,.88,.78),(1,.84,.66),(.9,.93,.98)]
    pal=pal_old if st=='f_old' else [(1,1,1)] if st=='f_temple' else [(.94,.94,.94),(.86,.9,.96),(.92,.9,.86)] if st=='f_industrial' else pal_new
    b['col']=pal[int(rnd(b['id'],'c')*len(pal))]
    rp=[(1,1,1),(.92,.92,.9),(.85,.84,.82),(1,.97,.93)]
    b['roofcol']=rp[int(rnd(b['id'],'r')*len(rp))] if st!='f_industrial' else [(.62,.68,.78),(.8,.8,.8),(.95,.95,.95),(.55,.4,.35)][int(rnd(b['id'],'r')*4)]
    b['roofmat']='metal' if st=='f_industrial' else 'roof'
print('buildings',len(B),collections.Counter(b['type'] for b in B),collections.Counter(b['hconf'] for b in B))
HS={'OSM height':'osm-height','OSM floors':'osm-floors','Overture floors':'overture-floors','GHSL 100 m average height (2018), varied per building':'ghsl','Typical for its size':'typical'}
SRC={'Microsoft ML Buildings':'microsoft','Google Open Buildings':'google','OpenStreetMap':'osm'}
# ---------- geometry ----------
MATS=['f_apartment','f_house','f_old','f_commercial','f_institution','f_industrial','f_temple','f_shop','roof','plain','metal','tank']
class Mesh:
    def __init__(s): s.d=collections.defaultdict(lambda:{'p':[],'n':[],'uv':[],'c':[],'f':[],'i':[],'nv':0})
    def add(s,mat,P,Nn,UV,col,fid,idx):
        d=s.d[mat]; n=len(P)
        d['p'].append(np.asarray(P,np.float32)); d['n'].append(np.asarray(Nn,np.float32)); d['uv'].append(np.asarray(UV,np.float32))
        col=np.asarray(col,np.float32); d['c'].append(np.broadcast_to(col,(n,3)) if col.ndim==1 else col); d['f'].append(np.full(n,fid,np.uint16))
        d['i'].append(np.asarray(idx,np.uint32)+d['nv']); d['nv']+=n
    def quad(s,mat,a,b,c,d_,uva,uvb,uvc,uvd,col,fid,nrm):
        s.add(mat,[a,b,c,d_],np.repeat(np.asarray(nrm,np.float32)[None],4,0),[uva,uvb,uvc,uvd],col,fid,[0,1,2,0,2,3])
def ccw(coords):
    c=np.asarray(coords)[:-1]
    a=np.sum(c[:,0]*np.roll(c[:,1],-1)-np.roll(c[:,0],-1)*c[:,1]); return c if a>0 else c[::-1]
def curv(x,y): return (x*x+y*y)/(2*R_E)
def roof_tris(M,mat,r,z,col,fid,uvs=8.0):
    tri=earcut.triangulate_float64(r.astype(np.float64),np.array([len(r)],np.uint32))
    if not len(tri): return
    P=np.c_[r,np.full(len(r),z)].astype(np.float64); P[:,2]-=curv(P[:,0],P[:,1])
    M.add(mat,P,np.tile([0,0,1],(len(P),1)),P[:,:2]/uvs,col,fid,tri)
def wallq(M,mat,a,b,z0,z1,col,fid,v0,v1,u0,u1,inward=False):
    ex,ey=b[0]-a[0],b[1]-a[1]; L=math.hypot(ex,ey); n=(ey/L,-ex/L,0) if not inward else (-ey/L,ex/L,0)
    ca,cb=curv(*a),curv(*b)
    A=(a[0],a[1],z0-ca);Bq=(b[0],b[1],z0-cb);Cq=(b[0],b[1],z1-cb);D=(a[0],a[1],z1-ca)
    if inward: M.quad(mat,Bq,A,D,Cq,(u1,v0),(u0,v0),(u0,v1),(u1,v1),col,fid,n)
    else: M.quad(mat,A,Bq,Cq,D,(u0,v0),(u1,v0),(u1,v1),(u0,v1),col,fid,n)
def boxm(M,mat,cx,cy,w,d,z0,z1,ang,col,fid,uvs=3.2):
    ca,sa=math.cos(ang),math.sin(ang); pts=[(cx+ca*x-sa*y,cy+sa*x+ca*y) for x,y in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]]
    for i in range(4):
        a=pts[i];b=pts[(i+1)%4]; L=math.hypot(b[0]-a[0],b[1]-a[1]); wallq(M,mat,a,b,z0,z1,col,fid,0,(z1-z0)/uvs,0,L/uvs)
    roof_tris(M,'roof',np.array(pts),z1,col,fid,4)
def cyl(M,mat,cx,cy,r,z0,z1,col,fid,n=8):
    pts=[(cx+r*math.cos(2*math.pi*i/n),cy+r*math.sin(2*math.pi*i/n)) for i in range(n)]
    for i in range(n): wallq(M,mat,pts[i],pts[(i+1)%n],z0,z1,col,fid,0,1,0,1)
    roof_tris(M,mat,np.array(pts),z1,col,fid,4)
BAY=6.4  # metres per facade texture repeat (2 window bays)
def building(M,b,fid,lod):
    p=b['poly']
    if lod==2:
        if p.area<20: return
        p=p.minimum_rotated_rectangle if p.area<150 else p.simplify(2.5)
        if p.geom_type!='Polygon' or p.area<8: p=b['poly'].minimum_rotated_rectangle
    r=ccw(p.exterior.coords); n=len(r)
    if n<3: return
    base=b['base']; z0=base-1.2; top=base+b['h']; fh=b['fh']; st=b['style']; col=b['col']
    flat_parapet = lod==0 and st not in('f_industrial',)
    shops = lod==0 and b['shops'] and st in('f_house','f_apartment','f_old','f_commercial')
    for i in range(n):
        a=r[i]; c=r[(i+1)%n]; L=math.hypot(c[0]-a[0],c[1]-a[1])
        if L<0.05: continue
        mat=st if L>=2.4 else 'plain'
        off=((L%BAY)/2)/BAY  # centre the window rhythm on the wall
        u0,u1=-off,L/BAY-off
        zs=base+fh if shops and L>=3 else z0
        if shops and L>=3: wallq(M,'f_shop',a,c,z0,base+fh,col,fid,(z0-base)/fh,1.0,u0*0.914,u1*0.914)
        wallq(M,mat,a,c,zs,top,col,fid,(zs-base)/fh,(top-base)/fh,u0,u1)
        if flat_parapet:
            wallq(M,'plain',a,c,top,top+0.9,col,fid,0,0.35,0,L/3.2)
            wallq(M,'plain',a,c,top,top+0.9,np.array(col)*0.8,fid,0,0.35,0,L/3.2,inward=True)
        if lod==0 and st in('f_apartment','f_house','f_old','f_commercial','f_institution') and L>=4.0:
            ex,ey=(c[0]-a[0])/L,(c[1]-a[1])/L; nx,ny=ey,-ex; dd=0.5
            a2=(a[0]+nx*dd,a[1]+ny*dd); c2=(c[0]+nx*dd,c[1]+ny*dd); ca,cc=curv(*a),curv(*c)
            for k in range(1 if shops else 0,b['floors']):
                zc=base+k*fh+fh*0.8
                if zc>top-0.3: break
                # sloped sunshade (chajja): one double-sided quad from the wall out and slightly down
                M.quad('ledge',(a[0],a[1],zc+0.12-ca),(a2[0],a2[1],zc-0.1-ca),(c2[0],c2[1],zc-0.1-cc),(c[0],c[1],zc+0.12-cc),(0,0),(0,.15),(L/3.2,.15),(L/3.2,0),np.array(col)*0.92,fid,(nx*0.4,ny*0.4,0.92))
    roof_tris(M,b['roofmat'],r,top,b['roofcol'],fid)
    if lod==0 and st not in('f_industrial','f_temple') and p.area>40:
        rp=p.buffer(-1.6)
        if not rp.is_empty and rp.geom_type=='Polygon' and rp.area>4:
            ang=math.atan2(r[1][1]-r[0][1],r[1][0]-r[0][0])
            if b['floors']>=2 and p.area>70:
                q=rp.representative_point(); w,d=2.6,3.2
                pb=shapely.affinity.rotate(box(q.x-w/2,q.y-d/2,q.x+w/2,q.y+d/2),ang,use_radians=True)
                if p.buffer(-0.3).contains(pb): boxm(M,'plain',q.x,q.y,w,d,top,top+2.6,ang,col,fid); rp=rp.difference(pb.buffer(0.8))
            ntank=1 if p.area<250 else 2
            for k in range(ntank):
                if rp.is_empty or rp.area<3: break
                q=rp.representative_point() if k==0 else Point(rp.centroid) if rp.contains(rp.centroid) else rp.representative_point()
                rr=0.55+0.3*rnd(b['id'],f't{k}')
                cyl(M,'tank',q.x,q.y,rr,top,top+1.15+0.4*rnd(b['id'],f'u{k}'),(0.16,0.16,0.17),fid,n=6)
                rp=rp.difference(Point(q.x,q.y).buffer(rr+1.2))
# ---------- GLB writer (KHR_mesh_quantization) ----------
def write_glb(fn,M,blds,texrel):
    J={'asset':{'version':'2.0','generator':'jamnagar-twin city'},'buffers':[],'bufferViews':[],'accessors':[],'meshes':[],'nodes':[],'scenes':[{'nodes':[0]}],'scene':0,
       'materials':[],'textures':[],'images':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],
       'extensionsUsed':['KHR_mesh_quantization','EXT_mesh_features','EXT_structural_metadata'],'extensionsRequired':['KHR_mesh_quantization']}
    bin_=bytearray()
    def view(data,stride=None,target=None):
        while len(bin_)%8: bin_.append(0)
        o=len(bin_); bin_.extend(data); v={'buffer':0,'byteOffset':o,'byteLength':len(data)}
        if stride: v['byteStride']=stride
        if target: v['target']=target
        J['bufferViews'].append(v); return len(J['bufferViews'])-1
    def acc(bv,ct,count,typ,norm=False,mn=None,mx=None):
        a={'bufferView':bv,'componentType':ct,'count':int(count),'type':typ}
        if norm: a['normalized']=True
        if mn is not None: a['min']=mn; a['max']=mx
        J['accessors'].append(a); return len(J['accessors'])-1
    allp=np.vstack([np.vstack(d['p']) for d in M.d.values()]).astype(np.float64)
    G=np.c_[allp[:,0],allp[:,2],-allp[:,1]]; lo=G.min(0); hi=G.max(0); sc=np.maximum(hi-lo,1e-3)/65535.0
    prims=[]; texidx={}
    for mat,d in M.d.items():
        P=np.vstack(d['p']).astype(np.float64); Nn=np.vstack(d['n']); UV=np.vstack(d['uv']); Cc=np.vstack(d['c']); F=np.concatenate(d['f']); IDX=np.concatenate(d['i'])
        Gp=np.c_[P[:,0],P[:,2],-P[:,1]]; q=np.clip(np.round((Gp-lo)/sc),0,65535).astype(np.uint16)
        n=len(q)
        qp=np.zeros((n,4),np.uint16); qp[:,:3]=q
        Gn=np.c_[Nn[:,0],Nn[:,2],-Nn[:,1]]; qn=np.zeros((n,4),np.int8); qn[:,:3]=np.clip(np.round(Gn*127),-127,127)
        qc=np.zeros((n,4),np.uint8); qc[:,:3]=np.clip(np.round(np.clip(Cc,0,1)*255),0,255); qc[:,3]=255
        qf=np.zeros((n,2),np.uint16); qf[:,0]=F
        uv=UV.astype(np.float32).copy(); uv[:,1]=1-uv[:,1]
        attrs={'POSITION':acc(view(qp.tobytes(),8,34962),5123,n,'VEC3',False,q.min(0).tolist(),q.max(0).tolist()),
               'NORMAL':acc(view(qn.tobytes(),4,34962),5120,n,'VEC3',True),
               'TEXCOORD_0':acc(view(uv.tobytes(),8,34962),5126,n,'VEC2'),
               'COLOR_0':acc(view(qc.tobytes(),4,34962),5121,n,'VEC4',True),
               '_FEATURE_ID_0':acc(view(qf.tobytes(),4,34962),5123,n,'SCALAR')}
        if mat not in texidx:
            m={'name':mat,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.92}}
            if mat=='tank': m['pbrMetallicRoughness']['baseColorFactor']=[0.18,0.18,0.19,1]; m['pbrMetallicRoughness']['roughnessFactor']=0.55
            else:
                J['images'].append({'uri':texrel+('plain' if mat in('tank','ledge') else mat)+'.jpg'}); J['textures'].append({'sampler':0,'source':len(J['images'])-1})
                m['pbrMetallicRoughness']['baseColorTexture']={'index':len(J['textures'])-1}
            if mat=='ledge': m['doubleSided']=True
            if mat=='metal': m['pbrMetallicRoughness']['metallicFactor']=0.3; m['pbrMetallicRoughness']['roughnessFactor']=0.5
            J['materials'].append(m); texidx[mat]=len(J['materials'])-1
        idx=IDX.astype(np.uint32 if n>65535 else np.uint16)
        prims.append({'attributes':attrs,'indices':acc(view(idx.tobytes(),None,34963),5125 if n>65535 else 5123,len(idx),'SCALAR'),'material':texidx[mat],'mode':4,
                      'extensions':{'EXT_mesh_features':{'featureIds':[{'featureCount':len(blds),'attribute':0,'propertyTable':0}]}}})
    J['meshes'].append({'primitives':prims}); J['nodes'].append({'mesh':0,'translation':lo.tolist(),'scale':sc.tolist()})
    def strcol(vals):
        bs=[v.encode() for v in vals]; offs=np.zeros(len(bs)+1,np.uint32); offs[1:]=np.cumsum([len(x) for x in bs])
        return {'values':view(b''.join(bs) or b'\0'),'stringOffsets':view(offs.tobytes())}
    props={'name':strcol([b['name'] for b in blds]),'type':strcol([b['type'] for b in blds]),'source':strcol([SRC.get(b['src'],b['src']) for b in blds]),
       'heightSource':strcol([HS[b['hsrc']] for b in blds]),'heightConfidence':strcol([b['hconf'] for b in blds]),
       'classSource':strcol([b['csrc'] for b in blds]),'classConfidence':strcol([b['conf'] for b in blds]),
       'height':{'values':view(np.array([b['h'] for b in blds],np.float32).tobytes())},
       'ground':{'values':view(np.array([b['base'] for b in blds],np.float32).tobytes())},
       'floors':{'values':view(np.array([b['floors'] for b in blds],np.uint8).tobytes())}}
    J['extensions']={'EXT_structural_metadata':{'schema':{'id':'jamnagar_city','classes':{'building':{'properties':{
        'name':{'type':'STRING'},'type':{'type':'STRING'},'source':{'type':'STRING'},'heightSource':{'type':'STRING'},'heightConfidence':{'type':'STRING'},
        'classSource':{'type':'STRING'},'classConfidence':{'type':'STRING'},
        'height':{'type':'SCALAR','componentType':'FLOAT32'},'ground':{'type':'SCALAR','componentType':'FLOAT32'},'floors':{'type':'SCALAR','componentType':'UINT8'}}}}},
        'propertyTables':[{'class':'building','count':len(blds),'properties':props}]}}
    while len(bin_)%4: bin_.append(0)
    J['buffers']=[{'byteLength':len(bin_)}]
    j=json.dumps(J,separators=(',',':')).encode()
    while len(j)%4: j+=b' '
    open(fn,'wb').write(struct.pack('<III',0x46546C67,2,12+8+len(j)+8+len(bin_))+struct.pack('<II',len(j),0x4E4F534A)+j+struct.pack('<II',len(bin_),0x004E4942)+bytes(bin_))
    zz=allp[:,2]
    return allp[:,0].min(),allp[:,1].min(),zz.min(),allp[:,0].max(),allp[:,1].max(),zz.max()
# ---------- ground height per building ----------
for b in B:
    xy=np.asarray(b['poly'].exterior.coords); lon,lat=INV.transform(xy[:,0],xy[:,1]); b['base']=float(np.min(terr(lon,lat)))
# ---------- tiling ----------
X0,Y0,SZ=-6800.0,-5400.0,12800.0
L2,L1,L0=1600.0,400.0,200.0
def key(x,y,s): return (int((x-X0)//s),int((y-Y0)//s))
groups=collections.defaultdict(list)
for b in B:
    c=b['poly'].centroid
    if ONLY and not(ONLY[0]<=c.x<ONLY[2] and ONLY[1]<=c.y<ONLY[3]): continue
    groups[key(c.x,c.y,L0)].append(b)
os.makedirs(OUT+'/lod0',exist_ok=True); os.makedirs(OUT+'/lod1',exist_ok=True); os.makedirs(OUT+'/lod2',exist_ok=True)
def bv(bb): x0,y0,z0,x1,y1,z1=bb; return {'box':[(x0+x1)/2,(y0+y1)/2,(z0+z1)/2,(x1-x0)/2+0.5,0,0,0,(y1-y0)/2+0.5,0,0,0,(z1-z0)/2+0.5]}
def merge(bbs): a=np.array(bbs); return (*a[:,:3].min(0),*a[:,3:].max(0))
def build(blds,lod,fn):
    M=Mesh()
    for k,b in enumerate(blds): building(M,b,k,lod)
    return write_glb(fn,M,blds,'../tex/')
stats=collections.Counter()
l1=collections.defaultdict(list)
for k0 in groups: l1[(k0[0]//2,k0[1]//2)].append(k0)
l2=collections.defaultdict(list)
for k1 in l1: l2[(k1[0]//4,k1[1]//4)].append(k1)
children2=[]
for k2,k1s in sorted(l2.items()):
    ch1=[]; all2=[]
    for k1 in sorted(k1s):
        ch0=[]; all1=[]
        for k0 in sorted(l1[k1]):
            blds=groups[k0]; all1+=blds
            fn=f'lod0/{k0[0]}_{k0[1]}.glb'; bb=build(blds,0,OUT+'/'+fn); stats['lod0']+=1
            ch0.append({'boundingVolume':bv(bb),'geometricError':0,'content':{'uri':fn}})
        fn=f'lod1/{k1[0]}_{k1[1]}.glb'; bb=build(all1,1,OUT+'/'+fn); stats['lod1']+=1; all2+=all1
        bb=merge([bb]+[tuple(c['boundingVolume']['box'][i]-c['boundingVolume']['box'][3+4*j] if False else 0 for i in range(1)) for c in []]) if False else merge([bb]+[cb for cb in [ (c['boundingVolume']['box'][0]-c['boundingVolume']['box'][3],c['boundingVolume']['box'][1]-c['boundingVolume']['box'][7],c['boundingVolume']['box'][2]-c['boundingVolume']['box'][11],c['boundingVolume']['box'][0]+c['boundingVolume']['box'][3],c['boundingVolume']['box'][1]+c['boundingVolume']['box'][7],c['boundingVolume']['box'][2]+c['boundingVolume']['box'][11]) for c in ch0]])
        ch1.append({'boundingVolume':bv(bb),'geometricError':6,'refine':'REPLACE','content':{'uri':fn},'children':ch0})
    fn=f'lod2/{k2[0]}_{k2[1]}.glb'; bb=build(all2,2,OUT+'/'+fn); stats['lod2']+=1
    bbs=[bb]+[(c['boundingVolume']['box'][0]-c['boundingVolume']['box'][3],c['boundingVolume']['box'][1]-c['boundingVolume']['box'][7],c['boundingVolume']['box'][2]-c['boundingVolume']['box'][11],c['boundingVolume']['box'][0]+c['boundingVolume']['box'][3],c['boundingVolume']['box'][1]+c['boundingVolume']['box'][7],c['boundingVolume']['box'][2]+c['boundingVolume']['box'][11]) for c in ch1]
    children2.append({'boundingVolume':bv(merge(bbs)),'geometricError':24,'refine':'REPLACE','content':{'uri':fn},'children':ch1})
    print('district',k2,len(all2),flush=True)
# root transform (ENU at LON0/LAT0), same as existing tilesets
lon0,lat0=math.radians(LON0),math.radians(LAT0); a=6378137.0; e2=6.69437999014e-3; Nn=a/math.sqrt(1-e2*math.sin(lat0)**2)
Xc=Nn*math.cos(lat0)*math.cos(lon0); Yc=Nn*math.cos(lat0)*math.sin(lon0); Zc=Nn*(1-e2)*math.sin(lat0)
east=[-math.sin(lon0),math.cos(lon0),0]; north=[-math.sin(lat0)*math.cos(lon0),-math.sin(lat0)*math.sin(lon0),math.cos(lat0)]; up=[math.cos(lat0)*math.cos(lon0),math.cos(lat0)*math.sin(lon0),math.sin(lat0)]
Mx=east+[0]+north+[0]+up+[0]+[Xc,Yc,Zc,1]
rb=[(c['boundingVolume']['box'][0]-c['boundingVolume']['box'][3],c['boundingVolume']['box'][1]-c['boundingVolume']['box'][7],c['boundingVolume']['box'][2]-c['boundingVolume']['box'][11],c['boundingVolume']['box'][0]+c['boundingVolume']['box'][3],c['boundingVolume']['box'][1]+c['boundingVolume']['box'][7],c['boundingVolume']['box'][2]+c['boundingVolume']['box'][11]) for c in children2]
json.dump({'asset':{'version':'1.1','tilesetVersion':'city-1'},'geometricError':400,'root':{'transform':Mx,'boundingVolume':bv(merge(rb)),'geometricError':120,'refine':'REPLACE','children':children2}},open(OUT+'/tileset.json','w'))
print(stats)
