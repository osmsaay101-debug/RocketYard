# Rocket Yard - G-276: what stops a body fits what is seen (faults found by walk_audit_g275.py). Editor commandlet, may be run again;
# run it after import_roadside_g36.py too, that one writes the old boxes back.
import unreal, math
EAL = unreal.EditorAssetLibrary; V = unreal.Vector
# Thin crossed timbers and bars that boxes only guess at: their own triangles stop the body. The wire mesh has no collision, RYCheckpointWall stands there.
EXACT = ("/Game/Art/MapOverhaul/SM_GuardWatchtower", "/Game/Art/DormIsland/SM_BridgeCageSection", "/Game/Art/DormIsland/SM_Dorm_YardBench")
# The slanted ends of the bridge had nothing under them: feet sank up to 31 cm and a high step came after it.
# World x and height of the top at both ends; the bridge stands at BRIDGE, stretched by SCALE along x
BRIDGE, SCALE = V(6300.0, -14400.0, 387.0), 0.789818
RAMPS = (((3835.0, 400.4), (4130.0, 412.0)), ((8475.0, 412.0), (8775.0, 400.4)))
WIDE, THICK = 540.0, 24.0

def log(s): unreal.log_warning("VV " + s)
for p in EXACT:
    m = unreal.load_asset(p)
    m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_asset(p, only_if_is_dirty=False); log("exact " + p)

path = [p for p in EAL.list_assets("/Game/Art", True) if p.endswith(".SM_WoodenBridge")][0].split(".")[0]
m = unreal.load_asset(path); body = m.get_editor_property("body_setup"); agg = body.get_editor_property("agg_geom")
boxes = [b for b in agg.get_editor_property("box_elems") if abs(b.get_editor_property("rotation").pitch) < 0.5]    # without the ramps of an earlier run
for (x0, z0), (x1, z1) in RAMPS:
    pitch = math.atan2(z1 - z0, x1 - x0); b = unreal.KBoxElem()
    mid = V((x0 + x1) / 2 + math.sin(pitch) * THICK / 2, BRIDGE.y, (z0 + z1) / 2 - math.cos(pitch) * THICK / 2) - BRIDGE
    for k, v in (("center", V(mid.x / SCALE, mid.y, mid.z)), ("rotation", unreal.Rotator(pitch=math.degrees(pitch))),
                 ("x", math.hypot(x1 - x0, z1 - z0) / SCALE), ("y", WIDE), ("z", THICK)):
        b.set_editor_property(k, v)
    boxes.append(b)
agg.set_editor_property("box_elems", boxes); body.set_editor_property("agg_geom", agg)
EAL.save_asset(path, only_if_is_dirty=False); log("bridge boxes %d" % len(boxes))
