import pyarrow.fs as fs, pyarrow.dataset as ds, pyarrow.compute as pc, pyarrow.parquet as pq, sys, time
s3=fs.S3FileSystem(anonymous=True,region='us-west-2')
R='overturemaps-us-west-2/release/2026-11-18.0/'
W,S,E,N=70.048,22.456,70.082,22.480
def get(theme,typ,cols,out):
    t=time.time()
    d=ds.dataset(R+f'theme={theme}/type={typ}/',filesystem=s3,format='parquet')
    f=(pc.field('bbox','xmin')<E)&(pc.field('bbox','xmax')>W)&(pc.field('bbox','ymin')<N)&(pc.field('bbox','ymax')>S)
    tb=d.to_table(columns=cols,filter=f)
    pq.write_table(tb,out); print(typ,tb.num_rows,time.time()-t,flush=True)
get(sys.argv[1],sys.argv[2],sys.argv[3].split(','),sys.argv[4])
