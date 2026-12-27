# UI pieces as real 3D things, laid out in 1920x1080 pixels (100 px = 1 unit), seen from above
import bpy, math, random, os
from mathutils import Vector
R=os.environ.get('RY_ROOT',os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../../..'))+'/'; ART=R+'SourceArt/Art/'; SP=os.path.dirname(os.path.abspath(__file__))+'/'
UIP=R+'SourceArt/UI/'
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; RND=random.Random(5)
RUSSO=bpy.data.fonts.load(R+'Content/UI/Theme/ConceptC/Fonts/RussoOne-Regular.ttf'); BAR=bpy.data.fonts.load(R+'Content/UI/Theme/ConceptC/Fonts/BarlowCondensed-SemiBold.ttf')
def hexc(h):
    f=lambda c:(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4); return tuple(f(((h>>s)&255)/255) for s in (16,8,0))+(1,)
def P(x,y,z=0): return Vector((x/100-9.6,5.4-y/100,z))
def add(o,parent=None):
    S.collection.objects.link(o)
    if parent: o.parent=parent
    return o
class N:
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.b=next(n for n in s.t.nodes if n.type=='BSDF_PRINCIPLED')
        s.co=s.n('ShaderNodeTexCoord').outputs['Object']
    def n(s,k,**a):
        x=s.t.nodes.new(k)
        for i,v in a.items(): setattr(x,i,v)
        return x
    def l(s,v,sock):
        if hasattr(v,'node'): s.t.links.new(v,sock)
        else: sock.default_value=v
    def math(s,op,a,b=0.,c=None):
        x=s.n('ShaderNodeMath',operation=op); s.l(a,x.inputs[0]); s.l(b,x.inputs[1])
        if c is not None: s.l(c,x.inputs[2])
        return x.outputs[0]
    def map(s,v,a,b,c=0.,d=1.):
        x=s.n('ShaderNodeMapRange'); s.l(v,x.inputs[0]); x.inputs[1].default_value=a; x.inputs[2].default_value=b; x.inputs[3].default_value=c; x.inputs[4].default_value=d; return x.outputs[0]
    def mix(s,f,a,b,blend='MIX'):
        x=s.n('ShaderNodeMix',data_type='RGBA',blend_type=blend); s.l(f,x.inputs[0]); s.l(a,x.inputs[6]); s.l(b,x.inputs[7]); return x.outputs[2]
    def noise(s,sc,det=4.,scale=(1,1,1),off=0.,co=None):
        m=s.n('ShaderNodeMapping'); s.l(co or s.co,m.inputs[0]); m.inputs[3].default_value=scale; m.inputs[1].default_value=(off,off*.7,off*.3)
        x=s.n('ShaderNodeTexNoise'); s.l(m.outputs[0],x.inputs['Vector']); x.inputs['Scale'].default_value=sc; x.inputs['Detail'].default_value=det; return x.outputs[0]
    def bump(s,h,st=.3,d=.02):
        x=s.n('ShaderNodeBump'); x.inputs['Strength'].default_value=st; x.inputs['Distance'].default_value=d; s.l(h,x.inputs['Height']); s.l(x.outputs[0],s.b.inputs['Normal'])
    def set(s,**a):
        for k,v in a.items(): s.l(v,s.b.inputs[k.replace('_',' ')])
        return s.m
def poly(name,pts,h,mat,loc,bev=0.,rot=0.,parent=None):
    q=[]
    for p in pts:
        if not q or math.hypot(p[0]-q[-1][0],p[1]-q[-1][1])>.004: q.append(p)
    while len(q)>3 and math.hypot(q[0][0]-q[-1][0],q[0][1]-q[-1][1])<=.004: q.pop()
    pts=q
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='2D'; c.fill_mode='BOTH'; c.extrude=h/2; c.bevel_depth=bev; c.bevel_resolution=3
    sp=c.splines.new('POLY'); sp.points.add(len(pts)-1); sp.use_cyclic_u=True
    for p,q in zip(sp.points,pts): p.co=(q[0],q[1],0,1)
    c.materials.append(mat); o=bpy.data.objects.new(name,c); o.location=loc; o.rotation_euler[2]=math.radians(rot); return add(o,parent)
def rr(w,h,r,n=8):
    out=[]
    for cx,cy,a in ((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)):
        for i in range(n+1): t=math.radians(a+90*i/n); out.append((cx+r*math.cos(t),cy+r*math.sin(t)))
    return out
def circ(r,n=72): return [(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n)) for i in range(n)]
def torn(w,h,amp,step=.07,seed=1):
    r=random.Random(seed); out=[]; v=0; q=0
    for (ax,ay),(bx,by) in (((-w/2,-h/2),(w/2,-h/2)),((w/2,-h/2),(w/2,h/2)),((w/2,h/2),(-w/2,h/2)),((-w/2,h/2),(-w/2,-h/2))):
        L=math.hypot(bx-ax,by-ay); n=max(3,int(L/step)); nx,ny=(by-ay)/L,-(bx-ax)/L
        for i in range(n): q=q*.86+r.uniform(-amp,amp)*.45; v=q+r.uniform(-amp,amp)*.35; t=i/n; out.append((ax+(bx-ax)*t+nx*v,ay+(by-ay)*t+ny*v))
    return out
