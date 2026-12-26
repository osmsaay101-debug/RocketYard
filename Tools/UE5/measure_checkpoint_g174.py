"""G-174: what stands round the bridge checkpoint and how high one can stand there (everything solid with its box, and the floors under a 50 cm
grid for a prisoner's body). Changes nothing; writes JSON. The numbers of RYCheckpointWall and its test come from here.

  ... -run=pythonscript -script="Tools/UE5/measure_checkpoint_g174.py <out.json>"
"""
import json
import sys
import time
import unreal

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
unreal.AutomationLibrary.finish_loading_before_screenshot()
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
say = lambda m: unreal.log_warning("VV " + m)
V, SL, NONE = unreal.Vector, unreal.SystemLibrary, unreal.DrawDebugTrace.NONE
X0, X1, Y0, Y1 = 1800, 9600, -16600, -12200
people = [a for a in actors if isinstance(a, unreal.Character)]
out = {"things": [], "cells": []}
for a in actors:
    cls = a.get_class().get_name()
    p = a.get_actor_location()
    for m in a.get_components_by_class(unreal.PrimitiveComponent):
        if isinstance(m, unreal.InstancedStaticMeshComponent):
            continue
        try:
            o, e, r = SL.get_component_bounds(m)
        except Exception:
            continue
        if o.x + e.x < X0 or o.x - e.x > X1 or o.y + e.y < Y0 or o.y - e.y > Y1:
            continue
        en = str(m.get_collision_enabled())
        mesh = m.static_mesh.get_name() if isinstance(m, unreal.StaticMeshComponent) and m.static_mesh else m.get_class().get_name()
        out["things"].append([a.get_actor_label(), cls, m.get_name(), mesh, [round(v) for v in (o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z)], [round(p.x), round(p.y), round(p.z), round(a.get_actor_rotation().yaw)], "NO_COLL" not in en, str(m.get_collision_profile_name())])
def down(x, y, z0, z1):
    r = SL.line_trace_single_by_profile(world, V(x, y, z0), V(x, y, z1), "Pawn", False, people, NONE, True)
    if not r: return None
    t = r.to_tuple()
    return t[4].z, t[6].z, (t[9].get_actor_label() if t[9] else "?"), t[1]
def free(x, y, z):
    return SL.capsule_trace_single_by_profile(world, V(x, y, z + 94), V(x, y, z + 95), 34.0, 88.0, "Pawn", False, people, NONE, True) is None
t0 = time.time()
tops = (2500, 1800, 1400, 1200, 1100, 1000, 950, 900, 850, 800, 750, 700, 650, 600, 550, 500, 450, 400)
for x in range(2000, 9500, 50):
    fine = x < 4800 or x > 8300
    if not fine and x % 100: continue
    for y in range(-16300, -12400, 50):
        if not fine and y % 100: continue
        seen = []
        for z in tops:
            h = down(x, y, z, 150)
            if not h or h[3]: continue
            if any(abs(h[0] - s[0]) < 8 for s in seen): continue
            seen.append([round(h[0]), round(h[1], 2), h[2], 1 if h[1] > 0.7 and free(x, y, h[0]) else 0])
        out["cells"].append([x, y, seen])
json.dump(out, open(sys.argv[1], "w"))
say("things %d cells %d in %.0f s" % (len(out["things"]), len(out["cells"]), time.time() - t0))
