# G-53: concept blockout of the new rocket (docs/tasarim/roket.md). blender -b -P concept_rocket_g53.py -- size=0.9 spp=40 only=s00,s12,cabin
# Pictures go to Tools/Blender/Work/concept_rocket_g53
import bpy, math, random, sys, os
from mathutils import Vector, Matrix
ARG=dict(a.split("=",1) for a in sys.argv[sys.argv.index("--")+1:]) if "--" in sys.argv else {}
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"Work","concept_rocket_g53"); os.makedirs(OUT,exist_ok=True); K=float(ARG.get("size","0.5")); ONLY=[x for x in ARG.get("only","").split(",") if x]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; R=random.Random(7); PI=math.pi; TAU=2*PI
def lin(h):
    h=h.lstrip("#"); return tuple(((int(h[i:i+2],16)/255)**2.2) for i in (0,2,4))+(1,)
MATS={}
def mat(n,col,rough=.6,metal=0.,rust=0.,emit=0.,scale=3.,var=.12,bump=.15,chip="#6b3a22"):
    m=bpy.data.materials.new(n); m.use_nodes=True; N,L=m.node_tree.nodes,m.node_tree.links
    b=next(x for x in N if x.type=="BSDF_PRINCIPLED")
    tc=N.new("ShaderNodeTexCoord"); no=N.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value=scale; no.inputs["Detail"].default_value=12; no.inputs["Roughness"].default_value=.68
    L.new(tc.outputs["Object"],no.inputs["Vector"])
    ra=N.new("ShaderNodeValToRGB"); e=ra.color_ramp.elements; t=.74-rust*.42; e[0].position=max(0,t-.035); e[1].position=min(1,t+.035)
    L.new(no.outputs[0],ra.inputs[0])
    oi=N.new("ShaderNodeObjectInfo"); hs=N.new("ShaderNodeHueSaturation"); hs.inputs["Color"].default_value=lin(col)
    mr=N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value=1-var; mr.inputs["To Max"].default_value=1+var
    L.new(oi.outputs["Random"],mr.inputs[0]); L.new(mr.outputs[0],hs.inputs["Value"])
    n2=N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value=scale*.45; n2.inputs["Detail"].default_value=6; L.new(tc.outputs["Object"],n2.inputs["Vector"])
    dr=N.new("ShaderNodeMix"); dr.data_type="RGBA"; dr.blend_type="MULTIPLY"; dr.inputs[0].default_value=.55
    r2=N.new("ShaderNodeValToRGB"); r2.color_ramp.elements[0].color=(.35,.3,.25,1); r2.color_ramp.elements[0].position=.3; r2.color_ramp.elements[1].position=.62
    L.new(n2.outputs[0],r2.inputs[0]); L.new(hs.outputs[0],dr.inputs[6]); L.new(r2.outputs[0],dr.inputs[7])
    mx=N.new("ShaderNodeMix"); mx.data_type="RGBA"; L.new(ra.outputs[0],mx.inputs[0]); L.new(dr.outputs[2],mx.inputs[6]); mx.inputs[7].default_value=lin(chip)
    L.new(mx.outputs[2],b.inputs["Base Color"])
    rr=N.new("ShaderNodeMix"); L.new(ra.outputs[0],rr.inputs[0]); rr.inputs[2].default_value=rough; rr.inputs[3].default_value=.92; L.new(rr.outputs[0],b.inputs["Roughness"])
    b.inputs["Metallic"].default_value=metal
    bu=N.new("ShaderNodeBump"); bu.inputs["Strength"].default_value=bump; bu.inputs["Distance"].default_value=.02; L.new(no.outputs[0],bu.inputs["Height"]); L.new(bu.outputs[0],b.inputs["Normal"])
    if emit: b.inputs["Emission Color"].default_value=lin(col); b.inputs["Emission Strength"].default_value=emit
    MATS[n]=m