# ---- materials
def m_tin(w,h,col,chip=1.):
    s=N('tin'); sx=s.n('ShaderNodeSeparateXYZ'); s.l(s.co,sx.inputs[0]); off=RND.uniform(0,50)
    ed=s.math('MINIMUM',s.math('SUBTRACT',w/2,s.math('ABSOLUTE',sx.outputs[0])),s.math('SUBTRACT',h/2,s.math('ABSOLUTE',sx.outputs[1])))
    zone=min(.16,min(w,h)*.2); near=s.map(ed,0.,zone,.22*chip,-.12); a=s.noise(7.,6.,off=off); hole=s.map(s.math('ADD',a,near),.70,.715)
    rust=s.mix(s.noise(16.,off=off),hexc(0x3a2418),hexc(0x9a5426)); dirt=s.map(s.noise(2.3,5.,(1,2.2,1),off),.42,.72)
    c=s.mix(s.math('MULTIPLY',dirt,.32*AGE),hexc(col),s.mix(.75,hexc(col),hexc(0x6b4a2c)))
    streak=s.map(s.noise(5.,3.,(1.6,.18,1),off+9),.55,.75); c=s.mix(s.math('MULTIPLY',streak,.18*AGE),c,hexc(0x7a4b26))
    s.bump(s.math('ADD',s.math('MULTIPLY',hole,-1.),s.math('MULTIPLY',s.noise(1.7,2.,off=off),.7)),.45,.035)
    return s.set(Base_Color=s.mix(hole,c,rust),Roughness=s.map(hole,0,1,.27,.85))
def m_card(col=0xc79a62):
    s=N('card'); off=RND.uniform(0,50); sx=s.n('ShaderNodeSeparateXYZ'); s.l(s.co,sx.inputs[0])
    flute=s.math('SINE',s.math('MULTIPLY',sx.outputs[0],52.)); f=s.noise(38.,5.,(1,.35,1),off); big=s.noise(.9,4.,off=off)
    c=s.mix(s.map(big,.35,.7),hexc(col),s.mix(.35,hexc(col),hexc(0x7a5230))); c=s.mix(s.map(f,.3,.75,0.,.28),c,hexc(0x8a6238)); c=s.mix(s.map(flute,-1,1,0.,.07),c,hexc(0x5a3a1e))
    st=s.map(s.noise(1.5,6.,off=off+20),.62,.66,0.,.22); c=s.mix(st,c,hexc(0x5a3a1e))
    s.bump(s.math('ADD',s.math('MULTIPLY',flute,.10),s.math('ADD',s.math('MULTIPLY',f,.25),s.math('MULTIPLY',big,1.2))),.5,.04); return s.set(Base_Color=c,Roughness=.88)
def m_paper(col=0xf0e4c4):
    s=N('paper'); off=RND.uniform(0,50); f=s.noise(30.,6.,off=off); big=s.noise(1.3,5.,off=off)
    c=s.mix(s.map(big,.45,.75,0.,.45),hexc(col),hexc(0xc9ab74)); s.bump(s.math('ADD',s.math('MULTIPLY',f,.2),big),.35,.05); return s.set(Base_Color=c,Roughness=.85)
