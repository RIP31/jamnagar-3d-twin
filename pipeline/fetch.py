import rasterio, numpy as np
from rasterio.windows import from_bounds
def grab(url,b,out):
    with rasterio.open(url) as s:
        w=from_bounds(*b,transform=s.transform); a=s.read(1,window=w); t=s.window_transform(w)
        print(out,a.shape,a.dtype,np.nanmin(a),np.nanmax(a),s.crs)
        np.save(out,a); open(out+'.t','w').write(repr(tuple(t)[:6]))
grab('https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/Copernicus_DSM_COG_10_N22_00_E070_00_DEM/Copernicus_DSM_COG_10_N22_00_E070_00_DEM.tif',(70.00,22.42,70.13,22.52),'dem')
grab('https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N21E069_Map.tif',(70.045,22.453,70.085,22.483),'wc')
