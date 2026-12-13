import bpy, math, random, sys
random.seed(3)
bpy.ops.wm.read_factory_settings(use_empty=True)
MATS={}
def mat(name,rgb,rough=0.85):
    if name in MATS: return MATS[name]
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*[c**2.2 for c in rgb],1); b.inputs['Roughness'].default_value=rough
    MATS[name]=m; return m
def hexc(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
def setm(o,m):
    o.data.materials.clear(); o.data.materials.append(m); return o
def cyl(r,h,x,y,z0,m,v=32,name=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=h,location=(x,y,z0+h/2)); o=bpy.context.object
    if name:o.name=name
    return setm(o,m)
def cone(r1,r2,h,x,y,z0,m,v=32):
    bpy.ops.mesh.primitive_cone_add(vertices=v,radius1=r1,radius2=r2,depth=h,location=(x,y,z0+h/2)); return setm(bpy.context.object,m)
def box(sx,sy,sz,x,y,z0,m,rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z0+sz/2),rotation=(0,0,rot)); o=bpy.context.object; o.scale=(sx,sy,sz); bpy.ops.object.transform_apply(scale=True); return setm(o,m)
def dome(r,x,y,z0,m,seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=12,radius=r,location=(x,y,z0)); o=bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT'); import bmesh
    bm=bmesh.from_edit_mesh(o.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z< -1e-4],context='VERTS'); bmesh.update_edit_mesh(o.data); bpy.ops.object.mode_set(mode='OBJECT')
    return setm(o,m)
def cut(target,cutter):
    mod=target.modifiers.new('b','BOOLEAN'); mod.operation='DIFFERENCE'; mod.object=cutter; mod.solver='EXACT'
    bpy.context.view_layer.objects.active=target; bpy.ops.object.modifier_apply(modifier='b'); bpy.data.objects.remove(cutter)
def ring(r_out,r_in,h,x,y,z0,m,v=48):
    o=cyl(r_out,h,x,y,z0,m,v); c=cyl(r_in,h+2,x,y,z0-1,m,v); cut(o,c); return o
def arch_cutter(w,h,d,x,y,z0,rot):
    # rectangular + round top
    b=box(w,d,h-w/2,0,0,0,MATS['_c']); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=w/2,depth=d,location=(0,0,h-w/2),rotation=(math.pi/2,0,0)); c=bpy.context.object
    bpy.ops.object.select_all(action='DESELECT'); b.select_set(True); c.select_set(True); bpy.context.view_layer.objects.active=b; bpy.ops.object.join()
    b.rotation_euler=(0,0,rot); b.location=(x,y,z0); bpy.ops.object.transform_apply(location=True,rotation=True); return b
def merlons(r,z,x,y,m,n,s=0.7,h=0.9):
    for i in range(n):
        a=2*math.pi*i/n; box(s,s*0.8,h,x+r*math.cos(a),y+r*math.sin(a),z,m,rot=a)
def tree(x,y,s=1.0):
    if args.get("notrees")=="1": return
    t=cyl(0.25*s,2.2*s,x,y,0,mat('trunk',hexc('#6b4f32')),v=6)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=2.4*s,location=(x,y,3.4*s)); o=bpy.context.object; o.scale=(1,1,0.8); bpy.ops.object.transform_apply(scale=True)
    setm(o,mat('leaf'+str(random.randint(0,2)),hexc(random.choice(['#4f7a3a','#5d8a3f','#44703a']))))
mat('_c',(1,0,0))
args=dict(a.split('=') for a in sys.argv[sys.argv.index('--')+1:])
F=lambda k: float(args[k])
groups={}
def collect(name,objs_before):
    groups[name]=[o for o in bpy.data.objects if o.name not in objs_before]
