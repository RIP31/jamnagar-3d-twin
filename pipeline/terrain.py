import numpy as np, json
from scipy import ndimage
from shapely.geometry import Polygon, Point
from shapely import prepared
a=np.load('dem.npy').astype(np.float32); t=eval(open('dem.t').read())
dx,x0,dy,y0=t[0],t[2],t[4],t[5]   # dy negative
H,W=a.shape
# DSM -> approximate bare ground: 20th percentile in 7x7 (~210 m) window, then smooth
g=ndimage.percentile_filter(a,20,size=7)
g=ndimage.gaussian_filter(g,2.0)
# lakes from OSM
land=json.load(open('/tmp/work/osm_land.json'))['elements']
lakes=[]
for e in land:
    tg=e.get('tags',{})
    if tg.get('natural')!='water': continue
    geoms=[e['geometry']] if e['type']=='way' and 'geometry' in e else [m['geometry'] for m in e.get('members',[]) if m.get('role')=='outer' and 'geometry' in m]
    for gg in geoms:
        p=Polygon([(q['lon'],q['lat']) for q in gg])
        if not p.is_valid: p=p.buffer(0)
        if p.area>1e-7: lakes.append(p)
# dedupe (relation + way duplicates)
uniq=[]
for p in sorted(lakes,key=lambda p:-p.area):
    if not any(p.intersection(u).area>0.8*p.area for u in uniq): uniq.append(p)
lakes=uniq
print('lakes',len(lakes),[round(p.area*1.1e10) for p in lakes])
lon=x0+(np.arange(W)+0.5)*dx; lat=y0+(np.arange(H)+0.5)*dy
LON,LAT=np.meshgrid(lon,lat)
levels=[]
for p in lakes:
    pp=prepared.prep(p); m=np.array([[pp.contains(Point(LON[r,c],LAT[r,c])) for c in range(W)] for r in range(H)]) if False else None
from matplotlib.path import Path
mask_all=np.zeros_like(a,bool); lake_info=[]
for p in lakes:
    m=Path(np.array(p.exterior.coords)).contains_points(np.c_[LON.ravel(),LAT.ravel()]).reshape(H,W)
    lvl=float(np.percentile(a[m],15)) if m.sum()>3 else float(np.median(g[m]))
    lake_info.append(dict(level=round(lvl,2),coords=[list(c) for c in p.exterior.coords]))
    # carve bed below the surface, blend edges
    g[m]=np.minimum(g[m],lvl-2.0); mask_all|=m
    print('lake level',lvl,m.sum())
g=np.where(mask_all,g,ndimage.gaussian_filter(g,0.6))
meta=dict(west=x0,north=y0,dx=dx,dy=dy,width=W,height=H,source='Copernicus GLO-30 DSM, 20th-percentile filter (210 m) + Gaussian smoothing to approximate bare ground',min=float(g.min()),max=float(g.max()))
g.astype('<f4').tofile('terrain.bin'); json.dump(meta,open('terrain_meta.json','w')); json.dump(lake_info,open('lakes.json','w'))
np.save('terrain.npy',g); print(meta)
