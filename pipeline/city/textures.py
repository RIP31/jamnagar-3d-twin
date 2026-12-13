# Procedural facade/roof textures (base colour). Near-white plaster so per-building vertex colour tints it.
import numpy as np, random
from PIL import Image, ImageDraw, ImageFilter
rng=np.random.default_rng(7); random.seed(7)
OUT='/tmp/city/tex/'
def noise(w,h,scale,amp):
    n=rng.normal(0,1,(h//scale+2,w//scale+2))
    im=Image.fromarray(((n-n.min())/(n.max()-n.min())*255).astype(np.uint8)).resize((w,h),Image.BICUBIC)
    return (np.asarray(im,np.float32)/255-0.5)*amp
def plaster(w,h,base=(236,232,224),grain=10,stains=True):
    a=np.zeros((h,w,3),np.float32)+np.array(base,np.float32)
    n=noise(w,h,4,grain)+noise(w,h,32,grain*1.4)+rng.normal(0,3,(h,w))
    a+=n[...,None]
    if stains:  # monsoon streaks: darker vertical runs from the top
        for _ in range(w//18):
            x=rng.integers(0,w); ww=rng.integers(3,12); ln=rng.integers(h//6,h); d=rng.uniform(6,22)
            prof=np.linspace(1,0,ln)[:,None]*d
            a[:ln,max(0,x-ww//2):x+ww//2]-=prof[:, :1, None] if False else prof[:,None]
    return a
def save(a,name,q=88):
    Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(OUT+name+'.jpg',quality=q,optimize=True)
def window(d,x0,y0,x1,y1,frame=(70,64,58),glass=(58,72,84),grille=True,shutter=None,bars=4):
    d.rectangle([x0-4,y0-4,x1+4,y1+4],fill=(214,208,198))          # plaster surround
    d.rectangle([x0,y0,x1,y1],fill=frame)
    gx0,gy0,gx1,gy1=x0+4,y0+4,x1-4,y1-4
    for yy in range(gy0,gy1):  # glass with sky reflection gradient
        t=(yy-gy0)/max(1,gy1-gy0); c=tuple(int(glass[k]*(0.75+0.5*t)) for k in range(3)); d.line([gx0,yy,gx1,yy],fill=c)
    mx=(gx0+gx1)//2; d.line([mx,gy0,mx,gy1],fill=frame,width=3)
    if grille:
        for i in range(1,bars+1):
            xx=gx0+(gx1-gx0)*i//(bars+1); d.line([xx,gy0,xx,gy1],fill=(40,40,40),width=2)
        for yy in range(gy0+10,gy1,14): d.line([gx0,yy,gx1,yy],fill=(45,45,45),width=1)
def chajja(d,x0,x1,y,depth=10):
    d.rectangle([x0,y,x1,y+5],fill=(200,194,184)); d.rectangle([x0,y+5,x1,y+5+depth],fill=(120,114,106))  # slab edge + shadow
def facade(name,base,win_w,win_h,win_y,bays=2,grille=True,balcony=False,ledge=True,door=False,stains=True,glass=(58,72,84),frame=(70,64,58),arch=False):
    W,H=512,256; a=plaster(W,H,base,stains=stains); im=Image.fromarray(np.clip(a,0,255).astype(np.uint8)); d=ImageDraw.Draw(im)
    bw=W//bays
    for b in range(bays):
        cx=b*bw+bw//2; x0=cx-win_w//2; x1=cx+win_w//2; y0=win_y; y1=win_y+win_h
        if door and b==0: d.rectangle([cx-34,80,cx+34,H-6],fill=(96,70,48)); d.rectangle([cx-30,84,cx+30,H-10],fill=(120,88,58)); continue
        if arch: d.pieslice([x0,y0-win_w//2,x1,y0+win_w//2],180,360,fill=(70,64,58))
        window(d,x0,y0,x1,y1,frame,glass,grille)
        if ledge: chajja(d,x0-22,x1+22,y0-22)
        if balcony and b%2==1:
            d.rectangle([x0-30,y1-4,x1+30,y1+6],fill=(190,184,174))
            for xx in range(x0-28,x1+30,9): d.line([xx,y1-50,xx,y1-4],fill=(60,60,62),width=2)
            d.line([x0-30,y1-50,x1+30,y1-50],fill=(60,60,62),width=4)
    d.rectangle([0,H-6,W,H],fill=(196,190,180))   # floor band
    im=im.filter(ImageFilter.GaussianBlur(0.6)); im.save(OUT+name+'.jpg',quality=88,optimize=True)
facade('f_apartment',(238,234,226),118,120,70,balcony=True)
facade('f_house',(236,230,218),104,112,78)
facade('f_old',(232,222,200),70,110,72,bays=2,ledge=True,arch=True,frame=(84,60,40),glass=(48,52,58))
facade('f_commercial',(232,232,230),160,118,66,grille=False,glass=(70,92,110))
facade('f_institution',(236,232,222),150,104,78,grille=True,glass=(62,78,90))
facade('f_industrial',(210,210,206),140,48,40,grille=True,ledge=False,glass=(80,90,96))
facade('f_temple',(246,242,234),56,90,90,bays=2,grille=False,ledge=False,arch=True,stains=False,frame=(150,120,80),glass=(70,60,50))
# ground-floor shopfront: rolling shutters, sign band
W,H=512,256; a=plaster(W,H,(228,226,222)); im=Image.fromarray(np.clip(a,0,255).astype(np.uint8)); d=ImageDraw.Draw(im)
signs=[(176,46,40),(28,92,160),(220,170,40),(30,120,70),(150,40,110),(230,110,30)]
for b in range(2):
    x0=b*256+10; x1=x0+236
    d.rectangle([x0,24,x1,66],fill=signs[b*3%6]); d.rectangle([x0+12,36,x1-12,54],fill=(245,240,230))
    for yy in range(80,H-8,6): d.line([x0+6,yy,x1-6,yy],fill=(150,150,152) if (yy//6)%2 else (128,128,130),width=3)
    d.rectangle([x0+6,74,x1-6,80],fill=(90,90,92))
im=im.filter(ImageFilter.GaussianBlur(0.5)); im.save(OUT+'f_shop.jpg',quality=88,optimize=True)
# roof terrace concrete with tar patches and joints
W=H=512; a=plaster(W,H,(196,192,184),grain=16,stains=False)
for _ in range(14):
    x,y=rng.integers(0,W,2); r=rng.integers(20,90); yy,xx=np.ogrid[:H,:W]; m=((xx-x)**2+(yy-y)**2)<r*r; a[m]-=rng.uniform(8,30)
for k in range(0,W,128): a[:,k:k+2]-=25; a[k:k+2,:]-=25
save(a,'roof')
save(plaster(256,256,(234,230,222),stains=False),'plain')
save(plaster(256,256,(150,152,156),grain=8,stains=False),'metal')
print('ok')
