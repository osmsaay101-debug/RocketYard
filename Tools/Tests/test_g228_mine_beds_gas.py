#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g228_mine_beds_gas.py
# G-227..229: host and guest (and a late joiner) see the same beds, struck crystals and gas
import json, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Tools', 'Tests'))
import ry_pie as T
V=unreal.Vector; S={}
def cave(k): return T.actors(k,unreal.DailyCave)[0]
def beds(k):
    out={}
    for c in cave(k).get_components_by_class(unreal.InstancedStaticMeshComponent):
        m=c.get_editor_property('static_mesh')
        if m and 'SM_CaveBed' in m.get_name():
            mat=c.get_material(0); key=m.get_name()+'/'+(mat.get_name() if mat else '-')
            for i in range(c.get_instance_count()):
                t=c.get_instance_transform(i,False); t=t if isinstance(t,unreal.Transform) else t[-1]
                out.setdefault(key,[]).append((round(t.translation.x),round(t.translation.y),round(t.translation.z)))
    return {a:sorted(b) for a,b in out.items()}
def custom(k):
    r=[]
    for c in cave(k).get_components_by_class(unreal.InstancedStaticMeshComponent):
        m=c.get_editor_property('static_mesh')
        if m and m.get_name() in ('SM_CaveBed_Diamond','SM_CaveBed_Emerald'):
            try: r+= [round(x,2) for x in c.get_editor_property('per_instance_sm_custom_data')]
            except Exception as e: r.append(str(e)[:80])
    return sorted(r,key=str)
def gas(k):
    r=[]
    for c in cave(k).get_components_by_class(unreal.StaticMeshComponent):
        m=c.get_editor_property('static_mesh')
        if m and m.get_name()=='Sphere' and c.is_visible():
            t=c.get_relative_transform(); r.append((t.translation.x,t.translation.y,t.translation.z,t.scale3d.x))
    return r
def same_gas(a,b): return len(a)==len(b) and len(a)>0 and all(max(abs(x-y) for x,y in zip(p[:3],q[:3]))<40 and abs(p[3]-q[3])<0.25 for p,q in zip(a,b))
def compare(when):
    a,b=beds(0),beds(1); n={k:len(v) for k,v in a.items()}
    T.check(when+': same plan',cave(0).debug_plan_as_json(0,0,1)==cave(1).debug_plan_as_json(0,0,1))
    T.check(when+': same beds shown',a==b and len(a)>0,'%s | %s'%(n,{k:len(v) for k,v in b.items()}))
    T.check(when+': same struck crystals',custom(0)==custom(1),'%s | %s'%(custom(0)[:12],custom(1)[:12]))
def compare_gas(when):
    a,b=gas(0),gas(1); T.check(when+': same cloud',same_gas(a,b),'%s | %s'%([tuple(round(x,2) for x in p) for p in a[2:4]],[tuple(round(x,2) for x in p) for p in b[2:4]]))
def day3():
    T.gs(0).set_editor_property('current_day',3)
def lineup():
    j=json.loads(cave(0).debug_plan_as_json(0,0,1)); p=j['track'][len(j['track'])//2]; S['p']=p
    w=cave(0).get_actor_transform().transform_location(V(p[0],p[1],p[2]+110))
    T.pawn(0).set_actor_location(w,False,True)
def peel():
    # the stone with crystals nearest to the host, three blows onto the crystals: no line-up, the plan itself must agree
    T.log('peel '+cave(0).debug_peel(T.pawn(0),2,True))
def strike():
    r=cave(0).debug_strike_gas(T.pawn(0)); T.log('hole %s'%(r,))
T.run('g228_mine_beds_gas',[(1.0,day3),(8.0,lambda:compare('morning')),(0.1,lineup),(1.0,peel),(1.5,lambda:compare('after blows on a crystal')),
  (0.1,strike),(1.0,lambda:compare_gas('1 s')),(3.0,lambda:compare_gas('4 s')),(5.0,lambda:compare_gas('9 s')),
  (0.1,lambda:T.disconnect_client(1)),(3.0,lambda:T.reconnect_client(1)),
  ('until',30.0,lambda:T.client_joined(1),'joined'),(6.0,lambda:(compare('late joiner'),compare_gas('late joiner'))),
  (30.0,lambda:T.check('gone on both sides',not gas(0) and not gas(1),'%d %d'%(len(gas(0)),len(gas(1)))))],tools=True)
