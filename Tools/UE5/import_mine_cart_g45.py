"""
G-45: the braked mine cart in pieces, from SourceArt/Art/MainIsland/Mine (made by Tools/Blender/build_mine_cart_g45.py) to /Game/Art/DailyCave.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_mine_cart_g45.py [mats] [check] [SM_...]"

Without words everything is imported. New is only M_MineCart_Nugget: vector "Color" (crystals), scalar "Glow"; vertex colour R = crystal, G = open to hollow.
"""
import os
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_props_g43 as g43  # noqa: E402

DEST, SRC, MINE = g43.DEST, g43.SRC, g43.MINE
EAL, MEL, TOOLS, V = g43.EAL, g43.MEL, g43.TOOLS, unreal.Vector
SLOTS = {"M_Mine_Timber": MINE + "Materials/MI_Mine_Timber", "M_Dorm_Gym_Sandbag": "/Game/Art/DormIsland/Materials/MI_Dorm_Gym_Sandbag",
         "M_CaveGas_Rock": DEST + "/M_CaveGas_Rock", "M_MineCart_Nugget": DEST + "/M_MineCart_Nugget"}
LEAN_X, LEAN_Y = 0.293, 0.207                                                          # how much the walls of the hopper lean out


def wall(s, end):
    """Box of one wall of the hopper: centre, size, rotation"""
    k = LEAN_X if end else LEAN_Y
    mid = (60.0 if end else 38.0) + k * 29.0 - 0.7
    up = V(s * k, 0, 1) if end else V(0, s * k, 1)
    along = V(1, 0, -s * k) if end else V(1, 0, 0)
    size = (2.6, 98.0, 58.0 * up.length()) if end else (148.0, 2.6, 58.0 * up.length())
    return ((s * mid, 0, 29.0) if end else (0, s * mid, 29.0), size, unreal.MathLibrary.make_rot_from_zx(up, along))


# mesh: collision boxes in cm (centre, size[, rotation]), screen sizes of the LODs. Chassis to load have three models of their own, the nugget is reduced
MESHES = {
    "SM_MineCart_Chassis": ([((0, 0, 28), (190, 90, 28))], (1.0, 0.30, 0.10)),
    "SM_MineCart_Wheels": ([], (1.0, 0.17, 0.055)),
    "SM_MineCart_Brake": ([], (1.0, 0.12, 0.04)),
    "SM_MineCart_Hopper": ([((0, 0, 1.8), (120, 76, 3.6)), wall(1, False), wall(-1, False), wall(1, True), wall(-1, True)], (1.0, 0.30, 0.10)),
    "SM_MineCart_Load": ([], (1.0, 0.26, 0.09)),
    "SM_MineCart_Nugget": ([], (1.0, 0.05, 0.02)),
}


def log(m):
    unreal.log_warning("VV [G45] " + m)


NUGGET = """
float g = dot(BC, float3(0.35, 0.45, 0.2)), m = saturate(VC.r);
float k = saturate((m * 1.7 - 0.62 + (g - 0.25) * 0.9) * 4.0);
float3 rock = lerp(g.xxx, BC, 0.55) * float3(0.36, 0.35, 0.36) * lerp(0.70, 1.20, ORM.z) * lerp(0.30, 1.0, VC.g);
float3 glass = Color.rgb * lerp(0.30, 0.75, m) + Edge * 0.12;
Rough = lerp(ORM.y, 0.22, k);
Glowing = Color.rgb * (Glow * k * lerp(0.10, 0.42, m * m) * lerp(1.0, 0.45, Edge));
Normal = normalize(lerp(Nrm, float3(Nrm.xy * 0.25, 1.0), k));
return lerp(rock, glass, k);
"""


