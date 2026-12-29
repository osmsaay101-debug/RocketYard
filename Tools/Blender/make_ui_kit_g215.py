# G-215: the pieces of the windows and of the interaction keys, modelled and rendered: tin plates, keys, price tags, tape, the canvas bag, the
# traders' table, the sign post of the menu. Each picture holds its own small shadow, so the code only has to put it down (RYKit).
#   run: RY_ROOT=<checkout with SourceArt> blender -b --python Tools/Blender/make_ui_kit_g215.py -- <out folder> [names...]
#   then: Tools/UE5/import_ui_kit_g215.py
import sys,os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE+'/ui_kit_g215'); from kit2 import *
import kit,numpy as np
A=sys.argv[sys.argv.index('--')+1:]; OUT=A[0].rstrip('/')+'/'; ONLY=A[1:]; os.makedirs(OUT,exist_ok=True)
C=(960,540); AGE0=kit.AGE
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for c in (bpy.data.meshes,bpy.data.curves,bpy.data.materials,bpy.data.lights,bpy.data.cameras,bpy.data.worlds):
        for d in list(c): c.remove(d)
def shoot(name,w,h,scale=2.,catch=True,sun=3.,samples=64,mid=C):
    if catch:
        bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.002)); bpy.context.object.is_shadow_catcher=True
    c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=max(w,h)/100; o=add(bpy.data.objects.new('c',c)); o.location=P(mid[0],mid[1],20); S.camera=o
    for e,s,col,at in ((3300*sun/3.2,5,(1,.93,.82),(-9,10,13)),(330,12,(.78,.88,1),(11,-7,12))):
        l=bpy.data.lights.new('k','AREA'); l.energy=e; l.size=s; l.color=col; k=add(bpy.data.objects.new('k',l)); k.location=at; k.rotation_euler=(-k.location).to_track_quat('-Z','Y').to_euler()
    W=bpy.data.worlds.new('w'); S.world=W; W.use_nodes=True; b=next(n for n in W.node_tree.nodes if n.type=='BACKGROUND'); b.inputs[0].default_value=(.9,.93,1,1); b.inputs[1].default_value=.42
    S.render.engine='CYCLES'; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='OPTIX'; p.get_devices()
    for d in p.devices: d.use=d.type=='OPTIX'
    S.cycles.device='GPU'; S.cycles.samples=samples; S.cycles.use_denoising=True; S.cycles.max_bounces=5; S.cycles.transparent_max_bounces=16; S.view_settings.view_transform='Standard'
    S.render.film_transparent=catch; r=lambda v:max(4,int(round(v*scale/4))*4); S.render.resolution_x,S.render.resolution_y=r(w),r(h); S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGBA'
    S.render.filepath=OUT+'T_Kit_%s.png'%name; bpy.ops.render.render(write_still=True)
    if catch: clean(S.render.filepath,scale)
    print('KIT',name,flush=True)
def clean(path,scale):
    # the ground darkens a little everywhere: only the shadow close to the thing stays, and nothing at the picture's edge
    im=bpy.data.images.load(path); w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,w,4); y,x=np.mgrid[0:h,0:w]
    al=np.clip((a[...,3]-.12)/.88,0,1); edge=np.minimum(np.minimum(x,w-1-x),np.minimum(y,h-1-y))/(3.*scale); dark=a[...,:3].max(-1)<.03; al=np.where(dark&(a[...,3]<.97),al*np.clip(edge,0,1),np.where(a[...,3]>.6,a[...,3],al)); a[...,3]=al; im.pixels.foreach_set(a.ravel()); im.save(); bpy.data.images.remove(im)
J={}
def job(name):
    def d(f): J[name]=f; return f
    return d
