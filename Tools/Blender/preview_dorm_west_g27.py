"""Renders the G-27 layout (dorm_west_layout_g27.json; or the G-28 pier with "-- pier") in Blender, to look at the placement without the editor. Pictures go to DORM_PREVIEW."""
import bpy, json, math, os, sys
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))+"/"; S=R+"SourceArt/Art/DormIsland/"; OUT=os.environ.get("DORM_PREVIEW", R+"Saved/DormPreview")+"/"
PIER="pier" in sys.argv
D=json.load(open(R+"Tools/UE5/"+("dorm_pier_layout_g28.json" if PIER else "dorm_west_layout_g27.json"))); OX,OY,OZ=(17400,-14900,155) if PIER else (10900,-16600,442)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
def img(n,cs="Non-Color"):
    i=bpy.data.images.load(S+"Textures/"+n+".png",check_existing=True); i.colorspace_settings.name=cs; return i
def mat(n,c):
    m=bpy.data.materials.new(n); m.use_nodes=True; t=m.node_tree; N=t.nodes; b=next(x for x in N if x.type=="BSDF_PRINCIPLED"); K=t.links.new
    def tx(name,cs="Non-Color",vec=None):
        x=N.new("ShaderNodeTexImage"); x.image=img(name,cs)
        if vec: K(vec,x.inputs["Vector"])
        return x.outputs["Color"]
    if "ground" not in c:
        base="T_"+n[3:]; col=tx(base+"_BC","sRGB"); sep=N.new("ShaderNodeSeparateColor"); K(tx(base+"_ORM"),sep.inputs[0])
        K(col,b.inputs["Base Color"]); K(sep.outputs[1],b.inputs["Roughness"]); K(sep.outputs[2],b.inputs["Metallic"])
        if c.get("parent"): K(col,b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value=3
        return m
    q=c["ground"]; g=N.new("ShaderNodeNewGeometry")
    def uv(cm):
        s=N.new("ShaderNodeVectorMath"); s.operation="SCALE"; s.inputs["Scale"].default_value=100/cm; K(g.outputs["Position"],s.inputs[0]); return s.outputs[0]
    u,v=uv(q["top_cm"]),uv(q["under_cm"]); ms=N.new("ShaderNodeSeparateColor"); K(tx(q["mask"]),ms.inputs[0])
    def mx(a,bb,f):
        x=N.new("ShaderNodeMix"); x.data_type="RGBA"; K(a,x.inputs[6]); 
        if isinstance(bb,tuple): x.inputs[7].default_value=bb
        else: K(bb,x.inputs[7])
        K(f,x.inputs[0]); return x.outputs[2]
    r=N.new("ShaderNodeMapRange"); r.inputs[1].default_value=.35; r.inputs[2].default_value=.62; K(ms.outputs[1],r.inputs[0])
    col=mx(tx("T_Dorm_%s_BC"%q["top"],"sRGB",u),tx("T_Dorm_%s_BC"%q["under"],"sRGB",v),r.outputs[0]); col=mx(col,tuple(q["line"]),ms.outputs[0])
    K(col,b.inputs["Base Color"]); b.inputs["Roughness"].default_value=.85; return m
src={}
def get(n,c):
    if n not in src:
        old=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=S+n+".fbx"); new=[o for o in bpy.data.objects if o not in old]
        ms=[o for o in new if o.type=="MESH"]
        if c is not None:
            m=mat(n,c)
            for o in ms:
                for i in range(len(o.data.materials)): o.data.materials[i]=m
        src[n]=[(o.data,o.matrix_world.copy()) for o in ms]
        for o in new: bpy.data.objects.remove(o)
    return src[n]
from mathutils import Matrix
def put(n,c,at,yaw=0):
    M=Matrix.Translation(((at[0]-OX)/100,-(at[1]-OY)/100,(at[2]-OZ)/100))@Matrix.Rotation(-math.radians(yaw),4,"Z")
    for d,w in get(n,c):
        o=bpy.data.objects.new(n,d); bpy.context.collection.objects.link(o); o.matrix_world=M@w
for q in D["place"]: put(q[0],D["meshes"][q[0]],q[1],q[2])
def box(x0,x1,y0,y1,z0,z1,c):
    bpy.ops.mesh.primitive_cube_add(size=1,location=((x0+x1)/2/100-OX/100,-((y0+y1)/2-OY)/100,((z0+z1)/2-OZ)/100)); o=bpy.context.object; o.scale=((x1-x0)/100,(y1-y0)/100,(z1-z0)/100)
    m=bpy.data.materials.new("b"); m.diffuse_color=c; m.use_nodes=True; next(x for x in m.node_tree.nodes if x.type=="BSDF_PRINCIPLED").inputs["Base Color"].default_value=c; o.data.materials.append(m)
