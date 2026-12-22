"""G-58: longer, equal arms with bigger hands and wrists on the finished T-pose model (pictures only, the game model does not change).
  blender -b --factory-startup -P Tools/Blender/sketch_koca_hands_g58.py -- simdi|yeni     (after sketch_koca_tpose_g58.py, from the repository root) -> Saved/G58/k_*.png
"""
import bpy,sys,os,math
import numpy as np
from mathutils import Vector as V, Matrix
O=os.path.join(os.getcwd(),"Saved","G58"); who=sys.argv[sys.argv.index("--")+1]; CX=.0325; PRE="mixamorig:"
UPPER,FORE,HAND=.250,.265,1.20                                                     # metres shoulder-elbow, elbow-wrist; hand size against today's
WX,WY=zip(*((-.60,1),(-.36,1),(-.22,1.02),(-.11,1.10),(-.03,1.27),(.02,1.28),(.07,1.20),(.6,1.20)))   # thickness by distance from the new wrist
bpy.ops.wm.open_mainfile(filepath=os.path.join(O,"tpose.blend")); sc=bpy.context.scene
ob=next(o for o in sc.objects if o.type=="MESH"); arm=next(o for o in sc.objects if o.type=="ARMATURE"); me=ob.data
M=np.array(ob.matrix_world); P=np.array([v.co[:] for v in me.vertices]); W=P@M[:3,:3].T+M[:3,3]; W0=W.copy(); head=lambda n:np.array(arm.matrix_world@arm.data.bones[PRE+n].head_local)
gi={g.index:g.name for g in ob.vertex_groups}; AM=arm.matrix_world.copy(); IM=AM.inverted()
if who=="yeni":
    maps={}
    for s,n in((1,"Left"),(-1,"Right")):
        w=np.array([sum(g.weight for g in v.groups if any(k in gi[g.group] for k in(n+"Arm",n+"ForeArm",n+"Hand"))) for v in me.vertices])
        A,E,H=head(n+"Arm"),head(n+"ForeArm"),head(n+"Hand"); u0=lambda p:(p[...,0]-CX)*s
        a,e,h=u0(A),u0(E),u0(H); x0=.413; x1=.502; ne=a+UPPER; nh=ne+FORE; k=(nh-a)/(h-a)
        band=(x1-x0)*1.12; mid=a+(((x0+x1)/2)-a)*k; KX=[a-.03,a+.03,x0,x1,h,h+1]; KY=[a-.03,a+.035,mid-band/2,mid+band/2,nh,nh+HAND]
        def go(p,H=H,s=s,KX=KX,KY=KY,nh=nh):
            u=u0(p); v=np.interp(u,KX,KY); d=v-nh; hd=np.array((s,-.07,-.02)); t=np.clip(u-u0(H),0,None)[...,None]
            ax=np.stack([p[...,0],np.interp(u,[a,h],[A[1],H[1]]),np.interp(u,[a,h],[A[2],H[2]])],-1)+t*np.array([0,hd[1],hd[2]])
            g=np.interp(d,WX,WY)[...,None]; q=ax+(p-ax)*g; q=q+t*np.array([0,hd[1],hd[2]])*(HAND-1); q[...,0]=CX+s*v; return q
        m=(w>.01)&(u0(W)>a-.03); N=go(W[m]); c=np.clip(w[m],0,1)[:,None]; W[m]=W[m]*(1-c)+N*c; maps[n]=go
        T=W[(w>.5)]; print(n,"arm before %.1f cm, now %.1f cm"%((abs(u0(W0[w>.5]).max()-a))*100,(u0(T).max()-a)*100))
    I=np.linalg.inv(M); me.vertices.foreach_set("co",(W@I[:3,:3].T+I[:3,3]).astype(np.float32).ravel()); me.update()
    bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones:
        for n,go in maps.items():
            if n in b.name and ("ForeArm" in b.name or "Hand" in b.name): b.use_connect=False; b.head,b.tail=[IM@V(go(np.array(AM@q)[None])[0]) for q in(b.head.copy(),b.tail.copy())]
    bpy.ops.object.mode_set(mode="OBJECT")
print(who,"span %.2f height %.2f"%(np.ptp(W[:,0]),np.ptp(W[:,2])))
cam=sc.camera; sc.cycles.samples=32
tc=bpy.data.curves.new("t","FONT"); tc.body=dict(simdi="Şimdi",yeni="Yeni")[who]; tc.size=.085; tc.align_x="CENTER"; to=bpy.data.objects.new("t",tc); sc.collection.objects.link(to); to.parent=cam; to.location=(0,-.88,-4.0)
tm=bpy.data.materials.new("t"); tm.use_nodes=True; tb=next(n for n in tm.node_tree.nodes if n.type=="BSDF_PRINCIPLED"); tb.inputs["Base Color"].default_value=(0,0,0,1); tb.inputs["Emission Color"].default_value=(1,1,1,1); tb.inputs["Emission Strength"].default_value=1; tc.materials.append(tm)
def shot(n,d,tg=(.0325,0,.90),dist=4.45,res=(1080,960)):
    d=V(d).normalized(); cam.location=V(tg)+d*dist; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); sc.render.resolution_x,sc.render.resolution_y=res; to.hide_render=n!="on"; sc.render.filepath=os.path.join(O,"k_%s_%s.png"%(who,n)); bpy.ops.render.render(write_still=True)
shot("on",(0,-1,.12)); shot("arka",(0,1,.12)); shot("kol",(.25,-.75,.75),(.68,.07,1.04),1.75,(1080,600))
for n,s in(("LeftArm",1),("RightArm",-1)):                                         # arms down: only to check that the length suits the body
    b=arm.pose.bones[PRE+n]; c=AM@b.head; b.matrix=IM@(Matrix.Translation(c)@Matrix.Rotation(s*math.radians(66),4,"Y")@Matrix.Translation(-c))@AM@b.matrix; bpy.context.view_layer.update()
shot("asagi",(.4,-1,.10)); dg=bpy.context.evaluated_depsgraph_get(); ev=ob.evaluated_get(dg).to_mesh(); Q=np.array([(ob.matrix_world@v.co)[:] for v in ev.vertices]); hw=np.array([any("Hand" in gi[g.group] and g.weight>.5 for g in v.groups) for v in me.vertices]); print(who,"arms down: finger tips at %.2f m, knee .37"%Q[hw][:,2].min()); print("DONE",who)
