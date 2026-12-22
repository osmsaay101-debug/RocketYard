"""G-58, step 2: rough 3D ideas on top of Koca, only for choosing a direction (not game models) -> Saved/G58/<idea>_on.png, _arka.png
  blender -b --factory-startup -P Tools/Blender/sketch_koca_g58.py -- hurdaci|denizci|asci|roketci|koca
"""
import bpy, bmesh, math, os, sys, random
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d
PI=math.pi; HERE=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),"Saved","G58"); V=Vector
A=sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE,"base.blend"))
sc=bpy.context.scene; body=bpy.data.objects["Koca"]; me=body.data
VV=[v.co.copy() for v in me.vertices]; PP=[tuple(p.vertices) for p in me.polygons]
T=BVHTree.FromPolygons(VV,PP); col=bpy.data.collections.new("sk"); sc.collection.children.link(col); rng=random.Random(4)
def lin(h): return tuple(((c/12.92) if c<=.04045 else ((c+.055)/1.055)**2.4) for c in (int(h[i:i+2],16)/255 for i in(1,3,5)))+(1,)
MATS={}
def mat(c,rough=.6,metal=0.,dirt=.55,edge=None,scale=9,bump=.25,emit=0):
    k=(c,rough,metal,dirt,edge,scale,bump,emit)
    if k in MATS: return MATS[k]
    m=bpy.data.materials.new("s"); m.use_nodes=True; nt=m.node_tree; b=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED"); N=nt.nodes.new; L=nt.links.new
    tc=N("ShaderNodeTexCoord"); no=N("ShaderNodeTexNoise"); no.inputs["Scale"].default_value=scale; no.inputs["Detail"].default_value=9; no.inputs["Roughness"].default_value=.68; L(tc.outputs["Object"],no.inputs["Vector"])
    def ramp(src,a,z):
        r=N("ShaderNodeMapRange"); r.inputs["From Min"].default_value=a; r.inputs["From Max"].default_value=z; L(src,r.inputs["Value"]); return r.outputs[0]
    def mx(f,a,bb):
        x=N("ShaderNodeMix"); x.data_type="RGBA"; s=[i for i in x.inputs if i.type=="RGBA"]; L(f,x.inputs[0])
        for q,v in zip(s,(a,bb)):
            if isinstance(v,tuple): q.default_value=v
            else: L(v,q)
        return [o for o in x.outputs if o.type=="RGBA"][0]
    base=lin(c); dark=tuple(x*(1-dirt) for x in base[:3])+(1,)
    o=mx(ramp(no.outputs[0],.38,.66),dark,base)
    if edge:
        g=N("ShaderNodeNewGeometry"); o=mx(ramp(g.outputs["Pointiness"],.52,.60),o,lin(edge))
    L(o,b.inputs["Base Color"]); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal
    bp=N("ShaderNodeBump"); bp.inputs["Strength"].default_value=bump; bp.inputs["Distance"].default_value=.004; L(no.outputs[0],bp.inputs["Height"]); L(bp.outputs[0],b.inputs["Normal"])
    if emit: b.inputs["Emission Color"].default_value=base; b.inputs["Emission Strength"].default_value=emit
    MATS[k]=m; return m
STEEL=mat("#7C8084",.42,.85,.6,"#C9CCCE"); IRON=mat("#4A4643",.55,.7,.6,"#8D8882"); RUST=mat("#7A4A30",.85,.2,.6,"#A9785A"); BRASS=mat("#A8792C",.35,.9,.5,"#E0B765")
LEATH=mat("#5A3B26",.65,0,.5,"#94694A"); DLEATH=mat("#38281D",.6,0,.5,"#75563D"); RUB=mat("#252424",.85,0,.4,"#57524C"); ROPE=mat("#A88A5B",.9,0,.45,"#CDB385",30); HAIR=mat("#1D1A19",.5,0,.4,"#4a4340",40)
WHITE=mat("#C9C3B2",.55,0,.35,"#8B7B66"); RED=mat("#7E3227",.5,.1,.45,"#A9A39A"); GREEN=mat("#5E6E57",.6,.1,.45,"#A9A39A"); MUST=mat("#94752F",.95,0,.35,None,30); CORK=mat("#A5774A",.9,0,.4,None,40); TAPE=mat("#8B8E8E",.5,.1,.3,"#B9BBBB")
GLASS=mat("#3E5A52",.08,.3,.4,None,4,.02); PAPER=mat("#C7B38A",.9,0,.3); SAUS=mat("#8A3F2A",.35,0,.35,None,25)
def fin(bm,m,M=None,smooth=True,bevel=0,seg=2,sub=0):
    d=bpy.data.meshes.new("m"); bm.to_mesh(d); bm.free(); o=bpy.data.objects.new("s",d); col.objects.link(o)
    if M is not None: o.matrix_world=M
    d.materials.append(m)
    for p in d.polygons: p.use_smooth=smooth
    if bevel:
        b=o.modifiers.new("b","BEVEL"); b.width=bevel; b.segments=seg; b.limit_method="ANGLE"; b.angle_limit=.6; b.harden_normals=False
    if sub: s=o.modifiers.new("s","SUBSURF"); s.levels=s.render_levels=sub
    return o