# ---------- Lakhota Palace ----------
before=set(o.name for o in bpy.data.objects)
fx,fy=F('fx'),F('fy')
sand=mat('sandstone',hexc('#d4ad6a')); sand2=mat('sandstone_light',hexc('#e3c88f')); dark=mat('shadow_stone',hexc('#a8844c'))
cyl(29.5,1.2,fx,fy,-0.2,dark,64)                 # plinth from the water
lower=ring(27,20,7.5,fx,fy,1.0,sand,64)
for i in range(24):                                # arcade arches lower tier
    a=2*math.pi*(i+0.5)/24; cut(lower,arch_cutter(3.0,5.2,10,fx+23.5*math.cos(a),fy+23.5*math.sin(a),1.0,a+math.pi/2))
cyl(27.6,0.5,fx,fy,8.5,sand2,64)                # cornice
merlons(27.2,9.0,fx,fy,sand,64)
upper=ring(19,13,6,fx,fy,8.5,sand2,48)
for i in range(16):
    a=2*math.pi*(i+0.5)/16; cut(upper,arch_cutter(2.4,4.0,8,fx+16*math.cos(a),fy+16*math.sin(a),8.5,a+math.pi/2))
cyl(19.5,0.4,fx,fy,14.5,sand,48); merlons(19.2,14.9,fx,fy,sand,44,s=0.6,h=0.8)
cyl(13,0.3,fx,fy,1.0,mat('courtyard',hexc('#c9b89a')),48)
for i in range(6):                                 # bastions with chhatris
    a=2*math.pi*i/6+0.26; bx,by=fx+27.5*math.cos(a),fy+27.5*math.sin(a)
    cyl(3.6,10.5,bx,by,0.5,sand,24); merlons(3.4,11.0,bx,by,sand,10,s=0.55,h=0.7)
    for k in range(4):
        aa=math.pi/2*k+math.pi/4; cyl(0.22,2.4,bx+1.4*math.cos(aa),by+1.4*math.sin(aa),11.0,sand2,8)
    dome(1.9,bx,by,13.4,sand2)
    cone(0.25,0.0,1.0,bx,by,15.2,sand,8)
for (ox,oy) in [(0,0)]:
    for k in range(4):
        aa=math.pi/2*k; cyl(0.3,3.2,fx+3*math.cos(aa),fy+3*math.sin(aa),14.5,sand2,8)
    dome(3.6,fx,fy,17.7,sand2); cone(0.35,0,1.6,fx,fy,21.2,sand,8)
collect('lakhota',before)
# ---------- Bedi Gate ----------
before=set(o.name for o in bpy.data.objects)
gx,gy,gr=F('gx'),F('gy'),F('grot')
stone=mat('grey_stone',hexc('#77716a')); stone2=mat('grey_stone_light',hexc('#948d84')); white=mat('clock_face',hexc('#f2efe6'),0.4); black=mat('clock_hands',hexc('#202020'))
import mathutils
R=mathutils.Matrix.Rotation(gr,4,'Z')
def L(x,y): v=R@mathutils.Vector((x,y,0)); return gx+v.x,gy+v.y
cx,cy=L(0,0)
body=box(18,10,12,cx,cy,0,stone,rot=gr)
cut(body,arch_cutter(6.5,8.5,14,cx,cy,0,gr+math.pi/2))   # passage along local x (road)
box(18.6,10.6,0.6,cx,cy,12,stone2,rot=gr)
for sx in (-1,1):
    for sy in (-1,1):
        tx,ty=L(8.8*sy,5*sx); cyl(1.9,15,tx,ty,0,stone,8); cyl(2.2,0.5,tx,ty,15,stone2,8); merlons(2.0,15.5,tx,ty,stone,8,s=0.6,h=0.8)
for i in range(-7,8):
    for s in (-1,1):
        mx,my=L(i*1.15,4.8*s); box(0.6,0.5,0.9,mx,my,12.6,stone,rot=gr)
box(6,6,11,cx,cy,12.6,stone,rot=gr); box(6.8,6.8,0.6,cx,cy,23.6,stone2,rot=gr)
for i in range(4):
    a=gr+math.pi/2*i; px,py=cx+3.05*math.cos(a),cy+3.05*math.sin(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=1.6,depth=0.25,location=(px,py,19.5),rotation=(math.pi/2,0,a+math.pi/2)); setm(bpy.context.object,white)
    hx,hy=cx+3.2*math.cos(a),cy+3.2*math.sin(a); box(0.15,0.12,1.2,hx,hy,19.4,black,rot=a)