# ---- keys: 64 high, 10 of air for the shadow
for n,col,ch in (('Key',KEYC,.7),('KeyLit',YEL,.7),('KeyOff',0x84908a,.5)): J[n]=lambda col=col,ch=ch,n=n:(tin(*C,64,60,col=col,thick=.09,chip=ch),shoot(n,84,80,3))
for n,col,ch in (('KeyWide',KEYC,.6),('KeyWideLit',YEL,.6)): J[n]=lambda col=col,ch=ch,n=n:(tin(*C,150,60,col=col,thick=.09,chip=ch),shoot(n,170,80,3))
# ---- buttons: 6 of air
for n,col,ch in (('BtnNavy',BTN,.75),('BtnOrange',ORANGE,.8),('BtnRed',BAD,.8),('BtnYellow',YEL,.8),('BtnGreen',0x3f9a62,.75),('BtnDark',CARD,.12)): J[n]=lambda col=col,ch=ch,n=n:(tin(*C,300,60,col=col,thick=.03,chip=ch,r=.13),shoot(n,312,72,2.5))
# G-247: a board of planks and on it a painted sheet, a little rusty, held by nails. Everything that must not be stretched lies in the outer 112 px
def sheet(w,h,col,nails):
    s=N('sheet'); off=RND.uniform(0,50); sx=s.n('ShaderNodeSeparateXYZ'); s.l(s.co,sx.inputs[0]); X,Y=sx.outputs[0],sx.outputs[1]
    big=s.noise(1.3,3.,off=off+31); wob=s.math('MULTIPLY',s.math('SUBTRACT',s.noise(3.2,6.,off=off),.5),.30); fine=s.noise(24.,6.,off=off)
    ed=s.math('MINIMUM',s.math('SUBTRACT',w/2,s.math('ABSOLUTE',X)),s.math('SUBTRACT',h/2,s.math('ABSOLUTE',Y)))
    rust=s.math('MULTIPLY',s.map(s.math('ADD',ed,wob),-.02,.11,1.,0.),s.map(big,.40,.56,.30,1.)) # along the edge, here more and there less
    for nx,ny in nails: # round every nail, and a thin run of rust below it
        dx=s.math('SUBTRACT',X,nx); dy=s.math('SUBTRACT',Y,ny); d=s.math('SQRT',s.math('ADD',s.math('MULTIPLY',dx,dx),s.math('MULTIPLY',dy,dy)))
        halo=s.map(s.math('ADD',d,s.math('MULTIPLY',wob,.45)),.07,.17,1.,0.)
        run=s.math('MULTIPLY',s.map(s.math('ABSOLUTE',s.math('ADD',dx,s.math('MULTIPLY',wob,.18))),.008,.05,.78,0.),s.math('MULTIPLY',s.map(dy,-.66,-.1),s.map(dy,-.02,.03,1.,0.)))
        rust=s.math('MAXIMUM',rust,s.math('MAXIMUM',halo,run))
    hole=s.map(s.math('ADD',rust,s.math('MULTIPLY',s.math('SUBTRACT',fine,.5),.9)),.42,.70)
    spots=s.math('MULTIPLY',s.map(s.noise(19.,3.,off=off+17),.70,.75),s.map(big,.45,.62,0.,.75)); hole=s.math('MAXIMUM',hole,spots) # a few freckles
    rc=s.mix(s.noise(13.,off=off+3),hexc(0x41261a),hexc(0x8f5630))
    c=s.mix(s.map(s.noise(.7,2.,off=off+5),.3,.7,0.,.10),hexc(col),hexc(0x8d8468)) # sun-bleached, hardly seen
    c=s.mix(s.map(s.noise(60.,3.,off=off+8),.3,.8,0.,.10),c,hexc(0x26302b)); c=s.mix(s.map(s.noise(3.4,4.,(.22,9.,1),off+9),.70,.76,0.,.05),c,hexc(0xc9d2c4)) # grain and scratches
    s.bump(s.math('ADD',s.math('MULTIPLY',hole,-.6),s.math('ADD',s.math('MULTIPLY',fine,.05),s.math('MULTIPLY',s.noise(.9,2.,off=off),.7))),.32,.03)
    return s.set(Base_Color=s.mix(s.math('MULTIPLY',hole,.9),c,rc),Roughness=s.map(hole,0,1,.46,.9))
def nail(x,y,z):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.062,segments=24,ring_count=12,location=P(x,y,z)); o=bpy.context.object; o.scale=(1,1,.5); o.data.materials.append(m_flat(0x6f6459,.38,.85))
    for p in o.data.polygons: p.use_smooth=True