def at(loc,z=(0,0,1),x=(1,0,0),roll=0):
    z=V(z).normalized(); x=V(x); x=(x-z*x.dot(z)); x=x.normalized() if x.length>1e-4 else z.orthogonal().normalized(); y=z.cross(x)
    M=Matrix((x,y,z)).transposed().to_4x4()@Matrix.Rotation(roll,4,"Z"); M.translation=V(loc); return M
def box(s,M,m,bev=.004):
    b=bmesh.new(); bmesh.ops.create_cube(b,size=1); bmesh.ops.scale(b,vec=s,verts=b.verts); return fin(b,m,M,True,bev)
def cyl(r,h,M,m,r2=None,segs=32,bev=.003,cap=True):
    b=bmesh.new(); bmesh.ops.create_cone(b,cap_ends=cap,segments=segs,radius1=r,radius2=r if r2 is None else r2,depth=h); return fin(b,m,M,True,bev)
def ball(r,M,m,s=(1,1,1)):
    b=bmesh.new(); bmesh.ops.create_uvsphere(b,u_segments=28,v_segments=18,radius=r); bmesh.ops.scale(b,vec=s,verts=b.verts); return fin(b,m,M)
def lathe(prof,M,m,segs=48,f=None):
    b=bmesh.new(); R=[[b.verts.new((r*math.cos(2*PI*k/segs),r*math.sin(2*PI*k/segs),z)) for k in range(segs)] for r,z in prof]
    for p,q in zip(R,R[1:]):
        for k in range(segs): b.faces.new((p[k],p[(k+1)%segs],q[(k+1)%segs],q[k]))
    if f:
        for v in b.verts: v.co=f(v.co)
    bmesh.ops.recalc_face_normals(b,faces=b.faces); return fin(b,m,M)
def torus(R,r,M,m,n=48,k=16,arc=(0,2*PI),sq=1.):
    full=abs(arc[1]-arc[0]-2*PI)<1e-3; b=bmesh.new(); G=[]
    for i in range(n+(0 if full else 1)):
        a=arc[0]+(arc[1]-arc[0])*i/n
        G.append([b.verts.new(((R+r*math.cos(t))*math.cos(a),(R+r*math.cos(t))*math.sin(a),r*sq*math.sin(t))) for t in [2*PI*j/k for j in range(k)]])
    for i in range(n):
        p,q=G[i],G[(i+1)%len(G)]
        for j in range(k): b.faces.new((p[j],q[j],q[(j+1)%k],p[(j+1)%k]))
    if not full: b.faces.new(G[0]); b.faces.new(G[-1])
    bmesh.ops.recalc_face_normals(b,faces=b.faces); return fin(b,m,M)
def tube(P,r,m,cyc=False):
    c=bpy.data.curves.new("c","CURVE"); c.dimensions="3D"; c.bevel_depth=r; c.bevel_resolution=4; c.use_fill_caps=True; s=c.splines.new("POLY"); s.points.add(len(P)-1); s.use_cyclic_u=cyc; s.use_smooth=True
    for q,p in zip(s.points,P): q.co=(*p,1)
    c.materials.append(m); o=bpy.data.objects.new("c",c); col.objects.link(o); return o