def m_wood(a=0x8a5a33,b=0x4c2d17):
    s=N('wood'); off=RND.uniform(0,90); g=s.noise(2.2,8.,(.22,3.2,1),off); k=s.noise(9.,6.,(.12,5.,1),off); c=s.mix(s.map(g,.3,.72),hexc(b),hexc(a)); c=s.mix(s.map(k,.5,.8,0.,.5),c,hexc(b))
    s.bump(s.math('ADD',g,k),.55,.05); return s.set(Base_Color=c,Roughness=.72)
def m_cloth(col=0x7d8f7a,thread=170.):
    s=N('cloth'); off=RND.uniform(0,50); sx=s.n('ShaderNodeSeparateXYZ'); s.l(s.co,sx.inputs[0])
    w=s.math('MULTIPLY',s.math('SINE',s.math('MULTIPLY',sx.outputs[0],thread)),s.math('SINE',s.math('MULTIPLY',sx.outputs[1],thread))); big=s.noise(1.1,5.,off=off); st=s.noise(3.,6.,off=off+7)
    c=s.mix(s.map(big,.3,.72),hexc(col),s.mix(.4,hexc(col),hexc(0x2c3226))); c=s.mix(s.map(st,.6,.7,0.,.3),c,hexc(0x4a3626)); c=s.mix(s.map(w,-1,1,0.,.16),c,hexc(0x20241c))
    s.bump(s.math('ADD',s.math('MULTIPLY',w,.12),s.math('MULTIPLY',big,2.4)),.5,.06); return s.set(Base_Color=c,Roughness=.95)
def m_flat(col,rough=.6,metal=0.,alpha=1.):
    s=N('flat'); return s.set(Base_Color=hexc(col),Roughness=rough,Metallic=metal,Alpha=alpha)
def m_ink(col,wear=.0):
    s=N('ink')
    if wear: s.l(s.map(s.noise(14.,5.,off=RND.uniform(0,50)),.28,.34,1-.6*wear,1.),s.b.inputs['Alpha'])
    s.b.inputs['Specular IOR Level'].default_value=.1; return s.set(Base_Color=hexc(col),Roughness=.95)
def m_brush(col):  # a stroke of paint: ragged ends along x (object space, half length in x is 1)
    s=N('brush'); sx=s.n('ShaderNodeSeparateXYZ'); s.l(s.co,sx.inputs[0]); k=s.noise(6.,5.,(.35,7.,1),RND.uniform(0,50)); a=s.map(k,.30,.36); s.l(a,s.b.inputs['Alpha'])
    s.bump(k,.6,.02); return s.set(Base_Color=s.mix(s.map(k,.35,.7,0.,.35),hexc(col),hexc(0x2a1c10)),Roughness=.5)
INK=0x231912; CREAM=0xf6ecd0; RIM=0x2a211b; AGE=1.; HIT=0xc23223
# ---- pieces. all take the middle in pixels
def text(t,x,y,px,col=INK,z=.0,font=None,rot=0.,align='CENTER',wear=.6,parent=None,emb=0.):
    c=bpy.data.curves.new('t','FONT'); c.body=t; c.font=font or RUSSO; c.size=px/100*1.0; c.align_x=align; c.align_y='CENTER'; c.extrude=.003+emb; c.materials.append(m_ink(col,wear))
    o=bpy.data.objects.new('t',c); o.location=P(x,y,z) if parent is None else Vector((x/100,-y/100,z)); o.rotation_euler[2]=math.radians(rot); return add(o,parent)
def empty(x,y,z,rot=0.):
    e=bpy.data.objects.new('e',None); e.location=P(x,y,z); e.rotation_euler[2]=math.radians(rot); return add(e)
def screw(x,y,z,parent=None,r=.055,col=0x8d8578):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,segments=20,ring_count=10,location=(0,0,0)); o=bpy.context.object; o.scale=(1,1,.45); o.data.materials.append(m_flat(col,.35,.9)); 
    for p in o.data.polygons: p.use_smooth=True
    o.location=P(x,y,z) if parent is None else Vector((x/100,-y/100,z)); o.parent=parent
    b=poly('sl',rr(r*1.5,r*.28,.004),.01,m_flat(0x1c1612,.9),Vector((0,0,0)),0,RND.uniform(0,180),None); b.location=o.location+Vector((0,0,r*.42)); b.parent=parent
