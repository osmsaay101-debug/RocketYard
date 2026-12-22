"""
G-52: things found in the soil of the mine, from SourceArt/Art/CaveFinds (made by Tools/Blender/build_cave_finds_a_g52.py) to /Game/Art/CaveFinds:
the shared material of all finds, drum, trumpet, megaphone, dig gauge with needle, chest closed and open.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_finds_a_g52.py [mats] [check] [SM_...]"

Without words everything is imported. M_CaveFind takes its colours from the vertices, no texture per model:
  vertex RGB = base colour, stored sRGB coded (Blender: linear float colours, FBX export with colors_type="SRGB"), vertex A = open to the light (1) .. hollow (0)
  UV0        = laid on from the sides, 1 UV = 30 cm; only the fine scratches and the soil use it
"""
import os
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_props_g43 as g43  # noqa: E402

SRC, DEST = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/CaveFinds/", "/Game/Art/CaveFinds"
EAL, MEL, TOOLS, V, MINE = g43.EAL, g43.MEL, g43.TOOLS, unreal.Vector, g43.MINE
PARAMS = {"Rough": 0.35, "Metal": 0.0, "Grime": 0.5, "Bump": 0.5}
# In the dark of the mine a true metal has nothing to mirror and turns black: these keep part of their colour as paint, FIND draws the reflections into it
INSTANCES = {
    "MI_Find_Paint": {"Rough": 0.30, "Metal": 0.0, "Grime": 0.50, "Bump": 0.45},
    "MI_Find_Metal": {"Rough": 0.30, "Metal": 0.70, "Grime": 0.30, "Bump": 0.30},
    "MI_Find_Matte": {"Rough": 0.78, "Metal": 0.0, "Grime": 0.55, "Bump": 0.90},
    "MI_Find_Dial": {"Rough": 0.62, "Metal": 0.0, "Grime": 0.22, "Bump": 0.30},
    "MI_Find_Rubber": {"Rough": 0.46, "Metal": 0.0, "Grime": 0.42, "Bump": 0.30},
    "MI_Find_Mirror": {"Rough": 0.13, "Metal": 0.75, "Grime": 0.18, "Bump": 0.08},
}
SLOTS = {"M_" + n[3:]: DEST + "/" + n for n in INSTANCES}
WOOD = {"MI_Find_Timber": {"Grime": 0.40}}
SLOTS["M_Find_Timber"] = DEST + "/MI_Find_Timber"
# mesh: collision None = one hull round it all | ("box", centre, size) | ("ball", centre, radius) | ("capsule along x", centre, radius, length), screen sizes of the LODs
MESHES = {
    "SM_Find_Drum": (None, (1.0, 0.20, 0.07)),
    "SM_Find_Horn": ([("box", (0, 0, 6.5), (50, 11, 13))], (1.0, 0.20, 0.07)),
    "SM_Find_Megaphone": ([("box", (0, 0, 11), (35, 21, 22))], (1.0, 0.20, 0.07)),
    "SM_DigGauge": ([("box", (0, 0, 57), (62, 92, 114)), ("box", (0, 0, 157), (30, 88, 88))], (1.0, 0.30, 0.10)),
    "SM_DigGauge_Needle": ([], (1.0, 0.12, 0.04)),
    "SM_CaveChest_Closed": ([("box", (0, 0, 30), (55, 95, 60))], (1.0, 0.25, 0.08)),
    "SM_CaveChest_Open": ([("box", (0, 0, 19.5), (55, 95, 39)), ("box", (-37, 0, 66), (28, 95, 54))], (1.0, 0.25, 0.08)),
}


def log(m):
    unreal.log_warning("VV [G52A] " + m)


class Graph(g43.Graph):
    def __init__(self, name, **props):
        self.path, self.y = DEST + "/" + name, -600
        self.m = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
        for k, v in props.items():
            self.m.set_editor_property(k, v)


# Soil sits in the hollows (low vertex alpha) and in patches; under it a metal is no metal any more. Big = noise once per UV, Small = five times
SOIL = """
float3 c = pow(max(VC, 0.0), 2.2);
float hollow = 1.0 - VA, blot = Big.r * 0.55 + Big.g * 0.45, grain = Small.g * 0.6 + Small.r * 0.4;
float want = hollow * 0.95 + (blot - 0.5) * 0.85 + (grain - 0.5) * 0.38 - 0.74 + Grime * 0.62;
float soil = saturate(want * 3.2) * saturate(Grime * 1.9);
float dust = saturate(want * 0.9 + 0.30) * Grime * 0.42;
float3 earth = lerp(float3(0.075, 0.037, 0.017), float3(0.215, 0.120, 0.060), grain);
float cover = saturate(soil * 0.93 + dust);
earth *= lerp(0.55, 1.0, VA);
Occ = lerp(0.30, 1.0, VA);
"""
FIND = SOIL + """
float3 r = 2.0 * dot(Nv, Vv) * Nv - Vv;
float e = r.z * 0.5 + 0.5, shine = lerp(0.36, 1.30, smoothstep(0.46, 0.66, e)) + 0.42 * exp(-pow((e - 0.24) * 8.0, 2.0));
c *= lerp(1.0, shine * (1.0 + 0.16 * sin(r.x * 4.0 + r.y * 3.0)), saturate(Metal * 1.4));
c *= lerp(0.90, 1.06, grain) * lerp(0.42, 1.0, VA);
Metallic = Metal * (1.0 - cover);
Rough_ = lerp(saturate(Rough + (grain - 0.45) * 0.20 + (Small.b - 0.5) * 0.10), 0.93, cover);
Normal = normalize(float3(Nrm.xy * Bump * lerp(1.0, 2.6, soil) + (Small.rg - 0.5) * 0.25 * soil, 1.0));
return lerp(c, earth, cover);
"""
# The timber picture of the mine, tinted and shaded by the vertices; the same soil on it. UV0 is the picture here
TIMBER = SOIL + """
c *= BC * 1.25 * lerp(0.34, 1.0, VA);
Metallic = ORM.z * (1.0 - cover);
Rough_ = lerp(ORM.y, 0.93, cover);
Occ *= ORM.x;
Normal = normalize(float3(Nrm.xy * lerp(1.0, 0.7, cover), Nrm.z));
return lerp(c, earth, cover);
"""


