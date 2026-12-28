"""
G-238 / G-240: imports the belt bag (four levels), the smoke bomb, the alarm clock, the felt soles and the prison pass
(Tools/Blender/build_bag_shop_g238.py) and the bag's icon.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_bag_shop_g238.py [mats] [names]"      (mats = only the materials)
  names: Bag_L1 Bag_L2 Bag_L3 Bag_L4 SmokeBomb AlarmClock FeltSoles PassPaper Icon

/Game/Art/Tools/Bag/SM_Tool_Bag_L<n>, /Game/Art/Props/Shop/SM_Shop_<Name>; materials: instances of M_Goods_Baked (G-98). The front is +X, the origin
in the middle of the underside. The things of the shop have one box as their body, the bag has none (it is only shown).
Every line of the log that counts starts with "VV [G238]"; the last one says PASS or FAIL.
"""
import sys

import unreal

PARENT = "/Game/Art/Props/Goods/Materials/M_Goods_Baked"
ICON, ICON_LIKE = "/Game/UI/Theme/IronBrass/T_Icon_Bag", "/Game/UI/Theme/IronBrass/T_Icon_IB_CornBasket"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LODS = ((1.0, 1.0), (0.45, 0.12), (0.15, 0.045))
BAG = ("Art/Tools/Bag/", "/Game/Art/Tools/Bag", "Tool_")
SHOP = ("Art/Props/Shop/", "/Game/Art/Props/Shop", "Shop_")
# name: where, rim (linear), lift, a body to fall with
THINGS = {"Bag_L1": (BAG, (0.0, 0.0, 0.0), 0.02, False), "Bag_L2": (BAG, (0.02, 0.02, 0.015), 0.02, False), "Bag_L3": (BAG, (0.10, 0.06, 0.03), 0.03, False), "Bag_L4": (BAG, (0.12, 0.07, 0.03), 0.03, False),
          "SmokeBomb": (SHOP, (0.10, 0.10, 0.11), 0.03, True), "AlarmClock": (SHOP, (0.40, 0.20, 0.06), 0.07, True), "FeltSoles": (SHOP, (0.0, 0.0, 0.0), 0.03, True), "PassPaper": (SHOP, (0.03, 0.02, 0.02), 0.02, True)}
BAD = []


def log(m):
    unreal.log_warning("VV [G238] " + m)


def need(ok, what):
    if not ok:
        BAD.append(what)
        unreal.log_error("VV [G238] MISSING " + what)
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


def texture(src, dest, name, fresh):
    path = dest + "/Textures/" + name
    if not fresh and EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    t = task(ROOT + src + "Textures/" + name + ".png", dest + "/Textures", name)
    if t:
        if not name.endswith("_BC"):
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        EAL.save_asset(path, only_if_is_dirty=False)
    return t


def material(k, fresh):
    (src, dest, pre), rim, lift, _ = THINGS[k]
    name = "MI_" + pre + k
    path = dest + "/Materials/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, dest + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(PARENT))
    for p in ("BC", "N", "ORM"):
        t = texture(src, dest, "T_%s%s_%s" % (pre, k, p), fresh)
        if t:
            MEL.set_material_instance_texture_parameter_value(mi, p, t)
            need(MEL.get_material_instance_texture_parameter_value(mi, p) == t, "%s in %s" % (p, name))
    MEL.set_material_instance_vector_parameter_value(mi, "Rim", unreal.LinearColor(*rim, 1))
    MEL.set_material_instance_scalar_parameter_value(mi, "Lift", lift)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def model(k, mi):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    (src, dest, pre), _, _, body = THINGS[k]
    name = "SM_" + pre + k
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(ROOT + src + name + ".fbx", dest, name, o)
    if not mesh:
        return
    need(len(mesh.static_materials) == 1, "one slot in " + name)
    mesh.set_material(0, mi)
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in LODS]
    sm.set_lods(mesh, opt)
    sm.remove_collisions(mesh)
    if body:
        sm.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
        need(sm.get_simple_collision_count(mesh) == 1, "body of " + name)
    EAL.save_asset(dest + "/" + name, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    log("%s %s..%s size %s tris %s solids %d %s" % (name, [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], [round(v, 1) for v in (b.max - b.min).to_tuple()],
                                                    [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], sm.get_simple_collision_count(mesh), mesh.static_materials[0].material_interface.get_name()))


def icon():
    dest, name = ICON.rsplit("/", 1)
    t, like = task(ROOT + "UI/Theme/IronBrass/" + name + ".png", dest, name), unreal.load_asset(ICON_LIKE)
    if t:
        for p in ("lod_group", "mip_gen_settings", "never_stream", "srgb", "compression_settings", "filter"):      # as the basket's
            t.set_editor_property(p, like.get_editor_property(p))
        EAL.save_asset(ICON, only_if_is_dirty=False)
        log("%s %d x %d, the basket's %d x %d, %s" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y(), like.blueprint_get_size_x(), like.blueprint_get_size_y(), t.get_editor_property("compression_settings")))


if __name__ == "__main__":
    only_mats = "mats" in sys.argv
    want = [a for a in sys.argv[1:] if a in THINGS or a == "Icon"] or list(THINGS) + ["Icon"]
    need(EAL.does_asset_exist(PARENT), PARENT)
    for k_ in want:
        if k_ == "Icon":
            icon()
            continue
        m_ = material(k_, fresh=not only_mats)
        if not only_mats:
            model(k_, m_)
    log("RESULT %s %s" % ("FAIL" if BAD else "PASS", BAD))