def tin(x,y,w,h,label='',col=0xece7da,ink=INK,px=None,z=.05,rot=0.,thick=.10,r=None,screws=False,font=None,chip=1.,tilt=0.):
    e=empty(x,y,z,rot); e.rotation_euler[1]=math.radians(tilt); W,H=w/100,h/100; b=.035 if h<60 else .05; r=r or min(W,H)*.22
    poly('rim',rr(W,H,r),thick,m_flat(RIM,.6,.5),Vector((0,0,thick/2)),.02,parent=e)
    poly('tin',rr(W-2*b-.03,H-2*b-.03,max(.03,r-b)),thick*.6,m_tin(W-.06,H-.06,col,chip),Vector((0,0,thick+.02)),b,parent=e)
    top=thick*1.3+.02+b+.004
    if screws:
        for sx in (-1,1): screw(sx*(w/2-22),0,top-.01,e)
    if label: text(label,0,0,px or h*.52,ink,top,font,parent=e,wear=.7)
    return e
def card(x,y,w,h,z=.02,rot=0.,col=0xc79a62,seed=1,amp=.035):
    e=empty(x,y,z,rot); W,H=w/100,h/100
    poly('c0',torn(W+.10,H+.10,amp,seed=seed),.02,m_flat(0xe2cda0,.95),Vector((0,0,.01)),0,parent=e)
    s=N('fl'); sx=s.n('ShaderNodeSeparateXYZ'); s.l(s.co,sx.inputs[0]); s.l(s.map(s.math('SINE',s.math('MULTIPLY',sx.outputs[0],90.)),-1,1),s.n('ShaderNodeMath').inputs[0]); f=s.math('SINE',s.math('MULTIPLY',sx.outputs[0],90.)); s.set(Base_Color=s.mix(s.map(f,-1,1),hexc(0xd8bd8a),hexc(0x8b6238)),Roughness=.95)
    poly('c1',torn(W+.05,H+.05,amp,seed=seed+7),.04,s.m,Vector((0,0,.04)),0,parent=e)
    poly('c2',torn(W-.02,H-.02,amp*.7,seed=seed+3),.03,m_card(col),Vector((0,0,.08)),.006,parent=e); return e
CT=.115 # top of a card above its own z
def paper(x,y,w,h,z,rot=0.,col=0xf0e4c4,seed=2,amp=.012):
    return poly('p',torn(w/100,h/100,amp,seed=seed),.006,m_paper(col),P(x,y,z),.002,rot)
def tape(x,y,w,h,label='',px=None,z=.16,rot=-1.5,col=0xe6dcb6):
    e=empty(x,y,z,rot); W,H=w/100,h/100; n=int(H/.07); pts=[(-W/2+(.035 if i%2 else 0),-H/2+H*i/n) for i in range(n+1)][::-1]+[(W/2-(.035 if i%2 else 0),-H/2+H*i/n) for i in range(n+1)]
    s=N('tape'); f=s.noise(12.,4.,(.3,4.,1),RND.uniform(0,50)); s.bump(f,.4,.02); s.set(Base_Color=s.mix(s.map(f,.3,.8,0.,.35),hexc(col),hexc(0xb39a66)),Roughness=.55,Alpha=.95)
    poly('tp',pts,.006,s.m,Vector((0,0,0)),0,parent=e)
    if label: text(label,0,0,px or h*.62,INK,.008,parent=e,wear=.8)
    return e