def nugget():
    """The Fresnel must take the normal of the vertex: the normal of the pixel is made by the very node that uses the Fresnel, and that does not compile"""
    path = DEST + "/M_MineCart_Nugget"
    if EAL.does_asset_exist(path):                                                     # its nodes must not be deleted (C++ holds it): mend what is there
        m = unreal.load_asset(path)
        c = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
        c.set_editor_property("code", NUGGET)
        f = next(x for x in MEL.get_inputs_for_material_expression(m, c) if isinstance(x, unreal.MaterialExpressionFresnel))
        if not [x for x in MEL.get_inputs_for_material_expression(m, f) if isinstance(x, unreal.MaterialExpressionVertexNormalWS)]:
            n = MEL.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -1100, 0)
            assert MEL.connect_material_expressions(n, "", f, "Normal")
        MEL.recompile_material(m)
        EAL.save_asset(path, only_if_is_dirty=False)
        log("M_MineCart_Nugget mended")
        return
    g = g43.Graph("M_MineCart_Nugget", used_with_instanced_static_meshes=True)
    t = MINE + "Textures/T_Mine_Rock_"
    bc, orm, n = g.tex(t + "BC", "COLOR"), g.tex(t + "ORM", "MASKS"), g.tex(t + "N", "NORMAL")
    c = g.custom(NUGGET, (("Rough", 1), ("Glowing", 3), ("Normal", 3)), ("BC", bc, "RGB"), ("ORM", orm, "RGB"), ("Nrm", n, "RGB"), ("VC", g.node("VertexColor"), ""),
                 ("Edge", g.node("Fresnel", ("Normal", g.node("VertexNormalWS"), ""), exponent=2.5), ""), ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(1.0, 0.42, 0.06, 1)), ""),
                 ("Glow", g.node("ScalarParameter", parameter_name="Glow", default_value=1.0), ""))
    for prop, out in (("BASE_COLOR", "return"), ("ROUGHNESS", "Rough"), ("EMISSIVE_COLOR", "Glowing"), ("NORMAL", "Normal")):
        g.out(c, prop, out)
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.save()


def meshes(only):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (boxes, screens) in MESHES.items():
        if only and n not in only:
            continue
        path = DEST + "/" + n
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.options = SRC + n + ".fbx", DEST, n, o
        t.replace_existing = t.automated = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        mesh = unreal.load_asset(path)
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(SLOTS[str(m.material_slot_name)]))
        own = [i for i in (1, 2) if os.path.exists(SRC + "%s_LOD%d.fbx" % (n, i))]
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in zip((1.0, 0.55, 0.25), screens)][:min(own + [3])]
        sm.set_lods(mesh, opt)
        for i in own:
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, list(screens))
        sm.remove_collisions(mesh)
        agg, out = unreal.KAggregateGeom(), []
        for b in boxes:
            e = unreal.KBoxElem()
            for k, v in [("center", V(*b[0])), ("x", b[1][0]), ("y", b[1][1]), ("z", b[1][2])] + ([("rotation", b[2])] if len(b) > 2 else []):
                e.set_editor_property(k, v)
            out.append(e)
        agg.set_editor_property("box_elems", out)
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        EAL.save_asset(path, only_if_is_dirty=False)


def check():
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n in MESHES:
        mesh = unreal.load_asset(DEST + "/" + n)
        q = mesh.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s sections %s slots %s" % (
            n, q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [mesh.get_num_sections(i) for i in range(sm.get_lod_count(mesh))],
            [(str(m.material_slot_name), m.material_interface.get_name()) for m in mesh.static_materials]))
        for b in mesh.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"):
            c, r = b.get_editor_property("center"), b.get_editor_property("rotation")
            log("%s   box centre %.1f %.1f %.1f size %.1f %.1f %.1f pitch %.1f yaw %.1f roll %.1f" % (n[12:], c.x, c.y, c.z, b.get_editor_property("x"), b.get_editor_property("y"), b.get_editor_property("z"), r.pitch, r.yaw, r.roll))
    for p in SLOTS.values():
        log("%s: instances %s" % (p.split("/")[-1], unreal.load_asset(p).get_base_material().get_editor_property("used_with_instanced_static_meshes")))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in MESHES]
    if "check" not in sys.argv:
        if "mats" in sys.argv or not names:
            nugget()
        if names or "mats" not in sys.argv:
            unreal.load_module("StaticMeshEditor")
            meshes(names)
    check()
