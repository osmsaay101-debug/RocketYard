"""
G-165: imports the junk that hangs on a fishing hook (Tools/Blender/build_sea_junk_g165.py) into /Game/Art/Fishing/Junk and the two pictures one sees from
inside the helmet and the underpants into /Game/UI/Junk.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_sea_junk_g165.py [mats] [names]"      (mats = only the materials)
  names: Soap Mine Undies UndiesFace Sock Dentures_Upper Dentures_Lower Helmet Ring Boot StinkFly Views

Materials: MI_Junk_<Set>, instances of M_Goods_Baked (G-98); cloth shows both sides. The mine's second slot "Lamp" wears M_Junk_Lamp: emissive red x Glow.
Every line of the log that counts starts with "VV [G165]"; the last one says PASS or FAIL.
"""
import sys

import unreal

DEST, UI = "/Game/Art/Fishing/Junk", "/Game/UI/Junk"
PARENT = "/Game/Art/Props/Goods/Materials/M_Goods_Baked"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC, SRC_UI = ROOT + "SourceArt/Art/Fishing/G165/", ROOT + "SourceArt/UI/Junk/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LODS = ((1.0, 1.0), (0.45, 0.12), (0.15, 0.045))
# set: rim (linear), lift, both sides
SETS = {"Soap": ((0.30, 0.16, 0.20), 0.10, False), "Mine": ((0.06, 0.05, 0.05), 0.02, False), "Undies": ((0.0, 0.0, 0.0), 0.02, True), "Sock": ((0.0, 0.0, 0.0), 0.02, True),
        "Dentures": ((0.30, 0.16, 0.16), 0.08, False), "Helmet": ((0.30, 0.17, 0.06), 0.06, False), "Ring": ((0.18, 0.14, 0.12), 0.05, False), "Boot": ((0.20, 0.14, 0.04), 0.05, False), "StinkFly": ((0.05, 0.12, 0.08), 0.06, False)}
# mesh: its set
MESHES = {"Soap": "Soap", "Mine": "Mine", "Undies": "Undies", "UndiesFace": "Undies", "Sock": "Sock", "Dentures_Upper": "Dentures", "Dentures_Lower": "Dentures", "Helmet": "Helmet", "Ring": "Ring", "Boot": "Boot", "StinkFly": "StinkFly"}
VIEWS = ("T_View_Helmet", "T_View_Undies")
BAD = []


def log(m):
    unreal.log_warning("VV [G165] " + m)


def need(ok, what):
    if not ok:
        BAD.append(what)
        unreal.log_error("VV [G165] MISSING " + what)
    return ok


def task(filename, dest, name, options=None):
    if not need(unreal.Paths.file_exists(filename), filename):
        return None
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    need(a, dest + "/" + name)
    return a


def lamp():
    """Red glass; Glow 0 = off, about 25 = lit"""
    path = DEST + "/M_Junk_Lamp"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_Junk_Lamp", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    P = unreal.MaterialProperty

    def node(cls, x, y, **props):
        e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e
    base = node("Constant3Vector", -500, -200, constant=unreal.LinearColor(0.42, 0.012, 0.008, 1))
    rough, red = node("Constant", -500, 0, r=0.14), node("Constant3Vector", -500, 150, constant=unreal.LinearColor(1.0, 0.03, 0.012, 1))
    glow, mul = node("ScalarParameter", -500, 350, parameter_name="Glow", default_value=2.0), node("Multiply", -250, 200)
    ok = MEL.connect_material_expressions(red, "", mul, "A") and MEL.connect_material_expressions(glow, "", mul, "B")
    ok = ok and MEL.connect_material_property(base, "", P.MP_BASE_COLOR) and MEL.connect_material_property(rough, "", P.MP_ROUGHNESS) and MEL.connect_material_property(mul, "", P.MP_EMISSIVE_COLOR)
    need(ok, "links of M_Junk_Lamp")
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("M_Junk_Lamp scalars %s" % [str(n) for n in MEL.get_scalar_parameter_names(m)])


def texture(name, fresh):
    path = DEST + "/Textures/" + name
    if not fresh and EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    t = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
    if t and not name.endswith("_BC"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    if t:
        EAL.save_asset(path, only_if_is_dirty=False)
    return t


def material(k, fresh):
    rim, lift, both = SETS[k]
    tex = {p: texture("T_Junk_%s_%s" % (k, p), fresh) for p in ("BC", "N", "ORM")}
    name, path = "MI_Junk_" + k, DEST + "/MI_Junk_" + k
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(PARENT))
    o = mi.get_editor_property("base_property_overrides")
    o.set_editor_property("override_two_sided", both)
    o.set_editor_property("two_sided", both)
    mi.set_editor_property("base_property_overrides", o)
    for p, t in tex.items():
        if t:
            MEL.set_material_instance_texture_parameter_value(mi, p, t)
            need(MEL.get_material_instance_texture_parameter_value(mi, p) == t, "%s in %s" % (p, name))
    MEL.set_material_instance_vector_parameter_value(mi, "Rim", unreal.LinearColor(*rim, 1))
    MEL.set_material_instance_scalar_parameter_value(mi, "Lift", lift)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("%s two-sided %s" % (name, both))


def model(k):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    name = "SM_Junk_" + k
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(SRC + name + ".fbx", DEST, name, o)
    if not mesh:
        return
    for i, s in enumerate(mesh.static_materials):
        mat = unreal.load_asset(DEST + ("/M_Junk_Lamp" if "Lamp" in str(s.material_slot_name) else "/MI_Junk_" + MESHES[k]))
        need(mat, "material of %s slot %d" % (name, i))
        mesh.set_material(i, mat)
    if k != "StinkFly":                                                                            # the fly has 142 triangles
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in LODS]
        sm.set_lods(mesh, opt)
    sm.remove_collisions(mesh)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    log("%s %s..%s tris %s slots %s" % (name, [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
                                       [(str(s.material_slot_name), s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))
    need(len(mesh.static_materials) == (2 if k == "Mine" else 1), "slots of " + name)


def view(name):
    t = task(SRC_UI + name + ".png", UI, name)
    if t:
        for p, v in (("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI), ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS), ("never_stream", True), ("srgb", True),
                     ("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)):          # TC_EDITOR_ICON is what the editor calls UserInterface2D
            t.set_editor_property(p, v)
        EAL.save_asset(UI + "/" + name, only_if_is_dirty=False)
        log("%s %d x %d" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


if __name__ == "__main__":
    only_mats = "mats" in sys.argv
    want = [a for a in sys.argv[1:] if a in MESHES or a == "Views"] or list(MESHES) + ["Views"]
    need(EAL.does_asset_exist(PARENT), PARENT)
    lamp()
    for k_ in dict.fromkeys(MESHES[k] for k in want if k in MESHES):
        material(k_, fresh=not only_mats)
    if not only_mats:
        for k_ in want:
            if k_ == "Views":
                for v_ in VIEWS:
                    view(v_)
            else:
                model(k_)
    log("RESULT %s %s" % ("FAIL" if BAD else "PASS", BAD))
