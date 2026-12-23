"""
G-70: the concrete wall round the dorm island: two picture sets, the material MI_DormB_Wall and eleven meshes with their far versions.
Works with the functions and the master material of import_dorm_cellblock_g47.py. No map is opened or saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dorm_wall_g70.py [tex] [mat] [mesh] [check] [only=SM_...,SM_...]"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_dorm_cellblock_g47 as G  # noqa: E402

EAL, MEL, D, SRC = G.EAL, G.MEL, G.D, G.SRC
SLOTS = dict(G.SLOT, DormB_Wall="Wall")
WALL = [1.0, 0.40, 0.16, 0.06]                                 # a piece is 3.2 m in radius: from about 14, 35 and 95 m
WIRE = [1.0, 0.34, 0.11]                                       # 2.1 m: from about 11 and 34 m
MESHES = {"SM_Dorm_Wall_" + n: WALL for n in ("A", "B", "C", "D", "E", "Hole", "Post", "Corner")}
MESHES.update({"SM_Dorm_Wall_Wire_A": WIRE, "SM_Dorm_Wall_Wire_B": WIRE, "SM_Dorm_WallSheet": [1.0, 0.30, 0.12, 0.05]})


def log(m):
    unreal.log_warning("VV [G70] " + m)


def do_tex():
    G.SETS = ("Wall", "Gravel")
    G.do_tex(["_Wall_", "_Gravel_"])
    for k in ("BC", "N", "ORM"):                               # read inside the shader text: the streamer cannot see how large it is drawn
        p = D + "/Textures/T_DormB_Gravel_" + k
        unreal.load_asset(p).set_editor_property("never_stream", True)
        EAL.save_asset(p, only_if_is_dirty=False)


def do_mat():
    G.INST = {"Wall": ("Wall", ("Bricks",), dict(Tile=3.0, DampAmt=0.8, DirtH=90, DirtAmt=0.8, MacroAmt=0.75, RunAmt=0.5, GroundZ=440))}
    G.do_instances(unreal.load_asset(D + "/Materials/M_DormB_Master"))
    p = D + "/Materials/MI_DormB_Wall"
    mi = unreal.load_asset(p)
    for k in ("BC", "N", "ORM"):                               # broken places show gravel, not bricks
        MEL.set_material_instance_texture_parameter_value(mi, "Brick" + k, unreal.load_asset(D + "/Textures/T_DormB_Gravel_" + k))
    MEL.update_material_instance(mi)
    EAL.save_asset(p, only_if_is_dirty=False)


def slots(sm, m, i):
    return [sm.get_lod_material_slot(m, i, q) for q in range(m.get_num_sections(i))]


def do_mesh(only):
    sm = G.editor()
    for n, screens in MESHES.items():
        if only and n not in only:
            continue
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.remove_degenerates = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        if EAL.does_asset_exist(D + "/" + n):
            old = unreal.load_asset(D + "/" + n)
            sm.remove_lods(old)
            old.set_editor_property("static_materials", [])
        mesh = G.task(SRC + n + ".fbx", D, n, o)
        first = slots(sm, mesh, 0)
        for i in range(1, len(screens)):
            if sm.import_lod(mesh, i, SRC + "LOD/%s_LOD%d.fbx" % (n, i)) != i:
                log("LOD %d of %s FAILED" % (i, n))
        for i, s in enumerate(mesh.static_materials):
            slot = str(s.material_slot_name)
            if slot not in SLOTS:
                log("%s: UNKNOWN SLOT %s" % (n, slot))
                continue
            mesh.set_material(i, unreal.load_asset(D + "/Materials/MI_DormB_" + SLOTS[slot]))
        for i in range(len(screens)):
            b = sm.get_lod_build_settings(mesh, i)
            b.set_editor_property("use_full_precision_u_vs", True)
            for k in ("generate_lightmap_u_vs", "recompute_normals", "remove_degenerates"):
                b.set_editor_property(k, False)
            sm.set_lod_build_settings(mesh, i, b)
            for q in range(mesh.get_num_sections(i)):
                sm.enable_section_collision(mesh, "Wire" not in n, i, q)
                sm.enable_section_cast_shadow(mesh, "Wire" not in n or i == 0, i, q)       # thin wire far away: its shadow is only noise
            if i == 0:
                for q, k in enumerate(first):                  # importing far versions shifts the slots of the near mesh
                    sm.set_lod_material_slot(mesh, k, 0, q)
        sm.set_lod_screen_sizes(mesh, screens)
        sm.remove_collisions(mesh)
        if "Wire" not in n:
            mesh.set_editor_property("lod_for_collision", 3)
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        EAL.save_asset(D + "/" + n, only_if_is_dirty=False)


def do_check(only):
    sm = G.editor()
    for n in MESHES:
        if only and n not in only:
            continue
        m = unreal.load_asset(D + "/" + n)
        b, k = m.get_bounding_box(), m.get_num_lods()
        log("%s %s %s tris %s screens %s col %d" % (n, [round(q) for q in b.min.to_tuple()], [round(q) for q in b.max.to_tuple()], [m.get_num_triangles(i) for i in range(k)],
            [round(q, 2) for q in sm.get_lod_screen_sizes(m)], m.get_editor_property("lod_for_collision")))
        log("   slots %s use %s" % ([str(s.material_slot_name)[6:] + ("" if s.material_interface else " EMPTY") for s in m.static_materials], [slots(sm, m, i) for i in range(k)]))


if __name__ == "__main__":
    pick = next((a[5:].split(",") for a in sys.argv if a.startswith("only=")), [])
    want = [a for a in sys.argv[1:] if "=" not in a] or ["tex", "mat", "mesh", "check"]
    for s in ("tex", "mat", "mesh", "check"):
        if s in want:
            {"tex": do_tex, "mat": do_mat, "mesh": lambda: do_mesh(pick), "check": lambda: do_check(pick)}[s]()
