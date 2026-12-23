"""
G-85: the sickle and the straps of the corn basket, from SourceArt (made by Tools/Blender/build_sickle_g85.py and build_basket_straps_g85.py), and the sickle's
picture for the hot bar.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_sickle_g85.py [sickle] [straps] [icon] [check]"      (nothing = all)

  /Game/Art/Tools/Sickle/  SM_Tool_Sickle, MI_Tool_Sickle on M_Dorm_Baked, T_Tool_Sickle_BC/_N/_ORM                 three models
  /Game/Art/Props/Goods/   SM_CornBasket_Straps, Materials/MI_CornBasket_Straps, Textures/T_CornBasket_Straps_BC/_N/_ORM      two models
No collision, no Nanite. Everything is written over, never deleted, because the game's classes hold these assets. "check" measures the finished meshes.
"""
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
UI = "/Game/UI/Theme/IronBrass"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
TC, TG = unreal.TextureCompressionSettings, unreal.TextureGroup
# name: folder of the files, folder in the game, below it the folders of the pictures and of the material, sizes on the screen where the models change
SETS = {"SM_Tool_Sickle": ("SourceArt/Art/Tools/Sickle/", "/Game/Art/Tools/Sickle", "", "", (1.0, 0.16, 0.05)),
        "SM_CornBasket_Straps": ("SourceArt/Art/Props/Goods/", "/Game/Art/Props/Goods", "/Textures", "/Materials", (1.0, 0.16))}


def log(m):
    unreal.log_warning("VV [G85] " + m)


def bring(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    assert a, name
    return a


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def model(n):
    src, dest, sub, msub, screens = SETS[n]
    src, short = ROOT + src, n[3:]
    mi_dir, mi_name = dest + msub, "MI_" + short
    mi = unreal.load_asset(mi_dir + "/" + mi_name) if EAL.does_asset_exist(mi_dir + "/" + mi_name) else \
        TOOLS.create_asset(mi_name, mi_dir, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
    for k, srgb, how, group in (("BC", True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD), ("N", False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP), ("ORM", False, TC.TC_MASKS, TG.TEXTUREGROUP_WORLD)):
        t = bring(src + "Textures/T_%s_%s.png" % (short, k), dest + sub, "T_%s_%s" % (short, k))
        t.set_editor_property("srgb", srgb)
        t.set_editor_property("compression_settings", how)
        t.set_editor_property("lod_group", group)
        EAL.save_asset(t.get_path_name(), only_if_is_dirty=False)
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_asset(mi_dir + "/" + mi_name, only_if_is_dirty=False)

    sm = editor()
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = bring(src + n + ".fbx", dest, n, o)
    mesh.set_material(0, mi)
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screens[0])]
    sm.set_lods(mesh, opt)
    for i in range(1, len(screens)):
        if sm.import_lod(mesh, i, src + "%s_LOD%d.fbx" % (n, i)) != i:
            log("%s: LOD%d did not import" % (n, i))
    sm.set_lod_screen_sizes(mesh, list(screens))
    sm.remove_collisions(mesh)
    nan = sm.get_nanite_settings(mesh)
    if nan.enabled:
        nan.enabled = False
        sm.set_nanite_settings(mesh, nan)
    EAL.save_asset(dest + "/" + n, only_if_is_dirty=False)
    check(n)


def check(n):
    """Sizes as the game sees them"""
    dest = SETS[n][1]
    if not EAL.does_asset_exist(dest + "/" + n):
        return log(n + " is missing")
    sm, mesh = editor(), unreal.load_asset(dest + "/" + n)
    b, lods = mesh.get_bounding_box(), range(editor().get_lod_count(mesh))
    log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s sections %s screens %s collision %d nanite %s %s" % (
        n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in lods], [mesh.get_num_sections(i) for i in lods], [round(s, 4) for s in sm.get_lod_screen_sizes(mesh)],
        sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh), sm.get_nanite_settings(mesh).enabled, [m.material_interface.get_name() for m in mesh.static_materials]))


def icon():
    n = "T_Icon_IB_Sickle"
    t, like = bring(ROOT + "SourceArt/UI/Theme/IronBrass/%s.png" % n, UI, n), unreal.load_asset(UI + "/T_Icon_IB_ChainSaw")
    for k in ("compression_settings", "lod_group", "mip_gen_settings", "srgb", "address_x", "address_y", "filter", "never_stream"):       # as its neighbours
        t.set_editor_property(k, like.get_editor_property(k))
    EAL.save_asset(UI + "/" + n, only_if_is_dirty=False)
    log("%s %dx%d, %s %s" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("compression_settings"), t.get_editor_property("lod_group")))


if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if a in ("sickle", "straps", "icon", "check")] or ["sickle", "straps", "icon", "check"]
    for w in want:
        if w == "icon":
            icon()
        elif w == "check":
            for n in SETS:
                check(n)
        else:
            model({"sickle": "SM_Tool_Sickle", "straps": "SM_CornBasket_Straps"}[w])
