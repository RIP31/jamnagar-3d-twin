import numpy as np, json
_g=np.load('/tmp/work/p2/terrain.npy'); _m=json.load(open('/tmp/work/p2/terrain_meta.json'))
def h(lon,lat):
    fx=(np.asarray(lon)-_m['west'])/_m['dx']-0.5; fy=(np.asarray(lat)-_m['north'])/_m['dy']-0.5
    fx=np.clip(fx,0,_m['width']-1.001); fy=np.clip(fy,0,_m['height']-1.001)
    x0=np.floor(fx).astype(int); y0=np.floor(fy).astype(int); tx=fx-x0; ty=fy-y0
    a=_g[y0,x0];b=_g[y0,x0+1];c=_g[y0+1,x0];d=_g[y0+1,x0+1]
    return a*(1-tx)*(1-ty)+b*tx*(1-ty)+c*(1-tx)*ty+d*tx*ty
