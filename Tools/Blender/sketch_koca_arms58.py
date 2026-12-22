"""G-58: Koca's long arms with a real elbow, sculpted by build_prisoners_g54.py (LONG_ARMS) -> Saved/G58/arm/arm.blend. The game's model is not touched.
  blender -b --factory-startup -P Tools/Blender/sketch_koca_arms58.py -- [clay] [tex=2048]          (from the repository root)
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.getcwd(), "Tools", "Blender"))
import numpy as np, bpy
from mathutils import Vector
import character_kit_g50 as K, build_prisoners_g54 as P, hand_g55 as H
O=os.path.join(os.getcwd(),"Saved","G58","arm"); os.makedirs(O,exist_ok=True)
for m in(K,P,P.T):                                                                  # nothing of this may land in SourceArt
    for k,v in(("OUT",O),("TEX",O),("PREV",O)):
        if hasattr(m,k): setattr(m,k,v)
UPPER,FORE,HAND=.250,.265,1.20
P.LONG_ARMS=True; H.HK*=HAND
class Long(P.Character):
    def __init__(self,*a,**k):
        super().__init__(*a,**k); A=self.arm; PRE=K.PRE; bpy.context.view_layer.objects.active=A; bpy.ops.object.mode_set(mode="EDIT"); eb=A.data.edit_bones
        x=self.v3_co[:,0].copy()
        for s,n in((1,"Left"),(-1,"Right")):
            a,e,w=[float(self.J[n+k][0])*s for k in("Arm","ForeArm","Hand")]; to=lambda v:np.interp(v,[-9,a,e,w,w+9],[-9,a,a+UPPER,a+UPPER+FORE,a+UPPER+FORE+9])
            m=x*s>a; self.v3_co[m,0]=(to(x[m]*s)*s)
            for b in eb:
                if n in b.name and ("ForeArm" in b.name or "Hand" in b.name): b.use_connect=False
            for b in eb:
                if n in b.name and ("ForeArm" in b.name or "Hand" in b.name):
                    for q in("head","tail"):
                        v=getattr(b,q).copy(); v.x=self.cx+s*float(to((v.x-self.cx)*s)); setattr(b,q,v)
        bpy.ops.object.mode_set(mode="OBJECT"); c=np.array([self.cx,0,0],K.F)
        self.J={b.name[len(PRE):]:np.array(b.head_local,K.F)-c for b in A.data.bones}; self.J_tail={b.name[len(PRE):]:np.array(b.tail_local,K.F)-c for b in A.data.bones}
P.Character=Long
t=time.time(); ch,info,lamp=P.koca(); ch.name,ch.parts,ch._car="Koca_Arms58",[p for p in ch.parts if p.name.startswith("arm")],None
print("JOINTS",{k:ch.J[k].round(4).tolist() for k in("LeftArm","LeftForeArm","LeftHand","RightArm","RightForeArm","RightHand")})
clay="clay" in sys.argv; ch.build(tex=next((int(a[4:]) for a in sys.argv if a.startswith("tex=")),1024),clay=clay,export=False)
if not clay: print("FILES",sorted(os.listdir(O)))
if not clay: K.textured(ch.ob.data.materials[0],{q:os.path.join(O,"T_%s_%s.png"%(ch.name,q)) for q in("BC","N","ORM")})
V=np.array([v.co[:] for v in ch.ob.data.vertices])-np.array([ch.cx,0,0])
for s,n in((1,"left"),(-1,"right")):
    r=[]
    for x in(.30,.35,.40,.43,.4645,.49,.52,.55,.60,.65,.70,.7295):
        m=np.abs(V[:,0]*s-x)<.007; r.append("%.3f:%.1fx%.1f"%(x,np.ptp(V[m][:,1])*100,np.ptp(V[m][:,2])*100))
    print("THICK",n," ".join(r))
bpy.data.objects.remove(ch.v3); ch.ob.name="ARM58"; ch.arm.name="RIG58"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(O,"arm%s.blend"%("_clay" if clay else ""))); print("DONE %.0f s"%(time.time()-t))
