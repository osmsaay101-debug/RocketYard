"""G-58: Koca in T-pose with lights and camera -> Saved/G58/tpose.blend; prints his arm and hand sizes. Run from the repository root.
  blender -b --factory-startup -P Tools/Blender/sketch_koca_tpose_g58.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(),"Tools","Blender"))
from character_kit_g50 import *
O=os.path.join(os.getcwd(),"Saved","G58"); os.makedirs(O,exist_ok=True)
def bones(f):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f)
    a=next(o for o in bpy.context.scene.objects if o.type=="ARMATURE"); return a,{b.name.replace(PRE,""):a.matrix_world@b.head_local for b in a.data.bones}
_,v3=bones(os.path.join(RIGGED,"SK_Prisoner_V3_Clean.fbx")); v3={k:v.copy() for k,v in v3.items()}
arm,k=bones(os.path.join(OUT,"SK_Prisoner_G50_1.fbx"))
print("MOVED", {n:[round(x*100,1) for x in (k[n]-v3[n])] for n in k if n in v3 and (k[n]-v3[n]).length>.0005})
ob=next(o for o in bpy.context.scene.objects if o.type=="MESH"); me=ob.data; P=np.array([(ob.matrix_world@v.co)[:] for v in me.vertices])
print("BBOX",P.min(0).round(3),P.max(0).round(3))
for s in("Left","Right"):
    print(s,{n:[round(x,3) for x in k[s+n]] for n in("Shoulder","Arm","ForeArm","Hand","HandMiddle1","HandMiddle4","HandThumb1","HandThumb4","HandPinky1","HandIndex1")})
    sg=1 if s=="Left" else -1; H=k[s+"Hand"]; print(" tip reach",round(float((P[:,0]*sg).max()-H.x*sg),3))
    for d in(-.34,-.28,-.22,-.16,-.12,-.08,-.04,-.02,0,.02,.04,.07,.10):
        x=H.x*sg+d; m=np.abs(P[:,0]*sg-x)<.008; m&=np.abs(P[:,2]-H.z)<.16
        if m.sum(): q=P[m]; print("  %+.2f"%d,"y",q[:,1].min().round(3),q[:,1].max().round(3),"width",(np.ptp(q[:,1])*100).round(1),"height",(np.ptp(q[:,2])*100).round(1),"zc",((q[:,2].max()+q[:,2].min())/2).round(3))
textured(me.materials[0],{q:os.path.join(TEX,"T_Prisoner_G50_1_%s.png"%q) for q in("BC","N","ORM")})
sc=bpy.context.scene; studio(sc); sc.cycles.samples=24; cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=70
sc.render.resolution_x,sc.render.resolution_y=1300,1150
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(O,"tpose.blend"))
d=Vector((0,-1,.03)).normalized(); cam.location=Vector((.03,0,.90))+d*4.2; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); sc.render.filepath=os.path.join(O,"tpose_now.png"); bpy.ops.render.render(write_still=True)
