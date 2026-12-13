# Lakhota Palace, Jamnagar: detailed Blender (bpy) model built from photo reference (Dec 2026).
# Modelled by hand from two night photos taken from the lake shore plus the top-down imagery trace
# in landmarks2.py. NOT photogrammetry: proportions and heights are estimates.
#
# Run:  python lakhota_palace_bpy.py -- out=<dir> tex=<texture dir> fx=470.53 fy=-364.52
# (fx, fy = palace centre in the twin's local metres, same values as the previous landmarks_bpy.py model;
#  z = 0 is the tile base, 14.3 m ellipsoid, lake surface about +0.2 m)
#
# Parts, local metres from the palace centre (x east, y north):
#  - stone plinth r 29.5 rising from the water, with uplight niches
#  - round two-storey palace ring r 27.5 (20-sided so it reads as straight facade runs), arched windows,
#    string course, cornice and a pierced parapet; courtyard inside
#  - tall cupola tower west of centre: plain shaft, open loggia with three arches a side, upper stage with
#    small arched windows, balustrade, corner domelets, central dome and a mast with a crossbar
#  - east tower over the causeway root, topped by an open arched pavilion
#  - 9-arch causeway east to the round stone-faced bastion (r 11, traced from imagery)
#  - white tiered pedestal on the bastion with a bronze horse-and-rider statue
import bpy, bmesh, math, sys, os
args=dict(a.split('=',1) for a in sys.argv[sys.argv.index('--')+1:])
FX,FY=float(args.get('fx',470.53)),float(args.get('fy',-364.52)); OUT=args['out']; TEX=args['tex']
bpy.ops.wm.read_factory_settings(use_empty=True)
WATER=0.2

# ---------------- materials (PBR, metallic-roughness) ----------------
MATS={}
def lin(h):
    h=h.lstrip('#'); return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))
def mat(name,hexcol,rough=0.85,metal=0.0,tex=None,emit=None,uvscale=1.0):
    if name in MATS: return MATS[name]
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*lin(hexcol),1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if tex:
        im=bpy.data.images.load(os.path.join(TEX,tex+'_basecolor.jpg')); t=nt.nodes.new('ShaderNodeTexImage'); t.image=im
        nt.links.new(t.outputs['Color'],b.inputs['Base Color'])
        nim=bpy.data.images.load(os.path.join(TEX,tex+'_normal.jpg')); nim.colorspace_settings.name='Non-Color'
        tn=nt.nodes.new('ShaderNodeTexImage'); tn.image=nim; nm=nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value=0.8
        nt.links.new(tn.outputs['Color'],nm.inputs['Color']); nt.links.new(nm.outputs['Normal'],b.inputs['Normal'])
    if emit:
        b.inputs['Emission Color'].default_value=(*lin(emit),1); b.inputs['Emission Strength'].default_value=1.0
    m['uvscale']=uvscale; MATS[name]=m; return m
STONE=mat('ashlar_stone','#ffffff',0.9,tex='stone',uvscale=2.0)          # bastion, plinth, piers
PLASTER=mat('lime_plaster_cream','#ffffff',0.8,tex='plaster',uvscale=4.0) # palace walls
TRIM=mat('sandstone_trim','#e6cf9c',0.75)                                  # cornices, parapets, sills
WARM=mat('warm_sandstone','#d9b77d',0.85)                                  # accents, column shafts
GLASS=mat('window_shadow','#2a2621',0.35)                                  # window/door recesses
WHITE=mat('white_marble_plaster','#f4f1ea',0.55)                           # statue pedestal
BRONZE=mat('bronze','#6e4a2c',0.45,metal=0.85)                             # statue, mast
INNER=mat('loggia_interior','#8f7659',0.9)                               # shaded walls seen through open arches
LAMP=mat('uplight','#ffd9a0',0.4,emit='#ffb860')                           # small uplight fittings

# ---------------- primitive helpers ----------------
def setm(o,m): o.data.materials.clear(); o.data.materials.append(m); return o
def box(sx,sy,sz,x,y,z0,m,rot=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z0+sz/2),rotation=(0,0,rot)); o=bpy.context.object
    o.scale=(sx,sy,sz); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return setm(o,m)