@job('Panel')
def _():
    n=5; ph=600/n
    poly('bk',rr(8.5,5.9,.02),.02,m_flat(0x1c110a,.95),P(960,540,.01),0)
    for i in range(n): f=(1.,.86,1.05,.9,.97)[i]; g=lambda c:sum(min(255,int(((c>>q)&255)*f))<<q for q in (16,8,0)); poly('pl',torn(8.58,ph/100-.075,.007,step=.2,seed=60+i),.10,m_wood(g(0x8f6240),g(0x543319)),P(960,540-300+ph*(i+.5),.06),.022)
    w,h=8.02,5.42; nails=[(x*(w/2-.17),y*(h/2-.17)) for x in (-1,1) for y in (-1,1)]
    poly('un',rr(w+.03,h+.03,.07),.02,m_flat(0x2c1c13,.9),P(960,541,.125),.0)
    poly('sh',rr(w-.02,h-.02,.06),.012,sheet(w,h,NAVY,nails),P(960,540,.15),.014)
    for x,y in nails: nail(960+x*100,540-y*100,.172)
    shoot('Panel',880,620,2.)
@job('Nail')
def _(): nail(*C,.02); shoot('Nail',22,22,4)
# G-237: the plates of the screen itself (money, quota, tools, news): the window's tin, thinner; Blank is pale, the code gives it its colour
@job('Plate')
def _(): kit.AGE=.3; tin(*C,420,90,col=NAVY,thick=.03,chip=.35,r=.13); kit.AGE=AGE0; shoot('Plate',432,102,2.5)
@job('Blank')
def _(): kit.AGE=.15; tin(*C,300,60,col=0xe9e7e2,thick=.02,chip=.0,r=.1); kit.AGE=AGE0; shoot('Blank',312,72,2.5)
@job('Tape')
def _(): tape(*C,400,60,z=.02,rot=0); shoot('Tape',416,76,2.5)
@job('Tag')
def _(): tag(960,540,214,64,'',10,z=.03); shoot('Tag',234,84,2.5)
@job('TagString')
def _(): tag(975,540,120,52,'',10,z=.05,string=(896,536)); shoot('TagString',176,72,3)
@job('Wood')
def _():
    for i in range(9): poly('pl',rr(23,1.60,.03),.1,m_wood(0x9a6238,0x5a341b),P(960+RND.uniform(-30,30),-40+i*163,-.06),.03)
    shoot('Wood',1920,1200,1.,False,2.6,48)
@job('Table')
def _():
    w,h=1096,876; cloth(*C,w,h,.0,0x33404f,.1,.03,.03); a,b,c,d=960-w/2+18,540-h/2+18,960+w/2-18,540+h/2-18
    for q in ((a,b,c,b),(a,d,c,d),(a,b,a,d),(c,b,c,d)): stitch(*q,.07,step=22,ln=13)
    shoot('Table',1120,900,1.25)
@job('Bag')
def _():
    cloth(960,540,1180,640,.0,0xb09a66,.35,.08,.06); f=lambda *q:stitch(*q,.12,step=20,ln=12); f(400,250,1520,250); f(400,830,1520,830); f(396,252,396,830); f(1524,252,1524,830)
    cloth(960,704,1080,220,.10,0x7a2a24,.12,.03,.03)
    for x in (426,1494): stitch(x,612,x,796,.18,0xb08a5a)
    shoot('Bag',1220,690,1.5)
@job('Seam')
def _(): stitch(960,448,960,632,.02,0xb08a5a); shoot('Seam',24,206,2) # G-305: between two slots of the bag; the code puts as many as it has slots
@job('Pocket')
def _():
    cloth(*C,232,130,.02,0x9a8450,.14,.05,.05); f=lambda *q:stitch(*q,.16); f(858,488,1062,488); f(858,492,858,598); f(1062,492,1062,598); shoot('Pocket',256,154,2)
def tool(kind,l):
    # the pocket's upper edge is at y 740; 260 x 420, the middle at 540 (seen from 330 to 750)
    if kind=='Rod': model(TOOL+'SM_Tool_Rod_L%d'%l,TB+'Rod_L%d_BC.png'%l,972,560,400,.02,roll=-4,flat=.5); model(TOOL+'SM_Tool_Reel_L%d'%l,TB+'Reel_L%d_BC.png'%l,950,668,70,.15,flat=.3)
    elif kind=='Lamp': model(TOOL+'SM_Tool_Lamp_L%d'%l,TB+'Lamp_L%d_BC.png'%l,960,672,176,.02,rot=(-52,0,0),yaw=-90,flat=.4)
    else: model(TOOL+'SM_Tool_%s_L%d'%(kind,l),TB+'%s_L%d_BC.png'%(kind,l),960,644 if kind=='Pick' else 652,188,.02,roll=-3,by=1,flat=.3)
    shoot('Tool_%s%d'%(kind,l),260,420,1.5)
