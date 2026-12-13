import json,subprocess,time,sys,os
URL='https://maps.mail.ru/osm/tools/overpass/api/interpreter'
parts={'bld':'way["building"](BB);relation["building"](BB);',
 'poi':'node["amenity"](BB);node["shop"](BB);node["tourism"](BB);node["historic"](BB);node["office"](BB);node["craft"](BB);node["leisure"](BB);',
 'road':'way["highway"](BB);',
 'land':'way["landuse"](BB);relation["landuse"](BB);way["leisure"](BB);relation["leisure"](BB);way["natural"](BB);relation["natural"](BB);way["water"](BB);relation["water"](BB);way["amenity"](BB);relation["amenity"](BB);way["man_made"](BB);way["waterway"](BB);'}
def fetch(body,bb,depth=0):
    s,w,n,e=bb
    qq=f'[out:json][timeout:180];({body.replace("BB",f"{s},{w},{n},{e}")});out geom;'
    for a in range(3):
        r=subprocess.run(['curl','-s','-m','200','-G',URL,'--data-urlencode','data='+qq],capture_output=True)
        try: return json.loads(r.stdout)['elements']
        except: time.sleep(10)
    if depth>2: raise SystemExit(f'FAIL {bb}')
    ms,mw=(s+n)/2,(w+e)/2; out=[]
    for b in [(s,w,ms,mw),(s,mw,ms,e),(ms,w,n,mw),(ms,mw,n,e)]: out+=fetch(body,b,depth+1)
    return out
W,S,E,N=70.00,22.41,70.12,22.52
for k in sys.argv[1:]:
    if os.path.exists(f'osm_{k}.json'): continue
    els={}
    for i in range(3):
        for j in range(2):
            x0=W+i*0.04; y0=S+j*0.055
            for e in fetch(parts[k],(y0,x0,y0+0.055,x0+0.04)): els[(e['type'],e['id'])]=e
    json.dump({'elements':list(els.values())},open(f'osm_{k}.json','w'))
    print(k,len(els),flush=True)