def material(name, code, params, picture):
    path = DEST + "/" + name
    if EAL.does_asset_exist(path):                                                     # already built: only the code changes, the nodes stay (other inputs: delete the file first)
        m = unreal.load_asset(path)
        MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR).set_editor_property("code", code)
        MEL.recompile_material(m)
        EAL.save_asset(path, only_if_is_dirty=False)
        return
    g = Graph(name, used_with_instanced_static_meshes=True)
    macro, tile = "/Game/Art/DormIsland/Textures/T_Dorm_Macro", lambda t: g.node("TextureCoordinate", u_tiling=t, v_tiling=t)
    big, small = g.tex(macro, "MASKS"), g.tex(macro, "MASKS")
    links = []
    if picture:                                                                        # one plank covers a tenth of the picture: soil about as large as on the rest
        n, where = g.tex(picture + "_N", "NORMAL"), ((3.0, big), (13.0, small))
        links = [("BC", g.tex(picture + "_BC", "COLOR"), "RGB"), ("ORM", g.tex(picture + "_ORM", "MASKS"), "RGB")]
    else:
        n = g.tex("/Game/Art/DormIsland/Textures/T_DormB_Steel_N", "NORMAL")
        where = ((1.0, big), (5.0, small), (2.0, n))
        links = [("Nv", g.node("VertexNormalWS"), ""), ("Vv", g.node("CameraVectorWS"), "")]
    for t, x in where:
        assert MEL.connect_material_expressions(tile(t), "", x, "UVs")
    vc = g.node("VertexColor")
    links += [("VC", vc, ""), ("VA", vc, "A"), ("Big", big, "RGB"), ("Small", small, "RGB"), ("Nrm", n, "RGB")]
    links += [(k, g.node("ScalarParameter", parameter_name=k, default_value=v), "") for k, v in params.items()]
    c = g.custom(code, (("Metallic", 1), ("Rough_", 1), ("Occ", 1), ("Normal", 3)), *links)
    for prop, out in (("BASE_COLOR", "return"), ("METALLIC", "Metallic"), ("ROUGHNESS", "Rough_"), ("AMBIENT_OCCLUSION", "Occ"), ("NORMAL", "Normal")):
        g.out(c, prop, out)
    g.save()


def materials():
    material("M_CaveFind", FIND, PARAMS, None)
    material("M_CaveFind_Timber", TIMBER, {"Grime": 0.4}, MINE + "Textures/T_Mine_Timber")
    for name, values in {**INSTANCES, **WOOD}.items():
        p = DEST + "/" + name
        mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset(DEST + ("/M_CaveFind_Timber" if name in WOOD else "/M_CaveFind")))
        for k, v in values.items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, v)
        MEL.update_material_instance(mi)
        EAL.save_asset(p, only_if_is_dirty=False)
    log("materials saved")


def shapes(items):
    agg, box, ball, rod = unreal.KAggregateGeom(), [], [], []
    for kind, at, size, *more in items:
        e = {"box": unreal.KBoxElem, "ball": unreal.KSphereElem}.get(kind, unreal.KSphylElem)()
        e.set_editor_property("center", V(*at))
        if kind == "box":
            for k, v in zip("xyz", size):
                e.set_editor_property(k, v)
            box.append(e)
        else:
            e.set_editor_property("radius", size)
            if more:
                e.set_editor_property("length", more[0])
                e.set_editor_property("rotation", unreal.Rotator(pitch=90))
            (rod if more else ball).append(e)
    agg.set_editor_property("box_elems", box)
    agg.set_editor_property("sphere_elems", ball)
    agg.set_editor_property("sphyl_elems", rod)
    return agg


def meshes(only):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (solid, screens) in MESHES.items():
        if (only and n not in only) or not os.path.exists(SRC + n + ".fbx"):
            continue
        path = DEST + "/" + n
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.options = SRC + n + ".fbx", DEST, n, o
        t.replace_existing = t.automated = True
        t.save = False                                                                 # in place, not deleted before: C++ holds some of them
        TOOLS.import_asset_tasks([t])
        mesh = unreal.load_asset(path)
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(SLOTS[str(m.material_slot_name)]))
        for i in (1, 2):
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, list(screens))
        body = mesh.get_editor_property("body_setup")
        sm.remove_collisions(mesh)
        if solid is None:
            sm.set_convex_decomposition_collisions(mesh, 1, 24, 100000)
        else:
            body.set_editor_property("agg_geom", shapes(solid))
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        EAL.save_asset(path, only_if_is_dirty=False)


def check():
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n in MESHES:
        if not EAL.does_asset_exist(DEST + "/" + n):
            continue
        mesh = unreal.load_asset(DEST + "/" + n)
        q, lods = mesh.get_bounding_box(), range(sm.get_lod_count(mesh))
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s sections %s slots %s solids %d" % (
            n, q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z, [mesh.get_num_triangles(i) for i in lods], [mesh.get_num_sections(i) for i in lods],
            [(str(m.material_slot_name), m.material_interface.get_name()) for m in mesh.static_materials], sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh)))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in MESHES]
    if "check" not in sys.argv:
        if "mats" in sys.argv or not names:
            materials()
        if names or "mats" not in sys.argv:
            meshes(names)
    check()