def tag(x,y,w,h,label,px,z=.1,rot=0.,ink=INK,string=None,col=0xf0e4c4,sub=None):
    e=empty(x,y,z,rot); W,H=w/100,h/100; c=H*.28; pts=[(-W/2+c,-H/2),(W/2,-H/2),(W/2,H/2),(-W/2+c,H/2),(-W/2,H/2-c),(-W/2,-H/2+c)]
    poly('tag',pts,.02,m_paper(col),Vector((0,0,0)),.006,parent=e)
    bpy.ops.mesh.primitive_torus_add(major_radius=.05,minor_radius=.016,location=(0,0,0)); o=bpy.context.object; o.location=Vector((-W/2+c*.75,0,.018)); o.parent=e; o.data.materials.append(m_flat(0x9a5a2a,.5,.3))
    text(label,c*28,0 if not sub else 9,px,ink,.022,parent=e)
    if sub: text(sub,c*28,-px*.55,px*.72,INK,.022,BAR,parent=e)
    if string:
        cu=bpy.data.curves.new('s','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.012; sp=cu.splines.new('BEZIER'); sp.bezier_points.add(2); a=math.radians(rot); q=P(x,y,z+.03)+Vector((math.cos(a)*(-W/2+c*.75),math.sin(a)*(-W/2+c*.75),0)); t=P(string[0],string[1],z+.05)
        for bp,p in zip(sp.bezier_points,(q,(q+t)/2+Vector((.05,-.08,.02)),t)): bp.co=p; bp.handle_left_type=bp.handle_right_type='AUTO'
        cu.materials.append(m_flat(0xb9a274,.9)); add(bpy.data.objects.new('s',cu))
    return e
def stitch(x0,y0,x1,y1,z,col=0xd9cfae,step=15,ln=9):
    L=math.hypot(x1-x0,y1-y0); a=-math.atan2(y1-y0,x1-x0); m=m_flat(col,.9)
    for i in range(int(L/step)):
        t=(i+.5)*step/L; poly('st',rr(ln/100,.022,.01,3),.015,m,P(x0+(x1-x0)*t,y0+(y1-y0)*t,z),.006,math.degrees(a))
def cloth(x,y,w,h,z,col=0x7d8f7a,r=.12,th=.05,bev=.03): return poly('cl',rr(w/100-2*bev,h/100-2*bev,r),th,m_cloth(col),P(x,y,z+th/2),bev)
def img(path,x,y,h,z,rot=0.):
    im=bpy.data.images.load(path,check_existing=True); a=im.size[0]/im.size[1]; bpy.ops.mesh.primitive_plane_add(size=1,location=P(x,y,z)); o=bpy.context.object; o.scale=(h*a/100,h/100,1); o.rotation_euler[2]=math.radians(rot)
    s=N('img'); t=s.n('ShaderNodeTexImage'); t.image=im; s.l(t.outputs[0],s.b.inputs['Base Color']); s.l(t.outputs[1],s.b.inputs['Alpha']); s.set(Roughness=.8); o.data.materials.append(s.m); return o
def icon(n,x,y,h,z,rot=0.): return img(UIP+'Theme/IronBrass/T_Icon_IB_%s.png'%n,x,y,h,z,rot)
def model(f,bc,x,y,size,z,rot=(-90,0,0),roll=0.,metal=0.,rough=.55,cols=None,bright=1.,by=None,ore=None,flat=1.,yaw=0.):
    before=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=ART+f+'.fbx'); new=[o for o in bpy.data.objects if o not in before]; ms=[o for o in new if o.type=='MESH' and not o.name.startswith(('UCX','UBX','USP'))]
    piv=bpy.data.objects.new('mp',None); add(piv)
    for o in ms:
        M=o.matrix_world.copy(); o.parent=None; o.data=o.data.copy(); o.data.transform(M); o.matrix_world.identity()
        for i in range(len(o.data.materials)):
            s=N('mdl')
            if ore:
                a=s.n('ShaderNodeVertexColor',layer_name='Col'); q=s.n('ShaderNodeSeparateColor'); s.l(a.outputs[0],q.inputs[0]); R_,G_,T_=q.outputs; c,me=ore
                lit=s.math('MULTIPLY',s.math('ADD',s.math('MULTIPLY',s.math('POWER',T_,1.8),.9),.10),s.math('ADD',s.math('MULTIPLY',G_,.8),.2)); oc=s.mix(lit,tuple(v*.10 for v in c)+(1,),tuple(c)+(1,)); st=s.mix(G_,(.03,.028,.03,1),s.mix(T_,(.12,.11,.11,1),(.62,.6,.55,1)))
                s.set(Base_Color=s.mix(R_,st,oc),Metallic=s.math('MULTIPLY',R_,.6*me),Roughness=s.math('SUBTRACT',.8,s.math('MULTIPLY',R_,.6)),Emission_Color=oc,Emission_Strength=s.math('MULTIPLY',R_,.22)); o.data.materials[i]=s.m; continue
            if cols: s.set(Base_Color=hexc(cols[i%len(cols)]))
            elif bc: t=s.n('ShaderNodeTexImage'); t.image=bpy.data.images.load(ART+bc,check_existing=True); s.l(s.mix(1.,t.outputs[0],(bright,bright,bright,1),'MULTIPLY'),s.b.inputs['Base Color'])
            else: t=s.n('ShaderNodeVertexColor',layer_name='Col'); s.l(s.mix(1.,t.outputs[0],(bright,bright,bright,1),'MULTIPLY'),s.b.inputs['Base Color'])
            s.set(Roughness=rough,Metallic=metal); o.data.materials[i]=s.m
    for o in new:
        if o not in ms: bpy.data.objects.remove(o)
    from mathutils import Euler, Matrix
    E=(Matrix.Rotation(math.radians(roll),4,'Z')@Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()@Matrix.Rotation(math.radians(yaw),4,'Z')); vs=[E@v.co for o in ms for v in o.data.vertices]
    lo=Vector([min(v[i] for v in vs) for i in range(3)]); hi=Vector([max(v[i] for v in vs) for i in range(3)]); d=hi-lo; k=size/100/(by and d[by-1] or max(d.x,d.y)); c=(lo+hi)/2; c.z=lo.z
    T=Matrix.Translation(P(x,y,z))@Matrix.Diagonal((k,k,k*flat,1))@Matrix.Translation(-c)@E
    for o in ms: o.matrix_world=T
    return ms
