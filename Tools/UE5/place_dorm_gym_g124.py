"""
G-124: the gym's bag, dumbbells and plates are meshes of their own; the game spawns them, the map keeps what stands.

  import  the cut models of Tools/Blender/build_dorm_gym_g124.py: standing meshes with collision that things can lie in and lean on, loose parts
          with their UCX_ hulls; every part wears the material of the asset it came from (MI_Dorm_Gym_Sandbag / _Dumbbells / _PlateStack)
  sounds  SourceArt/Audio/Gym/*.wav (Tools/Audio/make_gym_sounds_g124.py) -> /Game/Audio/Gym
  map     takes the barbell's actor out (the game puts it on the bench) and saves the map
  check   logs meshes, hulls, detail levels, and the gym's actors on the map

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_gym_g124.py import"
place_dorm_west_g27.py import/map would bring back a rack and a stand without collision: run "import" of this file after it.
"""
import glob
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_west_g27 as west

log, DEST, MATS, V, EAL = west.log, west.DEST, west.MATS, unreal.Vector, unreal.EditorAssetLibrary
west.TAG = "G124"
GYM, AUDIO = "SM_Dorm_Gym_", "/Game/Audio/Gym"
WAVS = unreal.SystemLibrary.get_project_directory() + "SourceArt/Audio/Gym/"
BAKED = ("Dumbbells", "PlateStack")                           # the sandbag's pictures did not change
# name: material, hulls in the file, radius (cm) of the whole asset it was cut from: its detail levels change at the same distance as before
STAND = {"Sandbag": ("Sandbag", 0, 153.0), "Dumbbells": ("Dumbbells", 0, 61.0), "PlateStack": ("PlateStack", 0, 59.0)}
LOOSE = {"Bag": ("Sandbag", 0, 153.0)}
LOOSE.update({"Dumbbell_%02d" % i: ("Dumbbells", 3, 61.0) for i in range(1, 6)})
LOOSE.update({"Plate_%02d" % i: ("PlateStack", 1, 59.0) for i in range(1, 7)})
# centre, size, pitch: what things lie on (cm, in the space of the mesh)
BOXES = {
    "Dumbbells": [((s * 7.5, 0, 30.8), (0.6, 106, 3.4), 0) for s in (-1, 1)] + [((s * 6.15, 0, 29.3), (3.0, 106, 0.5), 0) for s in (-1, 1)]        # rails
    + [((s * 7.5, y, 33.0), (0.8, 0.8, 3.4), 0) for s in (-1, 1) for y in (31.0, 10.0, -11.5, -32.0)]                                             # pegs
    + [((s * 12.0, y, 14.85), (3.0, 3.0, 29.9), s * 17.5) for s in (-1, 1) for y in (-49, 49)]                                                    # legs
    + [((0, y, 12.5), (27, 2.6, 0.5), 0) for y in (-49, 49)] + [((0, 0, 13.7), (3.0, 98, 2.0), 0)],                                               # ties
    # the block is a little short at the back, where the drum lid leans over its edge
    "PlateStack": [((0, 1.7, 1.95), (30, 26.4, 7.5), 0), ((0, 0, 6.1), (15, 15, 0.8), 0), ((0, 6.0, 55.8), (1.4, 6.6, 4.6), 0)],
}
POSTS = {"PlateStack": [((0, 0, 33.0), 3.0, 54.0)]}           # centre, radius, length without the round ends


def simple(mesh, name):
    agg, boxes, posts = unreal.KAggregateGeom(), [], []
    for at, size, pitch in BOXES[name]:
        b = unreal.KBoxElem()
        b.set_editor_property("center", V(*at))
        b.set_editor_property("rotation", unreal.Rotator(0.0, pitch, 0.0))       # roll, pitch, yaw
        for k, v in zip("xyz", size):
            b.set_editor_property(k, float(v))
        boxes.append(b)
    for at, r, l in POSTS.get(name, ()):
        c = unreal.KSphylElem()
        c.set_editor_property("center", V(*at))
        c.set_editor_property("radius", r)
        c.set_editor_property("length", l)
        posts.append(c)
    agg.set_editor_property("box_elems", boxes)
    agg.set_editor_property("sphyl_elems", posts)
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)


