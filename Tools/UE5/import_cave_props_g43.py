"""
G-43: props of the daily cave, from SourceArt/Art/MainIsland/Mine (made by Tools/Blender/build_cave_props_g43.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_props_g43.py [mats] [SM_...]"

Without names everything is imported. The meshes wear older materials; new are only the rock and the glow of the gas vent and a darkened
instance of the mine timber for the painted field of the notice board. No new textures.
"""
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC = ROOT + "SourceArt/Art/MainIsland/Mine/"
DEST = "/Game/Art/DailyCave"
MINE, ROAD = "/Game/Art/MainIsland/Mine/", "/Game/Art/MainIsland/Roadside/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
V = unreal.Vector
NEAR = ((1.0, 1.0), (0.45, 0.28), (0.15, 0.10))
LAST = {"SM_CaveSack_Pile": 0.24}                                                      # with less, the bucket gets holes
# mesh: collision boxes in cm (centre, size)
MESHES = {
    "SM_CaveRail_Short": [],
    "SM_CaveRail_Broken": [],
    "SM_CaveSwitch_Lever": [((0, -8, 55), (52, 68, 110))],
    "SM_Cave_GasVent": [],
    "SM_CaveDaySign": [],
    "SM_CaveSack_Pile": [((-2, 0, 29), (112, 72, 58))],
}
SLOTS = {"M_Mine_Timber": MINE + "Materials/MI_Mine_Timber", "M_Road_Props": ROAD + "Materials/MI_Road_Props", "M_Dorm_Gym_Sandbag": "/Game/Art/DormIsland/Materials/MI_Dorm_Gym_Sandbag", "M_CaveGas_Rock": DEST + "/M_CaveGas_Rock",
         "M_CaveGas_Glow": DEST + "/M_CaveGas_Glow", "M_CaveDaySign_Paint": DEST + "/MI_CaveDaySign_Paint"}


def log(m):
    unreal.log_warning("VV [G43] " + m)


class Graph:
    def __init__(self, name, **props):
        self.path, self.y = DEST + "/" + name, -600
        self.m = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
        for k, v in props.items():
            self.m.set_editor_property(k, v)

    def node(self, cls, *links, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -900 + 220 * min(len(links), 3), self.y)
        self.y += 130
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def tex(self, path, kind):
        return self.node("TextureSample", texture=unreal.load_asset(path), sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))

    def custom(self, code, outs, *links):
        c = self.node("Custom", code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        ins, extra = [], []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, n in outs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n))
            extra.append(o)
        c.set_editor_property("additional_outputs", extra)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop

    def save(self):
        MEL.recompile_material(self.m)
        EAL.save_asset(self.path, only_if_is_dirty=False)


# dark rock; the sulphur sits first on what stands high in the rock picture, thin and greenish at its border, pale and thick in the middle
ROCK = """
float g = dot(BC, float3(0.35, 0.45, 0.2)), h = ORM.z;
float3 c = lerp(g.xxx, BC, 0.55) * float3(0.36, 0.35, 0.36) * lerp(0.70, 1.20, h);
float k = saturate((VC.r * 1.55 - 0.45 + (h - 0.5) * 1.1 + (Fine.g - 0.5) * 0.9) * 2.6);
float thick = saturate(VC.r * 1.3 - 0.45 + (Fine.r - 0.5) * 1.2);
float3 s = lerp(Sulphur * float3(0.62, 0.66, 0.50), lerp(Sulphur, float3(0.74, 0.68, 0.34), 0.45), thick) * lerp(0.55, 1.12, saturate(g * 1.7 + Fine.b * 0.4));
c = lerp(c, s, k * 0.94) * lerp(0.25, 1.0, VC.g);
Rough = lerp(ORM.y, 0.88, k);
Occ = ORM.x * lerp(0.35, 1.0, VC.g);
return c;
"""
GLOW = """
float n = smoothstep(0.30, 0.72, Fine.r * 0.5 + Fine.b * 0.5), v = saturate(VC.r);
float hot = pow(v, 1.4) * lerp(0.35, 1.45, n);
return lerp(Color * float3(0.45, 0.75, 0.6), Color * 1.1 + float3(0.10, 0.05, 0.0), saturate(hot)) * (Glow * hot * 1.7);
"""


def again(name, prop, code):
    """Already built: only the code changes (the nodes of a material that C++ holds must not be deleted)"""
    if not EAL.does_asset_exist(DEST + "/" + name):
        return False
    m = unreal.load_asset(DEST + "/" + name)
    MEL.get_material_property_input_node(m, prop).set_editor_property("code", code)
    MEL.recompile_material(m)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    return True


