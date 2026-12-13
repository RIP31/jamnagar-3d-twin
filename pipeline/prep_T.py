import numpy as np, shapely
from pyproj import Transformer
LON0,LAT0=70.065,22.468
T=Transformer.from_crs('EPSG:4326',f'+proj=aeqd +lat_0={LAT0} +lon_0={LON0} +datum=WGS84 +units=m',always_xy=True)
def P(g): return shapely.transform(g, lambda c: np.c_[T.transform(c[:,0],c[:,1])])