mat("primer","#7a3b2b",.7,.3,.45); mat("steel","#8b8d8c",.42,.85,.32); mat("dark","#33363a",.5,.7,.25)
mat("white","#d3cdbd",.55,.1,.36,scale=2.2,var=.16); mat("red","#8c2822",.55,.1,.36,chip="#4d2a1c"); mat("navy","#26364f",.5,.1,.36); mat("bare","#a3a29c",.36,.9,.38)
mat("green","#566650",.55,.1,.4); mat("wood","#7a5a3a",.85,0,.0,scale=6,bump=.4); mat("concrete","#8f8a80",.9,0,.18,chip="#5d574e",scale=1.2)
mat("rock","#40352d",.97,0,.4,chip="#241d19",scale=1.6,bump=1.); mat("copper","#a8643c",.35,.95,.2,chip="#3f6a58"); mat("rubber","#1c1c1d",.75,0,0)
mat("foil","#c49a45",.25,.95,.1,bump=.9,scale=14); mat("leather","#5a3524",.55,0,.1,chip="#c2ab86"); mat("canvas","#7d7a62",.9,0,.1); mat("blue","#35566b",.5,0,.2)
mat("yellow","#c39a2c",.6,.1,.3); mat("glass","#7fa7b0",.08,.3,.05); mat("lamp","#ffd9a0",.3,emit=14); mat("screen","#8fe0b0",.3,emit=2.2); mat("figure","#7c8288",.8)
G={}
def obj(part,mt,v,f,smooth=False,bev=0.):
    me=bpy.data.meshes.new(part); me.from_pydata([tuple(x) for x in v],[],f); me.materials.append(MATS[mt]); me.validate(); me.update()
    if smooth: me.shade_smooth()
    o=bpy.data.objects.new(part,me); sc.collection.objects.link(o); G.setdefault(part,[]).append(o)
    if bev: m=o.modifiers.new("b","BEVEL"); m.width=bev; m.segments=2; m.limit_method="ANGLE"
    return o
def basis(p,q):
    d=(Vector(q)-Vector(p)); L=d.length; z=d/L; x=z.orthogonal().normalized(); return Vector(p),x,z.cross(x),z,L
def tube(part,mt,p,q,r,r2=None,n=16,cap=True):
    o,x,y,z,L=basis(p,q); r2=r if r2 is None else r2; v=[]
    for t,rr in ((0,r),(L,r2)): v+=[o+z*t+(x*math.cos(TAU*i/n)+y*math.sin(TAU*i/n))*rr for i in range(n)]
    f=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    if cap: f+=[tuple(range(n))[::-1],tuple(range(n,2*n))]
    ob=obj(part,mt,v,f,n>8)
    if n>8: ob.data.set_sharp_from_angle(angle=.7)
    return ob
def box(part,mt,c,s,rz=0,rx=0,ry=0,bev=.012):
    M=Matrix.Translation(c)@Matrix.Rotation(rz,4,"Z")@Matrix.Rotation(ry,4,"Y")@Matrix.Rotation(rx,4,"X")
    v=[M@Vector((a*s[0]/2,b*s[1]/2,d*s[2]/2)) for a in(-1,1) for b in(-1,1) for d in(-1,1)]
    return obj(part,mt,v,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],bev=bev)
def beam(part,mt,p,q,w,h):
    c=(Vector(p)+Vector(q))/2; d=Vector(q)-Vector(p); a=math.atan2(d.y,d.x); e=math.atan2(d.z,math.hypot(d.x,d.y)); return box(part,mt,c,(d.length,w,h),a,0,-e)
def lathe(part,mt,prof,c=(0,0,0),n=48,smooth=True,close=False):
    v=[(c[0]+r*math.cos(TAU*i/n),c[1]+r*math.sin(TAU*i/n),c[2]+z) for r,z in prof for i in range(n)]; m=len(prof); f=[]
    for j in range(m if close else m-1):
        k=(j+1)%m; f+=[(j*n+i,j*n+(i+1)%n,k*n+(i+1)%n,k*n+i) for i in range(n)]
    ob=obj(part,mt,v,f,smooth); ob.data.set_sharp_from_angle(angle=.6); return ob