for k in range(8):
    a=gr+math.pi/4*k; mx,my=cx+3.1*math.cos(a),cy+3.1*math.sin(a); box(0.7,0.7,1.0,mx,my,24.2,stone,rot=a)
cone(2.4,0.3,3.0,cx,cy,24.2,stone2,4)
collect('bedi',before)
# ---------- Town Hall ----------
before=set(o.name for o in bpy.data.objects)
tx,ty,tr=F('tx'),F('ty'),F('tr')
cream=mat('cream_plaster',hexc('#ece1c8')); roof=mat('roof_grey',hexc('#b8ae9c')); grass=mat('grass',hexc('#6f9a4e')); path=mat('path',hexc('#cdbfa6'))
cyl(tr,0.25,tx,ty,0,grass,64)
cyl(7,0.3,tx+tr*0.55,ty-tr*0.25,0,path,6)
hx,hy=tx-6,ty-4
cyl(21,2.0,hx,hy,0,mat('plinth',hexc('#d8cdb4')),8)
cyl(19,10,hx,hy,2.0,cream,8)
for i in range(32):
    a=2*math.pi*i/32; cyl(0.45,8,hx+20.4*math.cos(a),hy+20.4*math.sin(a),2.0,mat('column',hexc('#f6efdf')),8)
cyl(21.2,1.2,hx,hy,10,cream,8)
cone(22,4,6.5,hx,hy,11.2,roof,8)
cyl(4,3,hx,hy,17.7,cream,8); dome(4.2,hx,hy,20.7,roof,16); cone(0.3,0,1.8,hx,hy,24.8,mat('gold',hexc('#c9a23a'),0.35),8)
for i in range(48):
    a=2*math.pi*i/48+random.uniform(-0.04,0.04); rr=random.uniform(30,tr-4); tree(tx+rr*math.cos(a),ty+rr*math.sin(a),random.uniform(0.9,1.4))
collect('townhall',before)
# ---------- Saat Rasta circle ----------
before=set(o.name for o in bpy.data.objects)
sx,sy,sr=F('sx'),F('sy'),F('sr')
cyl(sr,0.35,sx,sy,0,grass,64)
cyl(sr+0.6,0.45,sx,sy,0,mat('kerb',hexc('#d9d2c3')),64)
cyl(sr,0.5,sx,sy,0,grass,64)
cyl(11,0.9,sx,sy,0,mat('basin',hexc('#e8e2d6')),48); cyl(10.2,0.95,sx,sy,0.05,mat('water',hexc('#3f8fbf'),0.1),48)
cyl(3,1.6,sx,sy,0.9,mat('basin',hexc('#e8e2d6')),24); cyl(1.0,6,sx,sy,2.5,mat('column',hexc('#f6efdf')),16)
bpy.ops.mesh.primitive_torus_add(major_radius=1.9,minor_radius=0.25,location=(sx,sy,9.6),rotation=(math.pi/2,0,0.6)); setm(bpy.context.object,mat('gold',hexc('#c9a23a'),0.35))
for i in range(7):
    a=2*math.pi*i/7; cyl(0.35,5,sx+(sr-3)*math.cos(a),sy+(sr-3)*math.sin(a),0.5,mat('lamp',hexc('#3b3b3b')),8)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6,location=(sx+(sr-3)*math.cos(a),sy+(sr-3)*math.sin(a),5.8)); setm(bpy.context.object,mat('lampglass',hexc('#fff3c4'),0.2))
for i in range(16):
    a=2*math.pi*i/16+0.2; rr=random.uniform(15,sr-6); tree(sx+rr*math.cos(a),sy+rr*math.sin(a),random.uniform(0.8,1.2))
collect('saatrasta',before)
if '_c' in bpy.data.materials: pass
for name,objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f"{args['out']}/lm_{name}.glb",export_format='GLB',use_selection=True,export_yup=True,export_apply=True)
print('EXPORTED',list(groups))
