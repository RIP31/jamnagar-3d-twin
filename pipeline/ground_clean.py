import json, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
from PIL import Image, ImageDraw, ImageFilter
W,S,E,N=70.048,22.456,70.082,22.480
WPX=4096; HPX=int(round(WPX*(N-S)*111320/((E-W)*111320*np.cos(np.radians(22.468)))))
mpp=(E-W)*111320*np.cos(np.radians(22.468))/WPX
print(WPX,HPX,mpp)
scene='S2B_42QXK_20261210_0_L2A'
url=f'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/42/Q/XK/2026/12/{scene}/TCI.tif'
dst=np.zeros((3,HPX,WPX),np.uint8); dt=from_bounds(W,S,E,N,WPX,HPX)
with rasterio.open(url) as src:
    for b in range(3):
        reproject(rasterio.band(src,b+1),dst[b],dst_transform=dt,dst_crs='EPSG:4326',resampling=Resampling.lanczos)
img=Image.fromarray(dst.transpose(1,2,0)).filter(ImageFilter.GaussianBlur(1.2))
a=np.asarray(img).astype(np.float32)
a=(a-a.mean((0,1)))*1.25+a.mean((0,1))*1.02+6; a=np.clip(a,0,255)
img=Image.fromarray(a.astype(np.uint8)).convert('RGBA')
img=img.convert('RGB')
img.save('p2/site/sentinel2.jpg',quality=86,optimize=True)
img.resize((1024,int(1024*HPX/WPX))).save('p2/s2_small.jpg')