def do_import():
    west.import_textures(["T_Dorm_Gym_%s_%s" % (n, s) for n in BAKED for s in ("BC", "N", "ORM")])
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for name, (mat, hulls, whole) in dict(STAND, **LOOSE).items():
        path = DEST + "/" + GYM + name
        if name in LOOSE and EAL.does_asset_exist(path):
            EAL.delete_asset(path)                            # else old hulls stay
        t, o = unreal.AssetImportTask(), unreal.FbxImportUI()
        t.filename, t.destination_path, t.destination_name = west.SRC + GYM + name + ".fbx", DEST, GYM + name
        t.replace_existing = t.automated = True
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.one_convex_hull_per_ucx, d.auto_generate_collision = True, False, True, bool(hulls)
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = unreal.load_asset(path)
        if not mesh:
            log("FAILED %s" % name)
            continue
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, unreal.load_asset(MATS + "/MI_Dorm_Gym_" + mat))
        k = mesh.get_bounds().sphere_radius / whole
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in ((1.0, 1.0), (0.45, 0.22 * k), (0.15, 0.07 * k))]
        sm.set_lods(mesh, opt)
        if not hulls:
            sm.remove_collisions(mesh)
        body = mesh.get_editor_property("body_setup")
        if name in BOXES:
            simple(mesh, name)
        elif name == "Sandbag":
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        else:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        EAL.save_asset(path, only_if_is_dirty=False)
        describe(sm, name, mesh)


def describe(sm, name, mesh):
    b, body = mesh.get_bounding_box(), mesh.get_editor_property("body_setup")
    g = body.get_editor_property("agg_geom")
    n = [len(g.get_editor_property(k)) for k in ("convex_elems", "box_elems", "sphyl_elems")]
    want = dict(STAND, **LOOSE)[name][1]
    log("%-12s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s at %s, %s, hulls %d boxes %d capsules %d, %s, nanite %s%s" % (
        name, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [round(s, 3) for s in sm.get_lod_screen_sizes(mesh)],
        [m.material_interface.get_name() for m in mesh.static_materials], n[0], n[1], n[2], str(body.get_editor_property("collision_trace_flag")).split(".")[-1].split(":")[0],
        mesh.get_editor_property("nanite_settings").get_editor_property("enabled"), "" if n[0] == want else "  WRONG, should be %d hulls" % want))


def do_sounds():
    names = [os.path.splitext(os.path.basename(f))[0] for f in sorted(glob.glob(WAVS + "SFX_Gym_*.wav"))]
    tasks = []
    for n in names:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = WAVS + n + ".wav", AUDIO, n
        t.replace_existing = t.automated = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for n in names:
        w = unreal.load_asset(AUDIO + "/" + n)
        if not isinstance(w, unreal.SoundWave):
            log("FAILED %s" % n)
            continue
        w.set_editor_property("looping", False)
        EAL.save_asset(AUDIO + "/" + n, only_if_is_dirty=False)
        log("%s %.2f s, channels %d" % (n, w.get_editor_property("duration"), w.get_editor_property("num_channels")))


def do_map():
    sub, world = west.load()
    gone = [a for a in sub.get_all_level_actors() if a.get_actor_label().endswith("_Dorm_Gym_Barbell")]
    names = [a.get_actor_label() for a in gone]
    for a in gone:
        sub.destroy_actor(a)
    log("taken out %s%s" % (names, ", map saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, west.MAP) if gone else ", nothing to save"))


def do_check():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n in dict(STAND, **LOOSE):
        describe(sm, n, unreal.load_asset(DEST + "/" + GYM + n))
    sub, world = west.load()
    for a in sub.get_all_level_actors():
        n = a.get_actor_label()
        if "Dorm_Gym" in n:
            k, p, r = a.static_mesh_component, a.get_actor_location(), a.get_actor_rotation()
            log("%s at %.1f %.1f %.1f yaw %.1f shows %s, %s, %s" % (n, p.x, p.y, p.z, r.yaw, k.static_mesh.get_name(), [m.get_name() for m in k.get_materials()], k.get_collision_profile_name()))


if __name__ == "__main__":
    {"import": do_import, "sounds": do_sounds, "map": do_map, "check": do_check}[next(a for a in sys.argv[1:] if a in ("import", "sounds", "map", "check"))]()