if PIER:
    # the beach as measured on the map, the sea, and the two stalls and hulls (rich and antique) as plain boxes
    zs=((14600,195),(15000,188),(15200,159),(15400,146),(15600,97),(15800,-2),(16000,-102),(16200,-170),(17000,-420))
    me=bpy.data.meshes.new("sand"); me.from_pydata([((x-OX)/100,-(y-OY)/100,(z-OZ)/100) for x,z in zs for y in (-17500,-12300)],[],[(2*k,2*k+2,2*k+3,2*k+1) for k in range(len(zs)-1)])
    o=bpy.data.objects.new("sand",me); bpy.context.collection.objects.link(o); m=bpy.data.materials.new("sand"); m.use_nodes=True; next(x for x in m.node_tree.nodes if x.type=="BSDF_PRINCIPLED").inputs["Base Color"].default_value=(.52,.42,.27,1); me.materials.append(m)
    box(14700,30000,-27000,-3000,30,40,(.02,.12,.15,1))
    for q,hw,gap,x0,x1 in ((D["berths"][0],286,680,-788,793),(D["berths"][1],307,660,-751,753)):
        c=q["at"]; y=c[1]+q["side"]*gap; box(c[0]-x1,c[0]-x0,y-hw,y+hw,10,230,(.35,.36,.38,1)); t=q["stall"]; box(t[0]-70,t[0]+70,t[1]-30,t[1]+30,155,245,(.30,.20,.10,1))
else:
    box(8780,10950,-18550,-14100,400,441,(.10,.14,.05,1)); box(10950,13350,-18500,-14200,400,445.5,(.33,.32,.30,1)); box(13350,13550,-18550,-14100,400,441,(.10,.14,.05,1)); box(11555,12745,-18430,-16452,446,816,(.45,.43,.40,1))
for l in D["lights"]:
    k=bpy.data.lights.new(l["name"],"POINT"); k.energy=l["lumens"]/60; k.color=l["color"][:3]; o=bpy.data.objects.new(l["name"],k); bpy.context.collection.objects.link(o); o.location=((l["at"][0]-OX)/100,-(l["at"][1]-OY)/100,(l["at"][2]-OZ)/100)
w=bpy.data.worlds.new("w"); bpy.context.scene.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.45,.58,.75,1); w.node_tree.nodes["Background"].inputs[1].default_value=.7
s=bpy.data.lights.new("s","SUN"); s.energy=3.2; s.angle=.02; s.color=(1,.93,.82); so=bpy.data.objects.new("s",s); bpy.context.collection.objects.link(so); so.rotation_euler=(math.radians(48),0,math.radians(65))
sc=bpy.context.scene; sc.render.resolution_x,sc.render.resolution_y=1500,850
for e in ("BLENDER_EEVEE_NEXT","BLENDER_EEVEE"):
    try: sc.render.engine=e; break
    except TypeError: pass
try: sc.view_settings.view_transform="AgX"
except TypeError: pass
from mathutils import Vector
def U(x,y,z): return Vector(((x-OX)/100,-(y-OY)/100,(z-OZ)/100))
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); bpy.context.collection.objects.link(cam); sc.camera=cam
CAMS=(("pier_all",(14700,-12900,900),(17600,-14950,120),26),("pier_top",(17401,-14900,4300),(17400,-14900,100),32),("pier_walk",(15150,-14930,350),(18000,-14900,150),24),
    ("pier_mid",(15900,-14820,330),(17000,-14930,170),24),("pier_end",(18250,-14860,330),(19400,-14920,170),22),("pier_side",(17200,-13500,260),(17900,-14900,100),24)) if PIER else (("all",(13300,-12700,2300),(10600,-16500,400),30),("top",(11100,-16301,5600),(11100,-16300,400),38),("kitchen",(11500,-16150,650),(10480,-17150,520),24),("kitchen_in",(10860,-17120,610),(10380,-17500,530),20),("gym",(12350,-15050,640),(13120,-15800,500),22),("court",(10450,-14750,610),(9100,-15350,600),22),("pitch",(9300,-15900,640),(9800,-17700,440),24))
for n,a,b,f in CAMS:
    cam.location=U(*a); cam.rotation_euler=(U(*b)-U(*a)).to_track_quat("-Z","Y").to_euler(); cam.data.lens=f; sc.render.filepath=OUT+"map_"+n+".png"; bpy.ops.render.render(write_still=True); print("VV",n)