def bar(x,y,w,h,f,col,z,seed=0,more=None):
    poly('g',rr(w/100,h/100,.05),.02,m_flat(0x2c1f15,.9),P(x,y,z),.012)
    def st(a,b,c,dz):
        ww=w*(b-a)-8; o=poly('b',torn(ww/100,(h-9)/100,.018,seed=seed+3),.03,m_brush(c),P(x-w/2+w*a+4+ww/2,y,z+.03+dz),.01)
    if more: st(max(0,f-.03),more[0],more[1],0)
    st(0,f,col,.012)
def dial(x,y,r,segs,val,z,face=0xf0e4c4,col=0x8d8578,ndl=0xae2c20,a0=210,a1=-30,ticks=0):
    e=empty(x,y,z); R_=r/100; poly('df',circ(R_),.06,m_paper(face),Vector((0,0,.03)),0,parent=e)
    for a,b,c in segs:
        t0=a0+(a1-a0)*a; t1=a0+(a1-a0)*b; k=24; pts=[(R_*.86*math.cos(math.radians(t0+(t1-t0)*i/k)),R_*.86*math.sin(math.radians(t0+(t1-t0)*i/k))) for i in range(k+1)]+[(R_*.62*math.cos(math.radians(t1+(t0-t1)*i/k)),R_*.62*math.sin(math.radians(t1+(t0-t1)*i/k))) for i in range(k+1)]
        poly('sg',pts,.006,m_ink(c,.5),Vector((0,0,.066)),0,parent=e)
    for i in range(ticks+1):
        t=math.radians(a0+(a1-a0)*i/ticks) if ticks else 0; poly('tk',rr(R_*.14,.018,.004,2),.004,m_ink(INK),Vector((R_*.86*math.cos(t),R_*.86*math.sin(t),.074)),0,math.degrees(t),e)
    bpy.ops.mesh.primitive_torus_add(major_radius=R_,minor_radius=max(.045,R_*.09),major_segments=64); o=bpy.context.object; o.location=(0,0,.07); o.parent=e; o.data.materials.append(m_tin(9,9,col,0) if col!=0x8d8578 else m_flat(col,.32,.95)); [setattr(p,'use_smooth',True) for p in o.data.polygons]
    t=a0+(a1-a0)*val; tr=math.radians(t); poly('nd',[(-R_*.18,-.028),(R_*.74,-.006),(R_*.74,.006),(-R_*.18,.028)],.02,m_flat(ndl,.5),Vector((0,0,.12)),.004,t,e); bpy.ops.mesh.primitive_uv_sphere_add(radius=R_*.1); o=bpy.context.object; o.location=(0,0,.12); o.scale=(1,1,.5); o.parent=e; o.data.materials.append(m_flat(0x2a211b,.4,.8)); return e