def smooth(P,n=8,cyc=False):
    P=[V(p) for p in P]; Q=[]; L=len(P)
    for i in range(L if cyc else L-1):
        g=(lambda k:P[k%L]) if cyc else (lambda k:P[max(0,min(L-1,k))]); a,b,c,d=g(i-1),g(i),g(i+1),g(i+2)
        for s in range(n):
            u=s/n; Q.append(.5*((2*b)+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u**3))
    return Q if cyc else Q+[P[-1]]
def resample(P,step,cyc=True):
    P=[V(p) for p in P]; 
    if cyc: P=P+[P[0]]
    s=[0]
    for a,b in zip(P,P[1:]): s.append(s[-1]+(b-a).length)
    n=max(3,int(s[-1]/step)); Q=[]; j=0
    for i in range(n if cyc else n+1):
        t=s[-1]*i/n
        while j<len(s)-2 and s[j+1]<t: j+=1
        Q.append(P[j].lerp(P[j+1],(t-s[j])/max(1e-9,s[j+1]-s[j])))
    return Q
def rope(P,r,m=None,cyc=True,turn=.05):
    P=resample(P,.006,cyc); n=len(P); L=n*.006; w=max(1,round(L/turn)); up=None; F=[]
    for i,p in enumerate(P):
        d=(P[(i+1)%n]-P[i-1]) if cyc or 0<i<n-1 else (P[1]-P[0] if i==0 else P[-1]-P[-2]); d.normalize()
        up=d.orthogonal().normalized() if up is None else (up-d*up.dot(d)).normalized(); F.append((up.copy(),d.cross(up)))
    for k in range(3): tube([p+(u*math.cos(2*PI*(w*i/n+k/3))+v*math.sin(2*PI*(w*i/n+k/3)))*r*.55 for i,(p,(u,v)) in enumerate(zip(P,F))],r*.58,m or ROPE,cyc)
def torso(p): 
    if p.z>1.02: return -.24<p.x<.345 and p.y>-.175 and p.z<1.19
    return -.215<p.x<.30
def head(p): return p.z>1.38
def sling(c,n,off=.008,keep=torso,step=.012):
    """A taut band: the convex outline of the body where the plane cuts it."""
    c,n=V(c),V(n).normalized(); u=n.orthogonal().normalized(); v=n.cross(u); pts=[]
    for f in PP:
        q=[VV[i] for i in f]
        if not all(keep(x) for x in q): continue
        d=[(x-c).dot(n) for x in q]
        for i in range(len(q)):
            a,b=d[i-1],d[i]
            if (a<0)!=(b<0):
                p=q[i-1].lerp(q[i],a/(a-b))-c; pts.append((p.dot(u),p.dot(v)))
    H=convex_hull_2d(pts); P=[V((*pts[i],0)) for i in H]; g=sum(P,V())/len(P); P=resample([p+(p-g).normalized()*off for p in P],step)
    for _ in range(6): P=[(P[i-1]+P[i]*2+P[(i+1)%len(P)])/4 for i in range(len(P))]
    g=sum(P,V())/len(P); return [c+u*p.x+v*p.y for p in P],[(u*(p-g).x+v*(p-g).y).normalized() for p in P],n
def band(S,w,t,m):
    P,O,n=S; b=bmesh.new(); R=[[b.verts.new(p+o*q+n*s) for q,s in((0,-w/2),(t,-w/2),(t,w/2),(0,w/2))] for p,o in zip(P,O)]
    for i in range(len(R)):
        a,z=R[i-1],R[i]
        for j in range(4): b.faces.new((a[j],z[j],z[(j+1)%4],a[(j+1)%4]))
    bmesh.ops.recalc_face_normals(b,faces=b.faces); return fin(b,m,None,True,.0025)
def hit(o,d): 
    h=T.ray_cast(V(o),V(d).normalized()); return (h[0],h[1]) if h[0] else (V(o),-V(d))