def rock():
    if again("M_CaveGas_Rock", unreal.MaterialProperty.MP_BASE_COLOR, ROCK):
        return
    macro = "/Game/Art/DormIsland/Textures/T_Dorm_Macro"
    g = Graph("M_CaveGas_Rock", used_with_instanced_static_meshes=True)
    bc, orm, n = g.tex(MINE + "Textures/T_Mine_Rock_BC", "COLOR"), g.tex(MINE + "Textures/T_Mine_Rock_ORM", "MASKS"), g.tex(MINE + "Textures/T_Mine_Rock_N", "NORMAL")
    uv = g.node("TextureCoordinate", u_tiling=5.0, v_tiling=5.0)
    fine = g.tex(macro, "MASKS")
    assert MEL.connect_material_expressions(uv, "", fine, "UVs")
    c = g.custom(ROCK, (("Rough", 1), ("Occ", 1)), ("BC", bc, "RGB"), ("ORM", orm, "RGB"), ("Fine", fine, "RGB"), ("VC", g.node("VertexColor"), ""),
                 ("Sulphur", g.node("VectorParameter", parameter_name="Sulphur", default_value=unreal.LinearColor(0.56, 0.43, 0.035, 1)), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "ROUGHNESS", "Rough")
    g.out(c, "AMBIENT_OCCLUSION", "Occ")
    g.out(n, "NORMAL", "RGB")
    g.out(g.node("Constant", r=0.25), "SPECULAR")
    g.save()


def glow():
    if again("M_CaveGas_Glow", unreal.MaterialProperty.MP_EMISSIVE_COLOR, GLOW):
        return
    macro = "/Game/Art/DormIsland/Textures/T_Dorm_Macro"
    g = Graph("M_CaveGas_Glow", used_with_instanced_static_meshes=True, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    uv = g.node("TextureCoordinate", u_tiling=3.0, v_tiling=3.0)
    fine = g.tex(macro, "MASKS")
    assert MEL.connect_material_expressions(uv, "", fine, "UVs")
    c = g.custom(GLOW, (), ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(0.42, 1.0, 0.10, 1)), ""),
                 ("Glow", g.node("ScalarParameter", parameter_name="Glow", default_value=3.0), ""), ("VC", g.node("VertexColor"), ""), ("Fine", fine, "RGB"))
    g.out(c, "EMISSIVE_COLOR")
    g.save()


def do_mats():
    rock()
    glow()
    p = DEST + "/MI_CaveDaySign_Paint"
    mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset("MI_CaveDaySign_Paint", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(MINE + "Materials/MI_Mine_Timber"))
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", 0.06)
    MEL.update_material_instance(mi)
    EAL.save_asset(p, only_if_is_dirty=False)


def do_flags():
    """Every material of these meshes can be drawn as instances"""
    for p in SLOTS.values():
        b = unreal.load_asset(p).get_base_material()
        on = b.get_editor_property("used_with_instanced_static_meshes")
        if not on:
            b.set_editor_property("used_with_instanced_static_meshes", True)
            MEL.recompile_material(b)
            EAL.save_asset(b.get_path_name().split(".")[0], only_if_is_dirty=False)
        log("%s -> %s: instances %s" % (p.split("/")[-1], b.get_path_name().split(".")[0], "already on" if on else "SWITCHED ON AND SAVED"))


def do_import(only):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, boxes in MESHES.items():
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
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(LAST.get(n, p) if i == 2 else p, s) for i, (p, s) in enumerate(NEAR)]
        own = [i for i in (1, 2) if os.path.exists(SRC + "%s_LOD%d.fbx" % (n, i))]   # the reducer eats rails, rods and chains: such LODs are models of their own
        opt.reduction_settings = opt.reduction_settings[:min(own + [3])]
        sm.set_lods(mesh, opt)
        for i in own:
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, [s for _, s in NEAR])
        sm.remove_collisions(mesh)
        agg, out = unreal.KAggregateGeom(), []
        for c, s in boxes:
            b = unreal.KBoxElem()
            for k, v in (("center", V(*c)), ("x", s[0]), ("y", s[1]), ("z", s[2])):
                b.set_editor_property(k, v)
            out.append(b)
        agg.set_editor_property("box_elems", out)
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)   # without boxes nothing is hit at all
        EAL.save_asset(path, only_if_is_dirty=False)
        q = mesh.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s slots %s boxes %d" % (
            n, q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            [(str(m.material_slot_name), m.material_interface.get_name()) for m in mesh.static_materials], len(out)))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in MESHES]
    if "mats" in sys.argv or not names:
        do_mats()
        do_flags()
    if names or "mats" not in sys.argv:
        do_import(names)