def ring(part,mt,r,z,w=.09,h=.12): return lathe(part,mt,[(r-w/2,z-h/2),(r+w/2,z-h/2),(r+w/2,z+h/2),(r-w/2,z+h/2)],n=64,close=True)
def pol(r,a,z): return Vector((r*math.cos(a),r*math.sin(a),z))
# outline of the rocket: radius at height
RB=1.85; ZB,ZD,ZT,ZN=.95,2.05,4.75,8.6
def rad(z):
    if z<=ZT: return RB if z>ZD else RB+.10*(ZD-z)/(ZD-ZB)
    t=(z-ZT)/(ZN-ZT); return max(.05,RB*math.sqrt(max(0,1-t**1.75)))
def plate(part,mt,a0,a1,z0,z1,off=0.,th=.03,rows=5):
    v=[];n=6
    for o in(off,off+th):
        for j in range(rows+1):
            z=z0+(z1-z0)*j/rows
            for i in range(n+1): v.append(pol(rad(z)+.05+o,a0+(a1-a0)*i/n,z))
    W=n+1;H=rows+1;T=W*H;f=[]
    for j in range(rows):
        for i in range(n): q=(j*W+i,j*W+i+1,(j+1)*W+i+1,(j+1)*W+i); f+=[tuple(x+T for x in q),q[::-1]]
    ed=[j*W for j in range(H)],[j*W+n for j in range(H)],list(range(W)),[rows*W+i for i in range(W)]
    for s in ed: f+=[(s[i],s[i+1],s[i+1]+T,s[i]+T) for i in range(len(s)-1)]
    ob=obj(part,mt,v,f,True); ob.data.set_sharp_from_angle(angle=.5)
    pts=[]
    for j in range(int((z1-z0)/.13)+1):
        z=z0+.05+j*.13
        if z<z1-.03: pts+=[pol(rad(z)+.05+off+th,a,z) for a in(a0+.03/rad(z),a1-.03/rad(z))]
    k=max(2,int((a1-a0)*rad(z0)/.13))
    for i in range(1,k): pts+=[pol(rad(z)+.05+off+th,a0+(a1-a0)*i/k,z) for z in(z0+.045,z1-.045)]
    v=[];f=[]
    for p in pts:
        b=len(v); s=.013
        for d in((s,0,0),(-s,0,0),(0,s,0),(0,-s,0),(0,0,s),(0,0,-s)): v.append(p+Vector(d))
        f+=[(b+x,b+y,b+z) for x in(0,1) for y in(2,3) for z in(4,5)]
    obj(part,"steel",v,f,True); return ob
def shell(part,z0,z1,n,pick,skip=(),shift=0.):
    for i in range(n):
        if i in skip: continue
        a=-PI/2+(i-.5+shift)*TAU/n; g=.006; plate(part,pick(i),a+g,a+TAU/n-g,z0+.01,z1-.01,R.choice((0,0,.012,.02)))
# ------------------------------------------------ surroundings
def world():
    P="env"
    box(P,"concrete",(0,0,-.75),(6.6,6.6,.7),bev=.06); box(P,"concrete",(0,0,-.2),(5.6,5.6,.4),bev=.04)
    for i in range(22):
        x=-2.7+i*.257
        for y in(-2.72,2.72): box(P,"yellow" if i%2 else "rubber",(x,y,.003),(.25,.16,.006),bev=0); box(P,"yellow" if i%2 else "rubber",(y,x,.004),(.16,.25,.006),bev=0)
    ring(P,"dark",1.25,.03,.12,.08)
    box(P,"rock",(0,0,-1.3),(60,60,.4),bev=0)
    from mathutils import noise
    n,m=110,46; v=[]
    for j in range(m):
        for i in range(n):
            a=PI*.0+TAU*i/n; z=-1.3+j*.36; q=pol(9.5,a,z); d=noise.fractal(q*.32,1.,2.,5)*1.7+noise.fractal(q*1.6,1.,2.,3)*.22; v.append(pol(9.4+d+.05*z,a,z))
    ob=obj(P,"rock",v,[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m-1) for i in range(n)],True)
    # the wall on the camera side is cut away
    me=ob.data; import bmesh; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_center_median().y<-2.5],context="FACES"); bm.to_mesh(me); bm.free()
    # service tower with stairs side
    for x in(-3.55,-2.75):
        for y in(1.1,2.1): beam(P,"yellow",(x,y,-1.1),(x,y,6.2),.07,.07)
    for z in(1.95,4.6):
        for i in range(5): box(P,"wood",(-3.15,1.18+i*.21,z),(.95,.19,.05))
        for y in(1.1,2.1): beam(P,"yellow",(-3.6,y,z+.95),(-2.7,y,z+.95),.04,.04)
    for i in range(20): beam(P,"yellow",(-3.4,1.08,-1+i*.36),(-2.95,1.08,-1+i*.36),.03,.03)
    for x in(-3.55,-2.75): beam(P,"yellow",(x,1.1,-1.),(x,2.1,1.9),.035,.035); beam(P,"yellow",(x,2.1,2.),(x,1.1,4.5),.035,.035)
    for x,y in((3.7,-1.9),(-3.9,-1.5),(3.6,2.6)):
        tube(P,"dark",(x,y,-1.1),(x,y,1.2),.035); box(P,"dark",(x,y,1.28),(.3,.16,.22)); 
        d=Vector((-x,-y,1.6)).normalized(); box(P,"lamp",Vector((x,y,1.28))+Vector((d.x,d.y,0))*.12,(.16,.16,.14),bev=0)
    for x,y,z,s,r in((3.4,.4,-.8,.62,.2),(3.95,-.35,-.8,.6,-.3),(3.5,.35,-.22,.5,.5)): box(P,"wood",(x,y,z),(s,s,s),r)