def cyl(r,h,x,y,z0,m,v=24,rot=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=h,location=(x,y,z0+h/2),rotation=(0,0,rot)); return setm(bpy.context.object,m)
def cone(r1,r2,h,x,y,z0,m,v=24,rot=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=v,radius1=r1,radius2=r2,depth=h,location=(x,y,z0+h/2),rotation=(0,0,rot)); return setm(bpy.context.object,m)
def dome(r,x,y,z0,m,seg=20,rings=8,sz=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=rings*2,radius=r,location=(x,y,z0)); o=bpy.context.object
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z<-1e-4],context='VERTS')
    for v in bm.verts: v.co.z*=sz
    bm.to_mesh(o.data); bm.free(); return setm(o,m)
def sphere(r,x,y,z,m,sx=1,sy=1,sz=1,seg=12,rot=(0,0,0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=max(6,seg//2),radius=r,location=(x,y,z),rotation=rot); o=bpy.context.object
    o.scale=(sx,sy,sz); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return setm(o,m)
def rod(p0,p1,r,m,v=8):
    import mathutils
    a=mathutils.Vector(p0); b=mathutils.Vector(p1); d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=d.length,location=(a+b)/2); o=bpy.context.object
    o.rotation_mode='QUATERNION'; o.rotation_quaternion=d.to_track_quat('Z','Y'); return setm(o,m)
def cut(target,cutter):
    mod=target.modifiers.new('b','BOOLEAN'); mod.operation='DIFFERENCE'; mod.object=cutter; mod.solver='EXACT'; mod.use_self=True
    bpy.context.view_layer.objects.active=target; bpy.ops.object.modifier_apply(modifier='b'); bpy.data.objects.remove(cutter)
def arch_cutter(w,h,d,x,y,z0,rot):
    """Round-headed arch opening: w wide, h tall to the crown, d deep, rotated so depth runs along local y."""
    o=box(w,d,h-w/2,0,0,0,GLASS)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=w/2,depth=d,location=(0,0,h-w/2),rotation=(math.pi/2,0,0)); c=bpy.context.object
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); c.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)   # base of the opening at z=0
    o.rotation_euler=(0,0,rot); o.location=(x,y,z0); bpy.ops.object.transform_apply(location=True,rotation=True,scale=True); return o
def arch_window(w,h,x,y,z0,rot,depth=0.12,hood=True):
    """Window read as a dark arched recess on a facade, with sill and a hood moulding. rot = facade normal angle."""
    nx,ny=math.cos(rot),math.sin(rot); tr=rot+math.pi/2
    box(w,depth,h-w/2,x,y,z0,GLASS,rot=tr)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=w/2,depth=depth,location=(x,y,z0+h-w/2),rotation=(math.pi/2,0,tr)); setm(bpy.context.object,GLASS)
    box(w+0.35,0.28,0.14,x+nx*0.1,y+ny*0.1,z0-0.14,TRIM,rot=tr)                     # sill
    if hood:
        bpy.ops.mesh.primitive_torus_add(major_radius=w/2+0.12,minor_radius=0.07,major_segments=16,minor_segments=4,location=(x+nx*0.04,y+ny*0.04,z0+h-w/2),rotation=(math.pi/2,0,tr))
        o=bpy.context.object; bm=bmesh.new(); bm.from_mesh(o.data)
        # keep the upper half of the ring only (the hood)
        bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.y< -0.01],context='VERTS'); bm.to_mesh(o.data); bm.free(); setm(o,TRIM)
def baluster_run(p0,p1,z0,h,m,rail=TRIM,spacing=0.45,post=0.14,cap=0.22):
    """Pierced parapet: small posts between a plinth strip and a cap rail."""
    dx,dy=p1[0]-p0[0],p1[1]-p0[1]; L=math.hypot(dx,dy); a=math.atan2(dy,dx); n=max(1,int(L/spacing))
    cx,cy=(p0[0]+p1[0])/2,(p0[1]+p1[1])/2
    box(L,cap,0.12,cx,cy,z0,rail,rot=a); box(L+0.05,cap+0.04,0.12,cx,cy,z0+h-0.12,rail,rot=a)
    for i in range(n):
        t=(i+0.5)/n; box(post,post,h-0.24,p0[0]+dx*t,p0[1]+dy*t,z0+0.12,m,rot=a)
def arcade(cx,cy,w,h,z0,n,aw,ah,m=None,t=0.7):
    """Open arcade on a square plan: four slabs, each pierced by n round-headed arches (cut one slab at a time)."""
    m=m or PLASTER
    for k,a in enumerate((0,math.pi/2,math.pi,3*math.pi/2)):
        nx,ny=math.cos(a),math.sin(a); L=w if k%2 else w-2*t
        sl=box(L,t,h,cx+nx*(w/2-t/2),cy+ny*(w/2-t/2),z0,m,rot=a+math.pi/2)
        sp=(L-0.0)/n
        for i in range(n):
            off=-L/2+sp*(i+0.5); px,py=cx+nx*(w/2-t/2)+(-ny)*off,cy+ny*(w/2-t/2)+nx*off
            cut(sl,arch_cutter(aw,ah,t+1.0,px,py,z0-0.01,a+math.pi/2))