def front(x,z): return hit((x,-.8,z),(0,1,0))
def back(x,z): return hit((x,.8,z),(0,-1,0))
def bolt(p,n,r=.007,m=STEEL): cyl(r,r*1.2,at(p,n),m,segs=6,bev=.001)
HC=V((.062,.03,1.55))
def headshell(z0,off,m,top=.0,f=None,tilt=(0,0,1),rows=22,segs=96,close=True):
    """A cap that follows the skull above z0(angle)."""
    b=bmesh.new(); R=[]
    for i in range(rows+1):
        r=[]
        for k in range(segs):
            a=2*PI*k/segs; zl=z0(a) if callable(z0) else z0; e0=math.asin(max(-1,min(1,(zl-HC.z)/.23))); e=e0+(PI/2-.02-e0)*i/rows
            d=V((math.cos(e)*math.cos(a),math.cos(e)*math.sin(a),math.sin(e))); h=T.ray_cast(HC+d*.6,-d); R0=(h[0]-HC).length if h[0] else .2; R0=min(R0,.245)
            p=HC+d*(R0+off+top*max(0,math.sin(e))**2); r.append(f(p,a,i/rows,d) if f else p)
        R.append([b.verts.new(p) for p in r])
    for p,q in zip(R,R[1:]):
        for k in range(segs): b.faces.new((p[k],p[(k+1)%segs],q[(k+1)%segs],q[k]))
    b.faces.new(R[-1]); bmesh.ops.recalc_face_normals(b,faces=b.faces); o=fin(b,m); s=o.modifiers.new("t","SOLIDIFY"); s.thickness=.006; s.offset=-1; return o
SL=((.04,.08,.95),(.62,0,.78))   # right shoulder -> left hip: stays clear of the name card
def goggles(z,strap=LEATH,lens=GLASS,rim=BRASS):
    band(sling((HC.x,HC.y,z),(0,.18,1),.004,head),.026,.005,strap)
    for s in(-1,1):
        p,n=front(HC.x+s*.052,z-.012); n=(n+V((0,-1,0))).normalized(); cyl(.043,.034,at(p+n*.016,n),rim,.040,bev=.004); cyl(.034,.006,at(p+n*.034,n),lens,bev=.002)
        for k in range(8): a=k*PI/4; M=at(p+n*.031,n); bolt(M@V((math.cos(a)*.039,math.sin(a)*.039,0)),n,.003)
    p,n=front(HC.x,z-.012); box((.03,.012,.012),at(p+V((0,-.02,0)),(0,0,1)),rim)

def scrap():
    c=V((.262,.112,1.030)); b=bmesh.new(); G=[]; n=26                                   # half a tyre on the shoulder
    prof=[(-.092,.112),(-.102,.140),(-.088,.170),(-.052,.184),(0,.188),(.052,.184),(.088,.170),(.102,.140),(.092,.112),(.074,.146),(0,.164),(-.074,.146)]
    for i in range(n+1):
        a=math.radians(-18+140*i/n); G.append([b.verts.new(c+V((math.cos(a)*r,y,math.sin(a)*r))) for y,r in prof])
    for p,q in zip(G,G[1:]):
        for j in range(len(prof)): b.faces.new((p[j],q[j],q[(j+1)%len(prof)],p[(j+1)%len(prof)]))
    b.faces.new(G[0]); b.faces.new(G[-1]); bmesh.ops.recalc_face_normals(b,faces=b.faces); fin(b,RUB)
    for i in range(15):
        a=math.radians(-14+132*i/14); d=V((math.cos(a),0,math.sin(a)))
        for s in(-1,1): box((.022,.066,.016),at(c+d*.190+V((0,s*.046,0)),d,(-math.sin(a),0,math.cos(a)),s*.35),RUB,.003)
    for i in(1,5,9): a=math.radians(-14+132*i/12); d=V((math.cos(a),0,math.sin(a))); [bolt(c+d*.150+V((0,s*.104,0)),(0,s,0),.010) for s in(-1,1)]
    S=sling(*SL); band(S,.045,.006,DLEATH)
    for i in range(0,len(S[0]),4): bolt(S[0][i]+S[1][i]*.008,S[1][i],.006,BRASS)
    q=min(range(len(S[0])),key=lambda i:(S[0][i]-V((-.05,-.3,1.02))).length); torus(.030,.006,at(S[0][q]+S[1][q]*.012,S[1][q]),BRASS)
    goggles(1.655)
    y=back(.05,.98)[0].y+.045; M=at((.05,y,.97),(0,1,0),(-.55,0,1))                      # wrench across the back
    box((.52,.050,.020),M,STEEL,.006); torus(.058,.024,M@Matrix.Translation((.315,0,0)),STEEL,arc=(.6,2*PI-.6),sq=.55); torus(.036,.016,M@Matrix.Translation((-.285,0,0)),STEEL,sq=.7)
    for x,z,sgn in((.194,.385,1),(-.104,.385,-1)):                                         # knee guards from cans
        b=bmesh.new(); R=[]
        for i in range(9):
            zz=z-.065+.13*i/8; row=[]
            for k in range(15):
                a=math.radians(-90-50+100*k/14); d=V((math.cos(a),math.sin(a),0)); h=T.ray_cast(V((x,.05,zz))+d*.4,-d); rr=min(.150,(h[0]-V((x,.05,zz))).length) if h[0] else .12
                row.append(b.verts.new(V((x,.05,zz))+d*(max(rr,.105)+.016+.0028*math.sin(i*PI))) )
            R.append(row)
        for p,w in zip(R,R[1:]):
            for k in range(14): b.faces.new((p[k],p[k+1],w[k+1],w[k]))
        bmesh.ops.recalc_face_normals(b,faces=b.faces); o=fin(b,RUST if sgn>0 else STEEL); s=o.modifiers.new("t","SOLIDIFY"); s.thickness=.006
        for zz in(z-.05,z+.05):
            for a in(-122,-58): d=V((math.cos(math.radians(a)),math.sin(math.radians(a)),0)); h=T.ray_cast(V((x,.05,zz))+d*.4,-d); bolt(h[0]+d*.020,d,.006,BRASS)
    for x,z,r in((.012,1.225,.021),(.092,1.235,.019),(.052,1.195,.018)):
        p,_=front(x,z); torus(r,.0075,at(p+V((0,-.003,0)),(0,-.35,1)),(BRASS,STEEL,RUST)[int(x*100)%3],n=6,k=8)