def figure(x,y,z,a=0):
    P="figure"; c,s=math.cos(a),math.sin(a)
    def T(u,v,w): return(x+u*c-v*s,y+u*s+v*c,z+w)
    for k in(-1,1): tube(P,"figure",T(.1*k,0,.05),T(.09*k,0,.86),.075,.09); tube(P,"figure",T(.23*k,0,1.42),T(.29*k,-.06,.86),.06,.05); box(P,"figure",T(.1*k,-.05,.04),(.11,.27,.09),a,bev=.03)
    tube(P,"figure",T(0,0,.82),T(0,0,1.46),.16,.2); lathe(P,"figure",[(.001,0),(.08,.02),(.115,.12),(.11,.2),(.06,.27),(.001,.285)],T(0,0,1.5),20)
# ------------------------------------------------ the skeleton: there from the first day
LON=[PI/8+k*PI/4 for k in range(8)]
def skeleton():
    P="skeleton"
    for z in(ZB,ZD-.06,3.4,ZT,5.9,7.1): ring(P,"primer",rad(z)-.03,z,.08,.13 if z<5 else .08)
    for a in LON:
        beam(P,"primer",pol(rad(ZB)-.03,a,ZB),pol(RB-.03,a,ZD),.09,.09); beam(P,"primer",pol(RB-.03,a,ZD),pol(RB-.03,a,ZT),.09,.09)
        zs=[ZT+(8.35-ZT)*i/9 for i in range(10)]
        for z0,z1 in zip(zs,zs[1:]): beam(P,"primer",pol(rad(z0)-.03,a,z0),pol(rad(z1)-.03,a,z1+.01),.065,.065)
        for z in(ZD,3.4,ZT): box(P,"steel",pol(RB+.02,a,z),(.02,.2,.22),a)
    for k in range(8):
        if k in(5,): continue   # the door bay stays open
        a,b=LON[k],LON[(k+1)%8]; z0,z1=(ZD,3.4) if k%2 else (3.4,ZT); tube(P,"steel",pol(RB-.05,a,z0),pol(RB-.05,b,z1),.022,n=10)
    lathe(P,"primer",[(.02,8.42),(.2,8.4),(.16,8.55),(.02,8.62)],n=24)
    for k in range(4): a=PI/4+k*PI/2; beam(P,"steel",pol(1.35,a,0),pol(rad(ZB)-.05,a,ZB),.12,.12); box(P,"dark",pol(1.35,a,.03),(.34,.34,.05),a)
    # the deck
    n=17
    for i in range(n):
        x=-1.72+i*.215; h=math.sqrt(max(0,1.76**2-(abs(x)+.09)**2)); box(P,"wood",(x,0,ZD+.03),(.195,2*h,.05),bev=.006)
    for y in(-.8,.8): beam(P,"primer",(-1.6,y,ZD-.05),(1.6,y,ZD-.05),.1,.1)
    # ladder to the door
    for x in(-.28,.28): tube(P,"steel",(x,-2.75,0),(x,-1.98,ZD+.05),.025)
    for i in range(7): t=(i+.7)/7.4; tube(P,"steel",(-.28,-2.75+.77*t,(ZD+.05)*t),(.28,-2.75+.77*t,(ZD+.05)*t),.018,n=10)
