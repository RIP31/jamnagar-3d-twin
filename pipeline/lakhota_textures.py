# Procedural PBR textures for the Lakhota Palace model (run with the bpy venv python, needs Pillow + numpy).
# Writes tileable base-colour and normal maps: ashlar stone facing and lime plaster.
import sys, numpy as np
from PIL import Image
out=sys.argv[1]; rng=np.random.default_rng(7)
def noise(n,scale,oct=4):
    acc=np.zeros((n,n),np.float32); amp=1.0
    for o in range(oct):
        s=max(2,int(scale*2**o)); g=rng.random((s,s)).astype(np.float32)
        g=np.kron(g,np.ones((n//s+1,n//s+1),np.float32))[:n,:n]
        # cheap smoothing
        for _ in range(2): g=(g+np.roll(g,1,0)+np.roll(g,1,1)+np.roll(np.roll(g,1,0),1,1))/4
        acc+=g*amp; amp*=0.5
    acc-=acc.min(); return acc/acc.max()
def normal_from_height(h,strength):
    dx=(np.roll(h,-1,1)-np.roll(h,1,1))*strength; dy=(np.roll(h,-1,0)-np.roll(h,1,0))*strength
    n=np.dstack([-dx,dy,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True)
    return Image.fromarray(((n*0.5+0.5)*255).astype(np.uint8))
N=512
# ---- ashlar stone: 4 courses x 2 blocks per tile (tile = 2 m), staggered joints
y,x=np.mgrid[0:N,0:N]; course=N//4; row=y//course; xs=(x+(row%2)*(N//4))%N; blk=N//2
mort=((y%course)<5)|((xs%blk)<5)
seed=(row*7+xs//blk)%13
tone=0.88+0.12*(seed/12.0)
n1=noise(N,8)
base=np.array([0.78,0.62,0.42],np.float32)            # warm sandstone
col=base[None,None,:]*(tone*(0.85+0.3*n1))[...,None]
col[mort]=np.array([0.62,0.56,0.47])
Image.fromarray((np.clip(col,0,1)*255).astype(np.uint8)).save(out+'/stone_basecolor.jpg',quality=88)
h=np.where(mort,0.0,1.0)*0.8+n1*0.2
normal_from_height(h.astype(np.float32),2.0).save(out+'/stone_normal.jpg',quality=90)
# ---- lime plaster: soft mottling, faint streaks
p=noise(N,4,5); st=noise(N,16,2)
base=np.array([0.93,0.87,0.74],np.float32)              # cream
col=base[None,None,:]*(0.92+0.1*p+0.03*st)[...,None]
Image.fromarray((np.clip(col,0,1)*255).astype(np.uint8)).save(out+'/plaster_basecolor.jpg',quality=88)
normal_from_height((p*0.6+st*0.4).astype(np.float32),0.8).save(out+'/plaster_normal.jpg',quality=90)
print('textures ok')
