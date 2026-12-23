"""
G-70: takes the wire fence round the dorm island away and puts the concrete wall in its place. Can be run again and again: it first removes what it placed.
The sheet over the hole is not in the map: the server puts it there when the match starts (ADormFixture::SpawnForCellblock).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_wall_g70.py [map=/Game/...]"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
MAP = opt.get("map", "/Game/Maps/Main/Map_Island_Main")
D = "/Game/Art/DormIsland/SM_Dorm_Wall_"
X0, X1, Y0, Y1, Z = 8780.0, 13550.0, -18550.0, -14120.0, 440.0        # the lines of the old fence; the foot goes 75 cm down, enough for the low corner at the bridge
GATE_X, GATE_Y = 8845.0, -14724.0                                     # last pillars beside the frame of the bridge gate
# side: from, to, turn, pieces along local +x. h = the hole, small letter = turned round (its other face to the yard)
SIDES = {
    "S": ((X0, Y0), (X1, Y0), 0.0, "AEBdCeADaHbA"),
    "E": ((X1, Y0), (X1, Y1), 90.0, "CaBEdAbCeDA"),
    "N": ((X1, Y1), (GATE_X, Y1), 180.0, "BAdCEaBeDcAA"),
    "W": ((X0, GATE_Y), (X0, Y0), -90.0, "ACbEaDBeCa"),
}
CORNERS = (((X0, Y0), 0.0), ((X1, Y0), 90.0), ((X1, Y1), 180.0))
ENDS = (((GATE_X, Y1), 180.0), ((X0, GATE_Y), -90.0))

unreal.EditorLoadingAndSavingUtils.load_map(MAP)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
gone = [a for a in EAS.get_all_level_actors() if a.get_actor_label().startswith(("Dorm_Fence_", "Dorm_Wall_"))]
unreal.log_warning("VV [G70] removed %d" % len(gone))
for a in gone:
    EAS.destroy_actor(a)
count = {}


def put(mesh, x, y, yaw, label, sx=1.0, wire=False):
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, Z), unreal.Rotator(0, 0, yaw))
    a.static_mesh_component.set_static_mesh(unreal.load_asset(D + mesh))
    a.set_actor_label("Dorm_Wall_" + label)
    a.set_folder_path("DormIsland/Wall")
    a.set_actor_scale3d(unreal.Vector(sx, 1, 1))
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.STATIC)
    if wire:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("ld_max_draw_distance", 17000.0)
    else:
        c.set_collision_profile_name("BlockAll")
    count[mesh] = count.get(mesh, 0) + 1


for side, ((ax, ay), (bx, by), yaw, plan) in SIDES.items():
    n = len(plan)
    dx, dy = (bx - ax) / n, (by - ay) / n
    sx = (abs(dx) + abs(dy)) / 400.0
    for i, p in enumerate(plan):
        x, y = ax + dx * (i + 0.5), ay + dy * (i + 0.5)
        mesh = "Hole" if p == "H" else p.upper()
        put(mesh, x, y, yaw + (180.0 if p.islower() else 0.0), "%s%02d_%s" % (side, i, mesh), sx)
        put("Wire_" + "AB"[(i * 7 + len(side)) % 5 == 0], x, y, yaw, "%s%02d_Wire" % (side, i), sx, True)
        if i:
            put("Post", ax + dx * i, ay + dy * i, yaw, "%s%02d_Post" % (side, i))
for i, ((x, y), yaw) in enumerate(CORNERS):
    put("Corner", x, y, yaw, "Corner%d" % i)
for i, ((x, y), yaw) in enumerate(ENDS):
    put("Post", x, y, yaw, "End%d" % i)
if not unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP):
    raise RuntimeError("map not saved")
unreal.log_warning("VV [G70] placed %d: %s" % (sum(count.values()), count))