SEAT=[-PI/2+.62+k*(TAU-1.24)/7. for k in range(8)]
def sockets():
    for a in SEAT:
        c=pol(1.27,a,ZD+.065); tube("socket","steel",c,c+Vector((0,0,.02)),.19,n=24); tube("socket","rubber",c+Vector((0,0,.015)),c+Vector((0,0,.027)),.06,n=20)
        for k in range(4): p=pol(.145,a+PI/4+k*PI/2,0)+c; tube("socket","yellow",p,p+Vector((0,0,.035)),.017,n=6)
def chair(k,part="chair",at=None,ang=None):
    a=SEAT[k] if ang is None else ang; c=pol(1.27,a,ZD+.08) if at is None else Vector(at); f=-pol(1,a,0); s=Vector((-f.y,f.x,0)); up=Vector((0,0,1)); rz=math.atan2(f.y,f.x)
    st=k%4; cov=("leather","canvas","blue","rubber")[st]
    tube(part,"steel",c,c+up*.025,.18,n=24); tube(part,"dark",c,c+up*.4,.05); tube(part,"steel",c+up*.02,c+up*.2,.066)
    w=.46
    box(part,"dark",c+up*.41,(.44,w,.03),rz); box(part,cov,c+up*.47+f*.01,(.46,w,.1),rz,bev=.04)
    if st==1:   # deck chair slats
        for i in range(5): box(part,"wood",c+up*(.62+i*.115)-f*(.2+i*.022),(.03,w,.09),rz,0,-.18,bev=.008)
    else:
        box(part,cov,c+up*.82-f*.235,(.1,w,.6),rz,0,-.14,bev=.045)
        if st!=2: box(part,cov,c+up*1.2-f*.29,(.09,.27,.17),rz,0,-.14,bev=.04)
    for sgn in(-1,1):
        tube(part,"dark",c+up*.42+s*sgn*.26-f*.2,c+up*.68+s*sgn*.26-f*.2,.014,n=8); box(part,"dark" if st else "wood",c+up*.69+s*sgn*.26-f*.02,(.4,.055,.03),rz)
        p=c+up*1.08+s*sgn*.14-f*.2; tube(part,"red",p,c+up*.58+s*sgn*.1+f*.02,.018,n=6)
    box(part,"steel",c+up*.6+f*.06,(.05,.08,.06),rz)
# ------------------------------------------------ the 12 parts
WH=lambda i:("white","white","bare","white","white","red","white","navy","white","white","bare","white")[i%12]
def p01():   # legs with fins
    P="p01"
    for k in range(4):
        a=PI/4+k*PI/2; t=Vector((-math.sin(a),math.cos(a),0))*.035
        pr=[(rad(1.)+.06,1.0),(RB+.08,2.9),(2.25,2.55),(3.02,1.05),(3.05,.35),(2.8,.3)]
        v=[pol(r,a,z)+t*s for s in(-1,1) for r,z in pr]; n=len(pr)
        obj(P,"red",v,[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],bev=.01)
        tube(P,"steel",pol(2.93,a,.08),pol(2.93,a,1.15),.07); tube(P,"dark",pol(2.93,a,0),pol(2.93,a,.09),.24,.2,24); tube(P,"dark",pol(2.93,a,.6),pol(2.93,a,1.2),.1)
        for s in(-1,1): beam(P,"steel",pol(rad(1.2)+.05,a,1.25)+t*2*s,pol(2.7,a,1.0)+t*1.6*s,.02,.07)