def sailor():
    def knit(p,a,t,d): return p+d*(.0035*abs(math.cos(a*26)))+V((0,.035*t*t,0))
    headshell(1.640,.012,MUST,.050,knit,segs=208)
    P,O,n=sling((HC.x,HC.y,1.652),(0,.14,1),.012,head,.006); b=bmesh.new(); R=[]
    for i,(p,o) in enumerate(zip(P,O)):
        w=.0035*abs(math.cos(i*PI/4)); R.append([b.verts.new(p+o*(x+(w if x>0 else 0))+n*z) for x,z in((-.004,-.034),(.012,-.032),(.017,0),(.012,.032),(-.004,.034))])
    for i in range(len(R)):
        for j in range(5): b.faces.new((R[i-1][j],R[i][j],R[i][(j+1)%5],R[i-1][(j+1)%5]))
    bmesh.ops.recalc_face_normals(b,faces=b.faces); fin(b,mat("#7C6127",.95,0,.35,None,30))
    nn=V(SL[1]).normalized()
    for k,(o,s) in enumerate(((.016,-.034),(.018,0),(.016,.034),(.040,-.017),(.040,.017))): rope(sling(V(SL[0])+nn*s,SL[1],o)[0],.0165)
    S=sling(*SL,.020); q=min(range(len(S[0])),key=lambda i:(S[0][i]-V((.10,-.3,.88))).length); w=S[0][q]+S[1][q]*.012
    for k in(-1,0,1): torus(.060,.009,at(w+V((.7,0,-.6)).normalized()*k*.016-S[1][q]*.018,(.7,0,-.6),(0,1,0)),ROPE,sq=1)
    for x in(.022,.092):                                                                    # tied braids
        p,_=front(x,1.235); p=V((x,p.y-.006,1.185))
        for i in range(6): 
            for s in(-1,1): ball(.019-.0016*i,at(p+V((s*.0085,-.004,-.026*i-(.013 if s>0 else 0))),(s*.55,0,1)),HAIR,(.80,.80,1.25))
        torus(.0145,.0062,at(p+V((0,-.004,-.150))),ROPE); ball(.012,at(p+V((0,-.004,-.170))),HAIR,(1,1,1.5))
    y=back(.05,.96)[0].y+.050; M=at((.05,y,.93),(0,1,0)); torus(.165,.052,M,WHITE,64,20)  # lifebuoy
    for k in range(4): torus(.165,.0545,M,RED,10,20,arc=(k*PI/2+.55,k*PI/2+1.02))
    for k in range(4): a=k*PI/2+.02; p=[M@V((math.cos(a+t)*(.226+.020*math.sin(PI*t/(PI/2))),math.sin(a+t)*(.226+.020*math.sin(PI*t/(PI/2))),0)) for t in np.linspace(0,PI/2,14)]; tube(p,.0065,ROPE)
    p,nm=front(-.115,.70); base=p+V((0,-.022,0)); tube(smooth([base+V((0,0,.05)),base,base+V((0,0,-.10)),base+V((.015,0,-.155)),base+V((.060,0,-.165)),base+V((.080,0,-.120)),base+V((.074,0,-.085))]),.0085,IRON); torus(.018,.0055,at(base+V((0,0,.060)),(0,1,0)),IRON)
    for i,(x,z) in enumerate(((.235,.665),(.275,.62),(.245,.585))):
        p,nm=hit((x+.3,-.45,z),(-.3,.5,0)); ball(.034,at(p+nm*.028),(CORK,WHITE,CORK)[i],(1,1,1.12)); torus(.0335,.0045,at(p+nm*.028),RED)
        tube(smooth([p+nm*.028+V((0,0,.035)),p+nm*.018+V((-.01,0,.075)),front(.20,.735)[0]]),.0035,ROPE)