def polygon(r,n,off=0.0): return [(r*math.cos(off+2*math.pi*i/n),r*math.sin(off+2*math.pi*i/n)) for i in range(n)]

# ================= 1. plinth rising from the water =================
NS=20; OFF=math.pi/NS                      # 20-sided plan, a facet faces due south/east
plinth=cone(30.2,29.5,2.6,0,0,-1.2,STONE,v=NS,rot=OFF)        # slightly battered stone base
cyl(29.7,0.25,0,0,1.4,TRIM,v=NS,rot=OFF)               # coping
for (x,y) in polygon(29.6,40,OFF/2):                           # uplight fittings along the base (seen lit in the photos)
    a=math.atan2(y,x); box(0.35,0.25,0.25,x,y,0.45,LAMP,rot=a+math.pi/2)
for i in range(NS):                                             # pierced parapet on the terrace edge
    a0=OFF+2*math.pi*i/NS; a1=a0+2*math.pi/NS
    if abs(math.atan2(math.sin((a0+a1)/2),math.cos((a0+a1)/2)))<0.2: continue   # causeway lands here
    baluster_run((29.35*math.cos(a0),29.35*math.sin(a0)),(29.35*math.cos(a1),29.35*math.sin(a1)),1.65,0.9,TRIM,spacing=0.5)

# ================= 2. two-storey palace ring =================
R_OUT,R_IN,Z0,ZTOP=27.5,21.0,1.65,12.4
ring=cyl(R_OUT,ZTOP-Z0,0,0,Z0,PLASTER,v=NS,rot=OFF)
cut(ring,cyl(R_IN,ZTOP-Z0+2,0,0,Z0+0.5,PLASTER,v=NS,rot=OFF))    # courtyard (ring keeps a 0.5 m floor slab)
cyl(R_IN+0.2,0.12,0,0,Z0+0.45,mat('courtyard_paving','#cdbb98',0.9),v=NS,rot=OFF)
apo=R_OUT*math.cos(math.pi/NS)                                  # facade distance of each straight facet
seg_len=2*R_OUT*math.sin(math.pi/NS)
for i in range(NS):
    a=OFF+2*math.pi*i/NS+math.pi/NS                             # facet normal
    cx,cy=apo*math.cos(a),apo*math.sin(a); tr=a+math.pi/2
    box(seg_len+0.3,0.35,0.3,cx,cy,6.9,TRIM,rot=tr)             # string course between storeys
    box(seg_len+0.5,0.6,0.45,cx,cy,ZTOP-0.45,TRIM,rot=tr)       # cornice
    box(seg_len+0.2,0.25,0.5,cx,cy,Z0,WARM,rot=tr)              # base moulding
    if abs(math.degrees((a+math.pi)%(2*math.pi)-math.pi))<12: continue   # east facet is covered by the east tower
    for k in (-1,1):
        px,py=cx+math.cos(tr)*k*1.7+math.cos(a)*0.02,cy+math.sin(tr)*k*1.7+math.sin(a)*0.02
        arch_window(0.9,1.9,px,py,3.4,a)                         # ground floor: small arched windows
        arch_window(1.1,2.4,px,py,8.3,a)                         # upper floor
    # pierced parapet over the cornice
    p0=(R_OUT*math.cos(a-math.pi/NS)*0.985,R_OUT*math.sin(a-math.pi/NS)*0.985); p1=(R_OUT*math.cos(a+math.pi/NS)*0.985,R_OUT*math.sin(a+math.pi/NS)*0.985)
    baluster_run(p0,p1,ZTOP,0.95,TRIM)
for (x,y) in polygon(R_OUT*0.985,NS,OFF):                       # finials at each facet corner
    cyl(0.28,1.3,x,y,ZTOP,WARM,v=8); cone(0.3,0.0,0.6,x,y,ZTOP+1.3,TRIM,v=8)
# main entrance from the north and south walkways (bridges to the shore come in from NNE and SSW)
for ang in (math.radians(68),math.radians(248)):
    x,y=apo*math.cos(ang),apo*math.sin(ang); box(3.2,0.8,4.4,x,y,Z0,TRIM,rot=ang+math.pi/2); box(2.0,0.9,3.2,x*1.002,y*1.002,Z0,GLASS,rot=ang+math.pi/2)