def ring(x,y,r,f,z,col=0xe2b82e,w=.05):
    for a,b,c,dz,ww in ((0,1,0x231912,0,w*1.35),(0,f,col,.03,w)):
        cu=bpy.data.curves.new('r','CURVE'); cu.dimensions='3D'; cu.bevel_depth=ww; cu.use_fill_caps=True; sp=cu.splines.new('POLY'); n=max(4,int(90*(b-a))); sp.points.add(n)
        for i,p in enumerate(sp.points): t=math.radians(90-360*(a+(b-a)*i/n)); p.co=(r/100*math.cos(t),r/100*math.sin(t),0,1)
        cu.materials.append(m_flat(c,.45)); o=bpy.data.objects.new('r',cu); o.location=P(x,y,z+dz); add(o)
def mouse(x,y,h,z,left=True):
    # left: the left button is the one to press
    e=empty(x,y,z); H=h/100; W=H*.66; poly('mo',rr(W,H,W*.45,14),.12,m_flat(0x231912,.5),Vector((0,0,.06)),.02,parent=e); poly('mb',rr(W-.05,H-.05,(W-.05)*.45,14),.12,m_flat(0xefe9da,.4),Vector((0,0,.09)),.03,parent=e)
    w=W-.09; n=12; RED=HIT if left else 0xefe9da; r=w/2; top=[(-r*math.sin(math.radians(90*i/n)),H/2-.045-r+r*math.cos(math.radians(90*i/n))) for i in range(n+1)]; poly('ml',top+[(-r,.02),(0,.02)],.02,m_flat(RED,.4),Vector((-.012,0,.185)),0,parent=e)
    poly('mv',rr(.025,H*.45,.01,2),.02,m_flat(0x231912),Vector((0,H*.24,.19)),0,parent=e); poly('mh',rr(W-.06,.025,.01,2),.02,m_flat(0x231912),Vector((0,.0,.19)),0,parent=e)
def render(name,catch=True,samples=96,sun=3.2,amb=.42,wh=(1920,1080)):
    if catch:
        bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.01)); bpy.context.object.is_shadow_catcher=True
    c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=wh[0]/100; o=add(bpy.data.objects.new('c',c)); o.location=(wh[0]/200-9.6,5.4-wh[1]/200,20); S.camera=o
    l=bpy.data.lights.new('k','AREA'); l.energy=3300*sun/3.2; l.size=5; l.color=(1,.93,.82); k=add(bpy.data.objects.new('k',l)); k.location=(-9,10,13); k.rotation_euler=(Vector((0,0,0))-k.location).to_track_quat('-Z','Y').to_euler()
    l=bpy.data.lights.new('f','AREA'); l.energy=330; l.size=12; l.color=(.78,.88,1); k=add(bpy.data.objects.new('f',l)); k.location=(11,-7,12); k.rotation_euler=(Vector((0,0,0))-k.location).to_track_quat('-Z','Y').to_euler()
    w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.9,.93,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=amb
    S.render.engine='CYCLES'; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='OPTIX'; p.get_devices()
    for d in p.devices: d.use=d.type=='OPTIX'
    S.cycles.device='GPU'; S.cycles.samples=samples; S.cycles.use_denoising=True; S.cycles.max_bounces=5; S.cycles.transparent_max_bounces=16
    S.view_settings.view_transform='Standard'; S.render.film_transparent=catch; S.render.resolution_x,S.render.resolution_y=wh; S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGBA'; S.render.filepath=SP+name; bpy.ops.render.render(write_still=True)
ORE={'Elmas':((.25,.9,1.),0),'Zümrüt':((.05,1.,.25),0),'Altın':((1.,.62,.08),1),'Gümüş':((.75,.85,1.),1),'Yakut':((.75,.01,.04),0),'Volkan Elması':((.95,.16,.01),0)}
TOOL='Tools/G91/'; TB=TOOL+'Textures/T_Tool_'; GD='Props/Goods/'; MI='MainIsland/Mine/'