def cook():
    def dent(p):
        a=math.atan2(p.y,p.x); k=.007*math.exp(-((a+1.0)/.35)**2-((p.z-.10)/.05)**2); return p*(1-k/max(.05,p.xy.length)) if p.xy.length>.05 else p
    M=at((HC.x+.004,HC.y+.008,1.632),(.10,.05,1)); m=mat("#7F7A70",.38,.8,.65,"#C9C5BC")
    lathe([(.222,-.004),(.232,0),(.232,.012),(.222,.016),(.219,.09),(.214,.150),(.196,.172),(.12,.180),(.001,.181)],M,m,72,dent); lathe([(.222,-.003),(.205,.0),(.196,.12),(.175,.16)],M,IRON,72)
    for s in(-1,1): tube([M@V((s*(.222+.045*math.sin(t)),-.045*math.cos(t),.060)) for t in np.linspace(0,PI,14)],.0085,m); [cyl(.015,.006,M@at((s*.223,q*.046,.060),(s,0,0)),IRON) for q in(-1,1)]
    nx,nz=34,44; Y=np.zeros((nz+1,nx+1)); X=np.zeros_like(Y); Z=np.zeros_like(Y)                # apron: hangs straight below the belly
    for i in range(nz+1):
        z=.945-.60*i/nz; hw=.115+.085*min(1,max(0,(i/nz-.05)/.22))
        for j in range(nx+1):
            x=.045+hw*(2*j/nx-1); h=T.ray_cast(V((x,-.8,z)),V((0,1,0))); y=h[0].y if h[0] and h[0].y<.05 else .0
            X[i,j],Z[i,j]=x,z; Y[i,j]=y if i==0 else min(y,Y[i-1,j]+.0035)
    for _ in range(5): Y[1:-1,1:-1]=(Y[1:-1,1:-1]*2+Y[:-2,1:-1]+Y[2:,1:-1]+Y[1:-1,:-2]+Y[1:-1,2:])/6
    b=bmesh.new(); f=lambda i,j:.012+.006*max(0,(i/nz-.4))*math.sin(j*.75+1.2*math.sin(i*.1))*2; G=[[b.verts.new((X[i,j],Y[i,j]-f(i,j),Z[i,j])) for j in range(nx+1)] for i in range(nz+1)]
    for p,q in zip(G,G[1:]):
        for j in range(nx): b.faces.new((p[j],p[j+1],q[j+1],q[j]))
    bmesh.ops.recalc_face_normals(b,faces=b.faces); o=fin(b,LEATH); s=o.modifiers.new("t","SOLIDIFY"); s.thickness=.005
    ed=lambda i,j:V((X[i,j],Y[i,j]-.019,Z[i,j])); tube([ed(i,1) for i in range(1,nz)],.0018,PAPER); tube([ed(i,nx-1) for i in range(1,nz)],.0018,PAPER); tube([ed(nz-1,j) for j in range(1,nx)],.0018,PAPER)
    i0=24; pk=[V((X[i,j],Y[i,j]-.020,Z[i,j])) for i,j in((i0,9),(i0+10,9),(i0+10,25),(i0,25))]; tube(resample(pk,.01),.0032,DLEATH,True)
    c=(pk[0]+pk[3])/2; lathe([(.001,-.075),(.028,-.068),(.040,-.045),(.043,-.02),(.046,-.02),(.043,-.05),(.03,-.076),(.001,-.082)],at(c+V((-.035,-.030,.115)),(0,-.35,1)),STEEL); tube([c+V((-.035,-.012,.09)),c+V((-.035,-.006,-.06))],.006,STEEL)
    tube([c+V((.035,-.018,-.05)),c+V((.035,-.030,.05))],.009,mat("#84502C",.7,0,.4,"#B58A5A")); box((.068,.007,.095),at(c+V((.050,-.034,.092)),(0,.18,1)),STEEL,.002)
    for s,j in((-1,1),(1,nx-1)): p=ed(0,j); q=V((.045+s*.10,-.02,1.165)); tube(smooth([p,front(p.x+s*.006,1.0)[0]+V((0,-.022,0)),front(q.x,1.08)[0]+V((0,-.022,0))] if s<0 else [p,front(p.x+.002,.97)[0]+V((0,-.022,0))]),.007,DLEATH)
    P=sling(V(SL[0])+V((-.02,0,-.03)),SL[1],.026)[0]; P=resample(P,.094)                        # sausages
    for i,p in enumerate(P):
        d=(P[(i+1)%len(P)]-P[i-1]).normalized(); 
        if p.y<.10 or p.x<-.12: ball(.027,at(p,d),SAUS,(1,1,1.62)); cyl(.006,.014,at(p+d*.047,d),PAPER,segs=10,bev=0)
    y=back(.05,1.0)[0].y+.035; M=at((.045,y,.95),(-.0,1,0),(.35,0,1)); lathe([(.001,-.012),(.150,-.012),(.182,.018),(.190,.018),(.158,-.020),(.001,-.020)],M,IRON,64); box((.30,.034,.014),M@Matrix.Translation((.335,0,.016)),IRON,.006); torus(.014,.005,M@Matrix.Translation((.495,0,.016)),IRON)

