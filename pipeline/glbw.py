import json, struct, numpy as np
class GLB:
    def __init__(s): s.bin=bytearray(); s.bv=[]; s.acc=[]; s.g={'asset':{'version':'2.0','generator':'jamnagar-twin'},'buffers':[],'bufferViews':s.bv,'accessors':s.acc,'meshes':[],'nodes':[],'scenes':[{'nodes':[]}],'scene':0,'materials':[]}
    def view(s,data,target=None):
        while len(s.bin)%8: s.bin.append(0)
        o=len(s.bin); s.bin+=data; v={'buffer':0,'byteOffset':o,'byteLength':len(data)}
        if target: v['target']=target
        s.bv.append(v); return len(s.bv)-1
    def accessor(s,arr,ctype,typ,target=None,minmax=False):
        arr=np.ascontiguousarray(arr); bv=s.view(arr.tobytes(),target)
        a={'bufferView':bv,'componentType':ctype,'count':int(arr.shape[0]),'type':typ}
        if minmax: a['min']=arr.min(0).tolist(); a['max']=arr.max(0).tolist()
        s.acc.append(a); return len(s.acc)-1
    def material(s,rgba,rough=0.9,metal=0.0,double=False,name=''):
        s.g['materials'].append({'name':name,'pbrMetallicRoughness':{'baseColorFactor':list(rgba),'metallicFactor':metal,'roughnessFactor':rough},'doubleSided':double}); return len(s.g['materials'])-1
    def mesh(s,pos,nrm,idx,mat,extra_attr=None,prim_ext=None,color=None):
        attrs={'POSITION':s.accessor(pos.astype(np.float32),5126,'VEC3',34962,True),'NORMAL':s.accessor(nrm.astype(np.float32),5126,'VEC3',34962)}
        if color is not None: attrs['COLOR_0']=s.accessor(color.astype(np.float32),5126,'VEC3',34962)
        if extra_attr:
            for k,(arr,ct) in extra_attr.items(): attrs[k]=s.accessor(arr,ct,'SCALAR',34962)
        big=idx.max()>65000
        ia=s.accessor(idx.astype(np.uint32 if big else np.uint16),5125 if big else 5123,'SCALAR',34963)
        p={'attributes':attrs,'indices':ia,'material':mat,'mode':4}
        if prim_ext: p['extensions']=prim_ext
        s.g['meshes'].append({'primitives':[p]}); s.g['nodes'].append({'mesh':len(s.g['meshes'])-1}); s.g['scenes'][0]['nodes'].append(len(s.g['nodes'])-1)
    def save(s,fn):
        while len(s.bin)%4: s.bin.append(0)
        s.g['buffers']=[{'byteLength':len(s.bin)}]
        j=json.dumps(s.g,separators=(',',':')).encode()
        while len(j)%4: j+=b' '
        out=struct.pack('<III',0x46546C67,2,12+8+len(j)+8+len(s.bin))+struct.pack('<II',len(j),0x4E4F534A)+j+struct.pack('<II',len(s.bin),0x004E4942)+bytes(s.bin)
        open(fn,'wb').write(out)