# inner hall across the courtyard (top-down imagery shows a long block inside the ring)
HX0,HX1,HY=-2.5,15.0,6.5
box(HX1-HX0,2*HY,ZTOP-1.2-Z0,(HX0+HX1)/2,0,Z0,PLASTER)
box(HX1-HX0+0.6,2*HY+0.6,0.4,(HX0+HX1)/2,0,ZTOP-1.2,TRIM)
for (p0,p1) in [((HX0,-HY),(HX1,-HY)),((HX1,-HY),(HX1,HY)),((HX1,HY),(HX0,HY))]:
    baluster_run(p0,p1,ZTOP-0.8,0.8,TRIM,spacing=0.4)
for k in range(5):
    x=HX0+1.8+k*3.4
    for s_ in (-1,1):
        a=math.pi/2*s_; arch_window(1.0,2.2,x,s_*(HY+0.02),3.2,a); arch_window(1.0,2.2,x,s_*(HY+0.02),7.4,a)

# ================= 3. cupola tower (west of centre) =================
TX,TY=-8.5,-3.0
shaft=box(12,12,ZTOP+1.2-Z0,TX,TY,Z0,PLASTER)
for a in (0,math.pi/2,math.pi,3*math.pi/2):                     # small windows on the shaft above the ring roof
    nx,ny=math.cos(a),math.sin(a); arch_window(0.9,1.6,TX+nx*6.02,TY+ny*6.02,10.2,a,hood=False)
box(12.8,12.8,0.45,TX,TY,ZTOP+1.2,TRIM)                          # cornice under the loggia
L0,L1=ZTOP+1.65,ZTOP+6.9                                         # open loggia: three arches a side
arcade(TX,TY,11.6,L1-L0,L0,3,2.4,4.2)
box(6.0,6.0,L1-L0,TX,TY,L0,INNER)                            # inner room behind the open arches
for a in (0,math.pi/2,math.pi,3*math.pi/2): arch_window(1.1,2.6,TX+3.02*math.cos(a),TY+3.02*math.sin(a),L0+0.3,a,hood=False)
box(12.3,12.3,0.5,TX,TY,L1,TRIM)                               # loggia cornice
U0,U1=L1+0.5,L1+3.9                                            # upper stage with small arched windows
box(10.2,10.2,U1-U0,TX,TY,U0,PLASTER)
for a in (0,math.pi/2,math.pi,3*math.pi/2):
    nx,ny=math.cos(a),math.sin(a); tx_,ty_=-ny,nx
    for k in (-3.0,-1.0,1.0,3.0): arch_window(0.7,1.7,TX+nx*5.11+tx_*k,TY+ny*5.11+ty_*k,U0+0.8,a,hood=False)
box(11.0,11.0,0.45,TX,TY,U1,TRIM)
for (x0,y0,x1,y1) in [(-5.3,-5.3,5.3,-5.3),(5.3,-5.3,5.3,5.3),(5.3,5.3,-5.3,5.3),(-5.3,5.3,-5.3,-5.3)]:
    baluster_run((TX+x0,TY+y0),(TX+x1,TY+y1),U1+0.4,0.85,TRIM,spacing=0.35)
for sx in (-1,1):
    for sy in (-1,1):                                           # corner domelets (chhatri tops)
        cx,cy=TX+sx*5.0,TY+sy*5.0
        cyl(0.55,1.2,cx,cy,U1+0.4,WARM,v=10); dome(0.75,cx,cy,U1+1.6,PLASTER,seg=12,rings=5,sz=1.2); cone(0.08,0,0.5,cx,cy,U1+2.45,BRONZE,v=6)
cyl(3.4,0.9,TX,TY,U1+0.4,PLASTER,v=24)                         # drum
dome(3.4,TX,TY,U1+1.3,PLASTER,seg=24,rings=8,sz=0.9)           # central cupola
for i in range(12):                                             # dome ribs
    a=2*math.pi*i/12; rod((TX+3.45*math.cos(a),TY+3.45*math.sin(a),U1+1.3),(TX+0.3*math.cos(a),TY+0.3*math.sin(a),U1+1.3+3.0),0.07,TRIM,v=4)