def p02(): shell("p02",ZB,ZD,12,lambda i:("dark","bare","dark","navy","dark","bare")[i%6])      # tail plates
def p03():   # floor armour ring + door sill + hand rails
    P="p03"; ring(P,"steel",RB+.09,ZD,.07,.14); box(P,"steel",(0,-2.0,ZD+.0),(1.0,.4,.05))
    for s in(-1,1): tube(P,"yellow",(.52*s,-2.02,ZD),(.52*s,-2.02,ZD+1.),.02,n=10)
    for x in(-.45,-.15,.15,.45): box(P,"yellow" if x*x<.05 else "rubber",(x,-2.19,ZD+.03),(.3,.03,.03),bev=0)
def p04():   # body plates
    shell("p04",ZD,3.42,16,WH,(0,)); shell("p04",3.42,ZT,16,lambda i:"red" if i in(3,4,11) else WH(i+5),(0,))
    for i,(a,z,m) in enumerate(((-1.0,2.7,"green"),(-2.3,4.0,"bare"),(-.72,4.25,"navy"),(-2.0,2.55,"bare"))): plate("p04",m,a-.14,a+.14,z-.2,z+.22,.04,.02)
def p05():   # nose
    shell("p05",ZT,5.95,12,lambda i:"white" if i%5 else "bare",shift=.5); shell("p05",5.95,7.15,8,lambda i:"bare" if i==6 else "white"); shell("p05",7.15,8.3,6,lambda i:"red")
    lathe("p05","steel",[(.02,8.28),(.42,8.28),(.33,8.45),(.1,8.66),(.05,9.25),(.01,9.27)],n=28)
def p06():   # door and portholes
    P="p06"; w=TAU/16/2
    plate(P,"yellow",-PI/2-w*.93,-PI/2+w*.93,ZD+.06,ZT-.55,.05,.05,8); plate(P,"white",-PI/2-w,-PI/2+w,ZT-.52,ZT-.02)
    def port(a,z,r):
        c=pol(rad(z)+.09,a,z); d=pol(1,a,0); tube(P,"steel",c,c+d*.07,r+.07,r+.05,28); tube(P,"glass",c+d*.05,c+d*.08,r,n=28)
        for k in range(8): b=TAU*k/8; q=c+d*.06+(Vector((-d.y,d.x,0))*math.cos(b)+Vector((0,0,1))*math.sin(b))*(r+.035); tube(P,"dark",q,q+d*.025,.013,n=6)
    port(-PI/2,3.55,.13)
    for a in(-PI/2-.62,-PI/2+.62,-PI/2-1.35,-PI/2+1.35,PI/2-.6,PI/2+.6): port(a,3.62,.2)
    c=pol(RB+.2,-PI/2,2.95); 
    for k in range(4): d=Vector((math.cos(k*PI/4),0,math.sin(k*PI/4)))*.16; tube(P,"dark",c-d+Vector((0,-.03,0)),c+d+Vector((0,-.03,0)),.014,n=8)
def curvepipe(P,mt,pts,r):
    for p,q in zip(pts,pts[1:]): tube(P,mt,p,q,r,n=12)
    for p in pts[1:-1]: lathe(P,mt,[(.001,-r*1.25),(r*1.25,-r*.4),(r*1.25,r*.4),(.001,r*1.25)],p,12)
TANK=[0.,PI/2,PI]
def p07():   # fuel lines
    for a in TANK:
        for s in(-.2,.2): curvepipe("p07","copper",[pol(RB+.12,a+s*1.4,1.5),pol(RB+.2,a+s*1.4,1.5),pol(RB+.2,a+s*1.4,4.95),pol(RB+.5,a,5.25)],.032)
        for z in(2.4,3.3,4.2):
            for s in(-.28,.28): box("p07","steel",pol(RB+.16,a+s,z),(.12,.12,.04),a+s)
def p08():   # insulation + oxygen bottles
    for i in range(12):
        a=-PI/2+(i-.5)*TAU/12
        if i==0: continue
        plate("p08","foil",a+.02,a+TAU/12-.02,1.62,1.98,.05,.03)
    for a in(-PI/2-.95,-PI/2+.95):
        for k in(-1,0,1):
            c=pol(RB+.24,a+k*.13,2.15); lathe("p08","green" if k else "blue",[(.001,0),(.09,.02),(.1,.08),(.1,.72),(.06,.82),(.03,.86),(.03,.93),(.001,.93)],c,20)
        for z in(2.35,2.75): box("p08","dark",pol(RB+.22,a,z),(.24,.74,.035),a)
