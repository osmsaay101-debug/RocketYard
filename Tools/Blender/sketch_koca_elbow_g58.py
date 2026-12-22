"""G-58: Koca in T-pose with the arms of sketch_koca_arms58.py, and with bent elbows -> Saved/G58/e_*.png
  blender -b --factory-startup -P Tools/Blender/sketch_koca_elbow_g58.py -- simdi|yeni [on,kol,dirsek,arka,bukuk,ic,dis]     (after sketch_koca_tpose_g58.py and sketch_koca_arms58.py)
"""
import bpy,sys,os,math
import numpy as np
from mathutils import Vector as V, Matrix
O=os.path.join(os.getcwd(),"Saved","G58"); a=sys.argv[sys.argv.index("--")+1:]; who=a[0]; what=(a[1] if len(a)>1 else "on,kol,dirsek,arka,bukuk").split(","); PRE="mixamorig:"
bpy.ops.wm.open_mainfile(filepath=os.path.join(O,"tpose.blend")); sc=bpy.context.scene
ob=next(o for o in sc.objects if o.type=="MESH"); rig=next(o for o in sc.objects if o.type=="ARMATURE"); rigs=[rig]
if who=="yeni":
    me=ob.data; P=np.array([(ob.matrix_world@v.co)[:] for v in me.vertices]); key={}; par=list(range(len(P)))
    def f(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    for i,p in enumerate(P.round(5)):
        k=tuple(p); j=key.setdefault(k,i); par[f(i)]=f(j)
    for e in me.edges: par[f(e.vertices[0])]=f(e.vertices[1])
    root=np.array([f(i) for i in range(len(P))]); arms={root[P[:,0].argmax()],root[P[:,0].argmin()]}; kill=np.isin(root,list(arms)); print("old arms: %d parts, %d of %d vertices, |x| from %.3f"%(len(arms),kill.sum(),len(P),np.abs(P[kill,0]-.0325).min()))
    assert kill.sum()<len(P)*.45
    import bmesh; bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[bm.verts[i] for i in np.where(kill)[0]],context="VERTS"); bm.to_mesh(me); bm.free()
    with bpy.data.libraries.load(os.path.join(O,"arm","arm.blend")) as (s,d): d.objects=["ARM58","RIG58"]
    for o in d.objects: sc.collection.objects.link(o)
    rigs.append(bpy.data.objects["RIG58"])
for r in rigs: r.hide_render=True
cam=sc.camera; sc.cycles.samples=32
tc=bpy.data.curves.new("t","FONT"); tc.body=dict(simdi="Şimdi",yeni="Yeni")[who]; tc.size=.085; tc.align_x="CENTER"; to=bpy.data.objects.new("t",tc); sc.collection.objects.link(to); to.parent=cam; to.location=(0,-.88,-4.0)
tm=bpy.data.materials.new("t"); tm.use_nodes=True; tb=next(n for n in tm.node_tree.nodes if n.type=="BSDF_PRINCIPLED"); tb.inputs["Base Color"].default_value=(0,0,0,1); tb.inputs["Emission Color"].default_value=(1,1,1,1); tb.inputs["Emission Strength"].default_value=1; tc.materials.append(tm)
def shot(n,d,tg=(.0325,0,.90),dist=4.45,res=(1080,960)):
    if n not in what: return
    d=V(d).normalized(); cam.location=V(tg)+d*dist; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); sc.render.resolution_x,sc.render.resolution_y=res; to.hide_render=n!="on"; sc.render.filepath=os.path.join(O,"e_%s_%s.png"%(who,n)); bpy.ops.render.render(write_still=True)
shot("on",(0,-1,.12)); shot("arka",(0,1,.12)); shot("kol",(.25,-.75,.75),(.68,.07,1.04),1.75,(1080,600)); shot("dirsek",(.15,1,.35),(.60,.08,1.05),1.75,(1080,600))
def turn(r,n,axis,deg):
    AM=r.matrix_world; b=r.pose.bones[PRE+n]; c=AM@b.head; b.matrix=AM.inverted()@(Matrix.Translation(c)@Matrix.Rotation(math.radians(deg),4,axis)@Matrix.Translation(-c))@AM@b.matrix; bpy.context.view_layer.update()
if {"bukuk","ic","dis"}&set(what):
    for r in rigs:
        turn(r,"LeftForeArm","Z",-95); turn(r,"LeftArm","Y",40); turn(r,"RightArm","Y",-66); turn(r,"RightForeArm","X",35)
    e=rigs[-1].matrix_world@rigs[-1].pose.bones[PRE+"LeftForeArm"].head
    shot("bukuk",(.55,-1,.25),(.0325,0,.90),4.45); shot("ic",(-.35,-1,.95),e+V((-.02,-.08,.02)),1.45,(1080,700)); shot("dis",(1,.75,.10),e+V((0,-.06,0)),1.45,(1080,700))
print("DONE",who)
