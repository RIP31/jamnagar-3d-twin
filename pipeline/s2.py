import rasterio, numpy as np, sys
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
W,S,E,N=70.048,22.456,70.082,22.480
for scene in sys.argv[1:]:
    url=f'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/42/Q/XK/{scene[:4]}/{scene[4:6]}/'
    import re
    name=sys.argv[0]
for name in sys.argv[1:]:
    d=name.split('_')[2]
    url=f'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/42/Q/XK/{d[:4]}/{int(d[4:6])}/{name}/TCI.tif'
    with rasterio.open(url) as src:
        b=transform_bounds('EPSG:4326',src.crs,W,S,E,N)
        win=from_bounds(*b,transform=src.transform)
        a=src.read(window=win)
        print(name,a.shape,a.mean(),(a.mean(0)>200).mean(),(a.sum(0)==0).mean(),flush=True)
        np.save(name+'.npy',a); open(name+'.b','w').write(repr((b,str(src.crs))))