def p09():   # side tanks
    for i,a in enumerate(TANK):
        c=pol(RB+.62,a,0); r=.43
        lathe("p09",("white","bare","navy")[i],[(.001,1.35),(.25,1.4),(.4,1.55),(r,1.75),(r,4.75),(.4,4.95),(.25,5.1),(.001,5.16)],c,36)
        for z in(1.85,2.75,3.65,4.6): ring_(c,r+.012,z)
        for z in(2.2,4.3): box("p09","steel",pol(RB+.15,a,z),(.32,.3,.1),a)
        lathe("p09","red",[(r+.004,3.05),(r+.006,3.05),(r+.006,3.35),(r+.004,3.35)],c,36)
def ring_(c,r,z): lathe("p09","steel",[(r-.01,z-.035),(r+.015,z-.035),(r+.015,z+.035),(r-.01,z+.035)],c,36,close=True)
def p10():   # main engine
    P="p10"; lathe(P,"dark",[(.95,.12),(.9,.13),(.72,.45),(.5,.78),(.36,1.0),(.36,1.1),(.62,1.2),(.62,1.5),(.3,1.6)],n=48); lathe(P,"copper",[(.96,.1),(.98,.14),(.93,.2),(.91,.14)],n=48,close=True)
    for i in range(7): z=.25+i*.1; r=.95-(z-.12)*.8 if z<.8 else .4; ring(P,"copper",max(.38,r),z,.03,.025)
    for k in range(6): a=k*PI/3; tube(P,"steel",pol(.62,a,1.35),pol(1.4,a,1.7),.035); tube(P,"copper",pol(.5,a+.4,1.05),pol(.8,a+.4,1.55),.03)
def p11():   # console, nav chip, antenna, spotlights
    P="p11"
    # a mast on the nose and lamps beside the door
    tube(P,"steel",pol(1.25,-PI/2+.55,6.25),pol(1.75,-PI/2+.55,6.75),.02); lathe(P,"white",[(.02,0),(.16,.03),(.27,.12),(.26,.14),(.02,.05)],pol(1.78,-PI/2+.55,6.75),24)
    for s in(-1,1): c=pol(RB+.2,-PI/2+s*.3,4.35); box(P,"dark",c,(.2,.2,.18),-PI/2); box(P,"lamp",c+Vector((0,-.1,0)),(.15,.03,.13),bev=0)
def p12():   # side thrusters and igniter
    for a in TANK:
        c=pol(RB+.62,a,0); lathe("p12","dark",[(.34,.42),(.3,.6),(.17,.95),(.16,1.08),(.3,1.15),(.3,1.38)],c,30); lathe("p12","copper",[(.35,.4),(.37,.43),(.34,.5),(.31,.48)],c,30,close=True)
    curvepipe("p12","red",[Vector((2.7,-2.3,.05)),Vector((1.6,-1.5,.05)),Vector((.6,-.5,.06)),Vector((.4,-.3,.4))],.02); box("p12","yellow",(2.7,-2.35,.16),(.34,.24,.3),.5)
def cabin_console():
    P="console"; c=Vector((0,0,ZD+.06)); tube(P,"dark",c,c+Vector((0,0,.55)),.11,.14,20); lathe(P,"steel",[(.02,.55),(.36,.55),(.4,.62),(.33,.74),(.02,.76)],c,24)
    for k in range(4): a=k*PI/2+PI/4; box(P,"screen",c+pol(.355,a,.69),(.02,.24,.09),a,0,-.9,bev=0)
    lathe(P,"red",[(.001,.76),(.07,.76),(.07,.81),(.001,.83)],c,20)
