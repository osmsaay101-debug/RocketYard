"""
G-261: the rock over the mouth of the mine (Tools/Blender/build_mine_mouth_g261.py) into Unreal and on the map.

  import  SM_Nature_MineMouth with its two far versions and the volcano's own material
  map     puts it on Map_Island_Main and saves it; can run again
  check   sends a player and a tuktuk through the mouth, over the whole width, and says where the new rock is in the way (saves nothing)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_mine_mouth_g261.py import map"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NAME, DEST, LABEL, FOLDER = "SM_Nature_MineMouth", "/Game/Art/MainIsland/Nature", "G261_MineMouth", "MainIsland/Terrain"
MAP = "/Game/Maps/Main/Map_Island_Main"
FAR = (28.0, 70.0)                                                                  # metres from which the far versions are shown
V, R = unreal.Vector, unreal.Rotator


def log(m):
    unreal.log_warning("VV [G261] " + m)


def do_import():
    import place_main_nature_g34 as g34
    sm = g34.editor_lods()
    mesh = g34.import_mesh(NAME, DEST)
    sm.remove_lods(mesh)
    mat = unreal.load_asset(DEST + "/Materials/MI_MainIsland_VolcanoRock")
    mesh.set_material(0, mat)
    for i in (1, 2):
        if sm.import_lod(mesh, i, g34.SRC + "LOD/%s_LOD%d.fbx" % (NAME, i)) != i:
            raise RuntimeError("LOD %d failed" % i)
    mesh.set_material(0, mat)
    sm.set_lod_screen_sizes(mesh, [2.0] + [g34.screen(mesh, m) for m in FAR])
    sm.remove_collisions(mesh)
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    unreal.EditorAssetLibrary.save_asset(DEST + "/" + NAME, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    log("%s %s .. %s, triangles %s, slots %s" % (NAME, [round(q) for q in b.min.to_tuple()], [round(q) for q in b.max.to_tuple()],
                                                [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())], [s.material_interface.get_name() for s in mesh.static_materials]))


def place():
    """on the open map; returns the actor"""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    if LABEL in acts:
        sub.destroy_actor(acts[LABEL])
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0), R(0, 0, 0))
    a.set_actor_label(LABEL)
    a.set_folder_path(FOLDER)
    c, like = a.static_mesh_component, acts["G34_Volcano"].static_mesh_component
    c.set_static_mesh(unreal.load_asset(DEST + "/" + NAME))
    c.set_mobility(like.get_editor_property("mobility"))
    c.set_collision_profile_name(like.get_collision_profile_name())
    return a


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    a = place()
    pack = a.get_outermost()
    if pack.get_name() != MAP:
        raise RuntimeError("it lies in " + pack.get_name())
    log("placed on %s, saved: %s" % (pack.get_name(), unreal.EditorLoadingAndSavingUtils.save_packages([pack], False)))


def do_check():
    """What passes today must pass with the rock: every lane is tried without it and with it"""
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    rock = place()
    lib, draw = unreal.SystemLibrary, unreal.DrawDebugTrace.NONE
    channel = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1

    def who(hit):
        t = hit.to_tuple()
        return next((q for q in t if isinstance(q, unreal.Actor)), None), t[0]

    def sweep(kind, x, y0, y1, z, ignore):
        a, b = V(x, y0, z), V(x, y1, z)
        if kind == "player":
            return lib.capsule_trace_single(world, a, b, 34.0, 88.0, channel, False, ignore, draw, False)
        return lib.box_trace_single(world, a, b, V(80, 150, 90), R(0, 0, 0), channel, False, ignore, draw, False)

    bad, tried, free = 0, 0, {"player": 0, "tuktuk": 0}
    for kind, half, lift in (("player", 34, 60), ("tuktuk", 80, 45)):                  # over the rails and the bumps of the floor
        for x in range(-2400, -1199, 20):
            for y in range(-900, 500, 50):                                              # short steps, so that one stone does not hide the rest
                z = 545.0 + lift + (88 if kind == "player" else 90)
                before, after = sweep(kind, x, y, y + 50, z, [rock]), sweep(kind, x, y, y + 50, z, [])
                tried += 1
                free[kind] += before is None
                if before is None and after is not None:
                    bad += 1
                    if bad < 25:
                        log("IN THE WAY: %s at x %d y %d" % (kind, x, y))
    straight = {k: [x for x in range(-2400, -1199, 10) if sweep(k, x, -900, 480, 545.0 + lift + h, []) is None] for k, lift, h in (("player", 60, 88), ("tuktuk", 45, 90))}
    old = {k: [x for x in range(-2400, -1199, 10) if sweep(k, x, -900, 480, 545.0 + lift + h, [rock]) is None] for k, lift, h in (("player", 60, 88), ("tuktuk", 45, 90))}
    for k in straight:
        log("%s straight through: before x %s .. %s, now %s .. %s" % (k, min(old[k], default=None), max(old[k], default=None), min(straight[k], default=None), max(straight[k], default=None)))
    log("tried %d places (free before: %s), the new rock is in the way at %d" % (tried, free, bad))


if __name__ == "__main__":
    for step in sys.argv[1:] or ["import", "map"]:
        {"import": do_import, "map": do_map, "check": do_check}[step]()