def rocketeer():
    def z0(a): f=math.cos(a+PI/2); return 1.640 if f>.35 else 1.640-.165*min(1,(.35-f)/.45)   # high over the brow, low over ears and neck
    headshell(z0,.010,LEATH,.006,segs=120)
    for a in(0,PI/2): 
        L=[]
        for t in np.linspace(.42 if a else .25,PI-(.05 if a else .25),34):
            d=V((math.cos(t)*math.cos(a),-math.cos(t)*math.sin(a),math.sin(t))); h=T.ray_cast(HC+d*.6,-d); 
            if h[0]: L.append(HC+d*(min((h[0]-HC).length,.245)+.014))
        tube(L,.0045,DLEATH)
    goggles(1.672,DLEATH)
    for s in(-1,1): h=hit((HC.x+s*.5,.035,1.53),(-s,0,0)); cyl(.050,.022,at(h[0]+V((s*.016,0,0)),(s,0,0)),DLEATH,.044); cyl(.026,.010,at(h[0]+V((s*.030,0,0)),(s,0,0)),BRASS)
    tube([V((.235,.045,1.55)),V((.262,.050,1.70)),V((.268,.055,1.86))],.0035,STEEL); ball(.013,at((.268,.055,1.868)),RED)
    yb=back(.05,1.0)[0].y; 
    for s,m in((-1,RED),(1,GREEN)):                                                          # two gas bottles as a jet pack
        M=at((.045+s*.098,yb+.085,.70)); lathe([(.001,0),(.075,.004),(.088,.022),(.090,.05),(.090,.36),(.080,.405),(.045,.435),(.026,.445),(.026,.470),(.001,.470)],M,m); cyl(.034,.030,M@Matrix.Translation((0,0,.485)),BRASS,segs=6); torus(.024,.006,M@Matrix.Translation((0,0,.512)),RED,n=24)
        lathe([(.030,.005),(.026,-.03),(.050,-.085),(.072,-.120),(.066,-.120),(.022,-.03)],M,IRON)
        for z in(.10,.30): torus(.0915,.006,M@Matrix.Translation((0,0,z)),STEEL,sq=2.2)
        b=bmesh.new(); q=[b.verts.new(v) for v in((0,0,.02),(s*.115,0,-.045),(s*.115,0,.05),(0,0,.20))]; b.faces.new(q); o=fin(b,mat("#94752F",.6,.2,.5,"#A9A39A"),M@Matrix.Translation((s*.086,0,0)),False); t=o.modifiers.new("t","SOLIDIFY"); t.thickness=.006
    box((.11,.05,.36),at((.045,yb+.035,.90)),mat("#84502C",.8,0,.45,"#B58A5A"),.006)
    band(sling((-.105,.08,.95),(1,0,.0),.008,lambda p:torso(p) and p.z>.70),.042,.006,DLEATH); band(sling((.268,.08,.95),(1,0,.10),.008,lambda p:torso(p) and p.z>.70),.036,.006,DLEATH)
    p,n=front(-.105,.985); n=(n+V((0,-1,0))).normalized(); M=at(p+n*.022,n,(1,0,0)); cyl(.041,.026,M,BRASS); cyl(.034,.004,M@Matrix.Translation((0,0,.014)),WHITE); box((.004,.030,.003),M@Matrix.Translation((.006,.009,.018))@Matrix.Rotation(-.6,4,"Z"),RED,0)
    h=smooth([p+n*.02+V((-.035,0,-.02)),p+V((-.085,-.045,-.055)),V((-.235,-.10,.985)),V((-.262,.05,1.12)),V((-.18,.22,1.215)),V((-.06,yb+.085,1.195))],14); tube(h,.0125,RUB)
    for q in h[::3]: pass
    for i in range(2,len(h)-2,2): torus(.0128,.0028,at(h[i],h[i+1]-h[i-1]),RUB,16,8)
    for x,s in((.203,1),(-.136,-1)):
        for k,z in enumerate((.165,.190,.213)): 
            c=V((x-.004*s,.075,z)); L=[]
            for t in range(30): a=2*PI*t/30; d=V((math.cos(a),math.sin(a),.05*math.sin(a*2+k))); g=T.ray_cast(c+d*(.135 if d.x*s<0 else .25),-d); L.append(g[0]+d*.004 if g[0] else c+d*.09)
            band((L,[(q-c).normalized() for q in L],V((0,0,1))),.030,.003,TAPE)
    p,_=hit((.6,-.10,.70),(-1,.0,0)); M=at(p+V((.030,-.01,-.03)),(.15,-.1,1)); cyl(.026,.24,M,PAPER); cyl(.0275,.02,M@Matrix.Translation((0,0,.03)),RED)
    M=at((.268,-.02,.755),(0,.3,1)); 