for k in ('Pick','Axe','Rod','Lamp'):
    for l in (1,2,3,5): J['Tool_%s%d'%(k,l)]=lambda k=k,l=l:tool(k,l)
@job('Dial')
def _():
    dial(*C,88,[(0,.35,0xc23b2c),(.35,.65,0xe2a92e),(.65,1,0x4f9a58)],.5,.0,ticks=10,face=0xe9e4d6)
    for o in list(bpy.data.objects):
        if o.name.startswith('nd'): bpy.data.objects.remove(o)
    shoot('Dial',212,212,2)
@job('Needle')
def _(): poly('nd',[(-.14,-.028),(.65,-.006),(.65,.006),(-.14,.028)],.02,m_flat(0xae2c20,.5),P(*C,.02),.004,90); shoot('Needle',212,212,2)
@job('Groove')
def _(): poly('g',rr(2.6,.26,.05),.02,m_flat(0x141920,.9),P(*C,.01),.012); shoot('Groove',268,34,2)
@job('Stick')
def _(): poly('b',torn(2.52,.18,.014,seed=3),.03,m_brush(YEL),P(*C,.02),.01); shoot('Stick',268,34,2)
@job('Ring')
def _():
    w=132; pics=[]
    for f in (0,1):
        clear(); ring(*C,54,.999 if f else .0001,.03,col=YEL,w=.05); shoot('Ring%d'%f,w,w,1.94); im=bpy.data.images.load(OUT+'T_Kit_Ring%d.png'%f); n=im.size[0]; a=np.empty(n*n*4,np.float32); im.pixels.foreach_get(a); pics.append(a.reshape(n,n,4)); os.remove(OUT+'T_Kit_Ring%d.png'%f)
    n=pics[0].shape[0]; y,x=np.mgrid[0:n,0:n]-(n-1)/2; ang=(np.arctan2(x,y)/(2*np.pi))%1.; sheet=np.zeros((n*4,n*8,4),np.float32)
    for i in range(32): m=np.clip((i/31-ang)*n*.9+.5,0,1)[...,None] if i<31 else 1.; m=m*(i>0); r,c=3-i//8,i%8; sheet[r*n:(r+1)*n,c*n:(c+1)*n]=pics[0]*(1-m)+pics[1]*m
    o=bpy.data.images.new('sheet',n*8,n*4,alpha=True); o.pixels.foreach_set(sheet.ravel()); o.filepath_raw=OUT+'T_Kit_Ring.png'; o.file_format='PNG'; o.save(); print('KIT Ring',n)
def mice(n,left):
    mouse(*C,84,.0,left)
    if n=='MouseRight': 
        for o in bpy.data.objects:
            if o.name.startswith('ml'): o.scale[0]=-1; o.location[0]=.012
    shoot(n,80,104,3)
J['MouseLeft']=lambda:mice('MouseLeft',True); J['MouseRight']=lambda:mice('MouseRight',True); J['Mouse']=lambda:mice('Mouse',False)
@job('Arrow')
def _(): poly('ar',[(-.9,0),(-.38,.42),(-.38,.16),(.86,.16),(.86,-.16),(-.38,-.16),(-.38,-.42)],.12,m_tin(1.8,.84,YEL),P(*C,.06),.04); shoot('Arrow',200,104,2) # G-220: points left; the code turns it
@job('Screw')
def _(): screw(*C,.1,r=.1,col=0x8c9299); shoot('Screw',30,30,4)
@job('Post')
def _(): poly('post',torn(.7,8.4,.012,step=.3,seed=2),.2,m_wood(0x8a5a33,0x452814),P(*C,.1),.05); screw(960,140,.24,r=.08,col=0x6a6258); shoot('Post',110,880,1.5)
for i in range(3): J['Plank%d'%i]=lambda i=i:(poly('bd',torn(4.7,.98,.016,step=.12,seed=40+i),.06,m_wood(0xa56e40,0x5e381d),P(*C,.05),.03),shoot('Plank%d'%i,500,128,2))
for n,f in J.items():
    if ONLY and not any(n.startswith(o) for o in ONLY): continue
    clear(); kit.RND.seed(sum(map(ord,n))); f()