TOP=U1+1.3+3.05
cyl(0.35,0.5,TX,TY,TOP-0.05,TRIM,v=10)
rod((TX,TY,TOP+0.4),(TX,TY,TOP+4.6),0.09,BRONZE)               # mast with a crossbar (reads as a cross from the shore)
rod((TX-0.9,TY,TOP+3.5),(TX+0.9,TY,TOP+3.5),0.06,BRONZE)
sphere(0.2,TX,TY,TOP+4.65,BRONZE)

# ================= 4. east tower with open arched pavilion =================
EX,EY=24.6,0.0
et=box(8.0,8.0,14.8-Z0,EX,EY,Z0,PLASTER)
for a in (0,-math.pi/2,math.pi/2):
    nx,ny=math.cos(a),math.sin(a); tx_,ty_=-ny,nx
    for k in (-1.8,1.8):
        arch_window(0.9,1.9,EX+nx*4.02+tx_*k,EY+ny*4.02+ty_*k,3.4,a)
        arch_window(1.0,2.4,EX+nx*4.02+tx_*k,EY+ny*4.02+ty_*k,8.3,a)
        arch_window(0.8,1.6,EX+nx*4.02+tx_*k,EY+ny*4.02+ty_*k,12.4,a,hood=False)
box(2.0,0.5,3.0,EX,EY-4.05,Z0,GLASS)                            # south door towards the jetty landing
box(8.8,8.8,0.45,EX,EY,14.8,TRIM)
P0,P1=15.25,18.6
arcade(EX,EY,7.6,P1-P0,P0,3,1.4,2.6,t=0.55)
box(4.2,4.2,P1-P0,EX,EY,P0,INNER)                            # pavilion core
box(8.4,8.4,0.4,EX,EY,P1,TRIM)
for (x0,y0,x1,y1) in [(-4.0,-4.0,4.0,-4.0),(4.0,-4.0,4.0,4.0),(4.0,4.0,-4.0,4.0),(-4.0,4.0,-4.0,-4.0)]:
    baluster_run((EX+x0,EY+y0),(EX+x1,EY+y1),P1+0.4,0.8,TRIM,spacing=0.35)
for sx in (-1,1):
    for sy in (-1,1): cyl(0.3,1.1,EX+sx*3.8,EY+sy*3.8,P1+0.4,WARM,v=8); cone(0.32,0,0.5,EX+sx*3.8,EY+sy*3.8,P1+1.5,TRIM,v=8)

# ================= 5. nine-arch causeway east to the bastion =================
J0,J1=29.0,105.3-11.0+0.4       # palace plinth edge to the bastion edge (bastion centre traced at +106 m east)
JW,DECK=4.2,3.4
cw=box(J1-J0,JW,DECK+1.4,(J0+J1)/2,0,-1.4,STONE)
span=(J1-J0)/9
for i in range(9):
    cut(cw,arch_cutter(span-2.1,DECK-0.9+1.4,JW+2,J0+span*(i+0.5),0,-1.4,0))
box(J1-J0,JW+0.3,0.3,(J0+J1)/2,0,DECK,TRIM)                    # deck coping
for s in (-1,1):
    baluster_run((J0,s*(JW/2)),(J1,s*(JW/2)),DECK+0.3,1.0,TRIM,spacing=0.5)
    for i in range(10):                                         # pier cutwaters and lamp posts
        x=J0+span*i
        cone(0.9,0.75,DECK-0.4+1.4,x,s*(JW/2+0.3),-1.4,STONE,v=4,rot=math.pi/4)
        cyl(0.12,2.2,x,s*(JW/2),DECK+0.3,BRONZE,v=6); sphere(0.22,x,s*(JW/2),DECK+2.6,LAMP)
for i in range(9):                                              # uplights under each arch (photos show one per bay)
    for s in (-1,1): box(0.3,0.3,0.25,J0+span*(i+0.5),s*(JW/2+0.05),0.35,LAMP)

# ================= 6. stone-faced bastion with tiered pedestal and statue =================
BX,BY,BR=105.29,1.07,11.0
cone(BR+0.7,BR,DECK+1.4,BX,BY,-1.4,STONE,v=40)                 # battered stone drum
cyl(BR+0.15,0.3,BX,BY,DECK,TRIM,v=40)
cyl(BR-0.1,0.08,BX,BY,DECK+0.3,mat('bastion_paving','#d8c7a4',0.85),v=40)
for i in range(40):
    a=2*math.pi*i/40
    if abs(math.atan2(math.sin(a-math.pi),math.cos(a-math.pi)))<0.22: continue   # gap where the causeway lands
    p0=(BX+(BR-0.1)*math.cos(a),BY+(BR-0.1)*math.sin(a)); p1=(BX+(BR-0.1)*math.cos(a+2*math.pi/40),BY+(BR-0.1)*math.sin(a+2*math.pi/40))
    baluster_run(p0,p1,DECK+0.3,1.0,TRIM,spacing=0.45)