world(); skeleton(); sockets(); figure(-1.75,-2.35,0,.75)
for i in range(1,13): globals()["p%02d"%i]()
for k in range(8): chair(k,"chair%d"%k)
cabin_console()
# ------------------------------------------------ lights, camera
def area(p,t,e,s,col):
    l=bpy.data.lights.new("a","AREA"); l.energy=e; l.size=s; l.color=col; o=bpy.data.objects.new("a",l); o.location=p; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat("-Z","Y").to_euler(); sc.collection.objects.link(o); return o
area((1.5,-1.5,15),(0,0,2),2100,5,(.8,.9,1)); area((-7,-9,6),(0,0,3.5),1000,3,(1,.83,.62)); area((8,-5,3.5),(0,0,3.4),620,2,(1,.7,.42)); area((5,6,8),(0,0,5),900,2.5,(.6,.78,1))
for x,y in((3.7,-1.9),(-3.9,-1.5)):
    l=bpy.data.lights.new("p","POINT"); l.energy=70; l.color=(1,.75,.45); l.shadow_soft_size=.12; o=bpy.data.objects.new("p",l); o.location=(x*.93,y*.93,1.3); sc.collection.objects.link(o)
inside=bpy.data.lights.new("in","POINT"); inside.energy=60; inside.color=(1,.82,.6); inside.shadow_soft_size=.25; io=bpy.data.objects.new("in",inside); io.location=(0,0,4.4); sc.collection.objects.link(io)
sc.world=bpy.data.worlds.new("w"); sc.world.use_nodes=True
bg=next(x for x in sc.world.node_tree.nodes if x.type=="BACKGROUND"); bg.inputs[0].default_value=(.16,.2,.27,1); bg.inputs[1].default_value=.55
cd=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
sc.render.engine="CYCLES"
pr=bpy.context.preferences.addons["cycles"].preferences
for t in("OPTIX","CUDA"):
    try: pr.compute_device_type=t
    except TypeError: continue
    pr.get_devices()
    if any(d.type==t for d in pr.devices):
        for d in pr.devices: d.use=d.type==t
        sc.cycles.device="GPU"; break
sc.cycles.samples=int(ARG.get("spp","48")); sc.cycles.use_denoising=True; sc.view_settings.view_transform="AgX"; sc.view_settings.exposure=.35
sc.render.image_settings.file_format="JPEG"; sc.render.image_settings.quality=88
def show(groups,front=None):
    for g,os_ in G.items():
        for o in os_:
            h=g not in groups
            if front and not h and g in front:   # cut the wall on the camera side
                c=sum((Vector(b) for b in o.bound_box),Vector())/8; h=front(g,c) if callable(front) else c.y<0
            o.hide_render=h
def shot(n,pos,tgt,lens,wh):
    if ONLY and n not in ONLY: return
    cam.location=pos; cam.rotation_euler=(Vector(tgt)-Vector(pos)).to_track_quat("-Z","Y").to_euler(); cd.lens=lens
    sc.render.resolution_x,sc.render.resolution_y=int(wh[0]*K),int(wh[1]*K); sc.render.filepath=os.path.join(OUT,n+".jpg"); bpy.ops.render.render(write_still=True); print("SHOT",n)
P=lambda *a:["p%02d"%i for i in a]
base=["env","skeleton","figure","socket"]; V=((-6.6,-13.2,4.3),(0,0,4.05),41,(900,1200))
CH=[0,0,1,2,3,3,4,4,5,6,6,7,8]; ORDER=[3,5,1,6,2,4,0,7]
for i in range(13):
    show(base+P(*range(1,i+1))+["chair%d"%k for k in ORDER[:CH[i]]]+(["console"] if i>10 else [])); inside.energy=60 if i<4 else 25; shot("s%02d"%i,*V)
inside.energy=130; chair(1,"loose",(2.35,-1.15,.0),2.4)
show(base[:2]+["socket","console","loose"]+P(2,3,4,6)+["chair%d"%k for k in (0,3,4,5,6,7)])
for g in G:
    for o in G[g]:
        c=sum((Vector(b) for b in o.bound_box),Vector())/8
        if g in("p04","p06","skeleton") and (c.z>3.45 or (c.y<-.35 and c.z>2.35)): o.hide_render=True
sc.view_settings.exposure=.5
shot("cabin",(-2.2,-6.2,7.9),(.35,-.25,2.0),41,(1400,1000))
