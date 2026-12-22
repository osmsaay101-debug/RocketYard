"""G-58, step 1: Koca in his idle pose as one mesh, with lights and camera -> Saved/G58/base.blend. Run once, before sketch_koca_g58.py.
  blender -b --factory-startup -P Tools/Blender/sketch_koca_base_g58.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_kit_g50 import *
import character_kit_g50 as kit
OUT_=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),"Saved","G58"); os.makedirs(OUT_,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
bpy.ops.import_scene.fbx(filepath=os.path.join(OUT,"SK_Prisoner_G50_1.fbx"))
arm=next(o for o in sc.objects if o.type=="ARMATURE"); ob=next(o for o in sc.objects if o.type=="MESH")
textured(ob.data.materials[0],{k:os.path.join(TEX,"T_Prisoner_G50_1_%s.png"%k) for k in("BC","N","ORM")})
use_clip(arm,os.path.join(RIGGED,"Anim_Prisoner_V3_Idle.fbx"),.3)
for b in("Hips","Spine","Spine1","Spine2","Neck","Head","HeadTop_End","LeftShoulder","LeftArm","LeftForeArm","LeftHand","RightArm","RightForeArm","RightHand","LeftHandMiddle1","RightHandMiddle1","LeftUpLeg","LeftLeg","LeftFoot","RightLeg","RightFoot"):
    print("BONE",b,[round(x,3) for x in arm.matrix_world@arm.pose.bones[PRE+b].head])
dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); me.transform(ob.matrix_world)
P=np.array([v.co[:] for v in me.vertices]); print("BBOX",P.min(0).round(3),P.max(0).round(3),"tris",sum(len(p.vertices)-2 for p in me.polygons))
body=bpy.data.objects.new("Koca",me); sc.collection.objects.link(body)
for o in(ob,arm): bpy.data.objects.remove(o,do_unlink=True)
t=BVHTree.FromPolygons([v.co for v in me.vertices],[p.vertices for p in me.polygons])
for z in(.72,.80,.88,.96,1.04,1.12,1.20,1.45,1.55,1.60,1.65,1.70,1.74):
    r=[]
    for d in((0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1)):
        D=Vector((d[0],d[1],0)).normalized(); c=Vector((.0325,0.03 if z<1.3 else 0,z)); h=t.ray_cast(c,D); far=0
        r.append(round(h[3],3) if h[0] else None)
    print("RAD",z,r)
studio(sc); sc.cycles.samples=24
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=70
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_,"base.blend"))
sc.render.resolution_x,sc.render.resolution_y=640,860
d=Vector((.4,-1,.1)).normalized(); cam.location=Vector((.03,0,.90))+d*4.1; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler()
sc.render.filepath=os.path.join(OUT_,"base.png"); bpy.ops.render.render(write_still=True)