for i in range(24):
    a=2*math.pi*i/24; box(0.4,0.3,0.3,BX+(BR+0.62)*math.cos(a),BY+(BR+0.62)*math.sin(a),0.5,LAMP,rot=a+math.pi/2)
Z=DECK+0.38                                                     # white tiered pedestal
for (w,h) in [(5.6,0.6),(4.6,1.4),(3.9,0.35),(3.3,2.6),(3.8,0.35),(2.7,2.2),(3.1,0.4)]:
    box(w,w,h,BX,BY,Z,WHITE); Z+=h
# horse and rider, facing south-west over the lake (bronze)
H=Z; S=1.0; hx,hy=BX,BY; yaw=math.radians(-135)
import mathutils
Rz=mathutils.Matrix.Rotation(yaw,3,'Z')
def P(x,y,z): v=Rz@mathutils.Vector((x,y,0)); return (hx+v.x,hy+v.y,H+z)
def part_sphere(r,x,y,z,sx,sy,sz,pitch=0.0):
    p=P(x,y,z); return sphere(r,*p,BRONZE,sx,sy,sz,seg=14,rot=(0,pitch,yaw))
part_sphere(1.0,0,0,1.75,1.25,0.48,0.55)                        # barrel
part_sphere(0.6,0.95,0,2.25,0.9,0.55,1.05,pitch=-0.6)           # chest / neck base
rod(P(1.05,0,2.3),P(1.55,0,3.05),0.24,BRONZE)                   # neck
part_sphere(0.45,1.75,0,3.0,1.15,0.55,0.55,pitch=0.5)           # head
for lx,ly in [(0.85,0.25),(0.85,-0.25),(-0.9,0.25),(-0.9,-0.25)]:
    rod(P(lx,ly,1.5),P(lx+(0.15 if lx>0 else -0.05),ly,0.0),0.11,BRONZE)
rod(P(-1.2,0,1.9),P(-1.6,0,0.8),0.1,BRONZE)                     # tail
rod(P(0.05,0,2.25),P(0.0,0,3.35),0.26,BRONZE)                   # rider torso
sphere(0.24,*P(0.0,0,3.62),BRONZE)                              # head
cyl(0.3,0.12,*P(0.0,0,3.75)[:2],P(0,0,3.75)[2],BRONZE,v=10)      # turban / cap
for s in (-1,1):
    rod(P(0.05,s*0.25,2.35),P(0.35,s*0.45,1.45),0.09,BRONZE)    # legs over the barrel
rod(P(0.05,0.25,3.2),P(0.55,0.35,3.7),0.07,BRONZE)              # raised arm
rod(P(0.05,-0.25,3.2),P(0.6,-0.2,2.8),0.07,BRONZE)              # rein arm

# ---------------- clean up: cutters gone, join by material, box-project UVs, move to twin coords ----------------
for o in list(bpy.data.objects):
    if o.type!='MESH': bpy.data.objects.remove(o)
by={}
for o in bpy.data.objects: by.setdefault(o.data.materials[0].name,[]).append(o)
final=[]
for name,objs in by.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.join(); o=bpy.context.object; o.name='lakhota_'+name
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    me=o.data; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-4)
    uv=bm.loops.layers.uv.verify(); sc=1.0/MATS[name]['uvscale']
    for f in bm.faces:
        n=f.normal; ax=max(range(3),key=lambda i:abs(n[i]))
        for l in f.loops:
            c=l.vert.co
            l[uv].uv=((c.x*sc,c.y*sc) if ax==2 else (c.y*sc,c.z*sc) if ax==0 else (c.x*sc,c.z*sc))
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=False
    o.location=(FX,FY,0); bpy.ops.object.transform_apply(location=True)
    final.append(o)
tris=sum(len(p.vertices)-2 for o in final for p in o.data.polygons)
bpy.ops.object.select_all(action='SELECT')
os.makedirs(OUT,exist_ok=True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,'lm_lakhota.glb'),export_format='GLB',use_selection=True,export_yup=True,export_apply=True,export_image_format='JPEG',export_jpeg_quality=88)
if args.get('blend'): bpy.ops.wm.save_as_mainfile(filepath=args['blend'])
print('LAKHOTA_OK objects',len(final),'triangles',tris)