IDEAS=dict(hurdaci=scrap,denizci=sailor,asci=cook,roketci=rocketeer)
who=A[0]; IDEAS[who]() if who in IDEAS else None
W,H=520,860
sc.render.resolution_x,sc.render.resolution_y=W,H; sc.cycles.samples=32; cam=sc.camera
NAME=dict(koca="Bugünkü Koca",hurdaci="1  Hurdacı",denizci="2  Eski denizci",asci="3  Aşçı",roketci="4  Roketçi")
tc=bpy.data.curves.new("t","FONT"); tc.body=NAME[who]; tc.size=.085; tc.align_x="CENTER"; to=bpy.data.objects.new("t",tc); sc.collection.objects.link(to); to.parent=cam; to.location=(0,-.93,-4.0)
tm=bpy.data.materials.new("t"); tm.use_nodes=True; tb=next(n for n in tm.node_tree.nodes if n.type=="BSDF_PRINCIPLED"); tb.inputs["Base Color"].default_value=(0,0,0,1); tb.inputs["Emission Color"].default_value=(1,1,1,1); tb.inputs["Emission Strength"].default_value=1; tc.materials.append(tm)
for n,d in(("on",(.4,-1,.10)),("arka",(-.62,1,.22))):
    d=V(d).normalized(); cam.location=V((.035,0,.90))+d*4.15; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); to.hide_render=n!="on"; sc.render.filepath=os.path.join(HERE,who+"_"+n+".png"); bpy.ops.render.render(write_still=True)
print("DONE",who,"objects",len(col.objects))
