"""
G-87: the throw net in its states with the coil of rope that stays in the fist, and G-86: the extra hook of the rod, from SourceArt (made by
Tools/Blender/build_net_g87.py and build_rod_dropper_g86.py), and the net's picture for the hot bar.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_net_g87.py [net] [dropper] [icon] [check]"      (nothing = all)

  /Game/Art/Tools/Net/     SM_Tool_Net, SM_Tool_NetRope, SM_Net_Open, SM_Net_Full, MI_Tool_Net on M_Dorm_Baked (all solid parts), M_Net_Mesh (the netting),
                           T_Tool_Net_BC/_N/_ORM, T_Net_Mesh_BC/_N
  /Game/Art/Tools/Levels/  SM_Rod_Dropper, Materials/MI_Rod_Dropper, Textures/T_Rod_Dropper_BC/_N/_ORM
Three models each, no collision, no Nanite. Everything is written over, never deleted, because the game's classes hold these assets; M_Net_Mesh is only built
when it is missing. "check" measures the finished meshes.
"""
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
UI = "/Game/UI/Theme/IronBrass"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
TC, TG, KIND = unreal.TextureCompressionSettings, unreal.TextureGroup, unreal.MaterialSamplerType
CLIP = 0.33                                                                                                 # as CLIP in build_net_g87.py
NETTING = "M_Net_Mesh"
# folder of the files, folder in the game, below it the folders of the pictures and of the material, name of the baked set,
# meshes: sizes on the screen where the models change (by the size of each mesh: hook at 2 and 7 m, open net at about 20 and 70 m)
SETS = {"net": ("SourceArt/Art/Tools/Net/", "/Game/Art/Tools/Net", "", "", "Tool_Net",
                {"SM_Tool_Net": (1.0, 0.16, 0.05), "SM_Tool_NetRope": (1.0, 0.16, 0.05), "SM_Net_Open": (1.0, 0.25, 0.08), "SM_Net_Full": (1.0, 0.16, 0.05)}),
        "dropper": ("SourceArt/Art/Tools/Levels/", "/Game/Art/Tools/Levels", "/Textures", "/Materials", "Rod_Dropper", {"SM_Rod_Dropper": (1.0, 0.04, 0.012)})}


def log(m):
    unreal.log_warning("VV [G87] " + m)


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


def picture(filename, dest, name, srgb, how, group, alpha=False):
    t = bring(filename, dest, name)
    t.set_editor_property("srgb", srgb)
    t.set_editor_property("compression_settings", how)
    t.set_editor_property("lod_group", group)
    if alpha:                                                                                               # thin cords must not vanish in the small mips
        t.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        t.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, CLIP))
    EAL.save_asset(t.get_path_name(), only_if_is_dirty=False)
    log("%s %dx%d" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y()))
    return t


def baked(src, dest, sub, msub, short):
    """The solid parts: an instance of the dorm island's baked material"""
    mi_dir, mi_name = dest + msub, "MI_" + short
    mi = unreal.load_asset(mi_dir + "/" + mi_name) if EAL.does_asset_exist(mi_dir + "/" + mi_name) else \
        TOOLS.create_asset(mi_name, mi_dir, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
    for k, srgb, how, group in (("BC", True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD), ("N", False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP), ("ORM", False, TC.TC_MASKS, TG.TEXTUREGROUP_WORLD)):
        t = picture(ROOT + src + "Textures/T_%s_%s.png" % (short, k), dest + sub, "T_%s_%s" % (short, k), srgb, how, group)
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_asset(mi_dir + "/" + mi_name, only_if_is_dirty=False)
    return mi


def netting(src, dest):
    """Knotted cords, holes cut out, seen from both sides; the vertex colour shades the folds and the wet hem"""
    bc = picture(ROOT + src + "Textures/T_Net_Mesh_BC.png", dest, "T_Net_Mesh_BC", True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD, True)
    n = picture(ROOT + src + "Textures/T_Net_Mesh_N.png", dest, "T_Net_Mesh_N", False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP)
    path = dest + "/" + NETTING
    if EAL.does_asset_exist(path):                                                                          # held by the game's classes; to build it anew, delete its .uasset first
        log(NETTING + " stands already")
        return unreal.load_asset(path)
    m = TOOLS.create_asset(NETTING, dest, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in (("blend_mode", unreal.BlendMode.BLEND_MASKED), ("two_sided", True), ("opacity_mask_clip_value", CLIP)):
        m.set_editor_property(k, v)

    def node(cls, x, y, **props):
        e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def out(e, pin, prop):
        assert MEL.connect_material_property(e, pin, getattr(unreal.MaterialProperty, "MP_" + prop)), prop
    colour = node("TextureSampleParameter2D", -800, -300, parameter_name="BC", texture=bc, sampler_type=KIND.SAMPLERTYPE_COLOR)
    shade, times = node("VertexColor", -800, 0), node("Multiply", -400, -200)
    assert MEL.connect_material_expressions(colour, "RGB", times, "A") and MEL.connect_material_expressions(shade, "", times, "B")
    out(times, "", "BASE_COLOR")
    out(colour, "A", "OPACITY_MASK")
    out(node("TextureSampleParameter2D", -800, 200, parameter_name="N", texture=n, sampler_type=KIND.SAMPLERTYPE_NORMAL), "RGB", "NORMAL")
    out(node("ScalarParameter", -400, 100, parameter_name="Roughness", default_value=0.85), "", "ROUGHNESS")
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    log("%s: %d pixel instructions, %d pictures" % (NETTING, s.num_pixel_shader_instructions, s.num_pixel_texture_samples))
    return m


def model(which):
    src, dest, sub, msub, short, meshes = SETS[which]
    solid = baked(src, dest, sub, msub, short)
    slots = {"MI_" + short: solid, "M_" + short: solid}                                                     # the names in the files
    if which == "net":
        slots[NETTING] = netting(src, dest)
    sm = editor()
    for n, screens in meshes.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        mesh = bring(ROOT + src + n + ".fbx", dest, n, o)
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, slots[str(s.material_slot_name)])
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screens[0])]
        sm.set_lods(mesh, opt)
        for i in range(1, len(screens)):
            if sm.import_lod(mesh, i, ROOT + src + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, list(screens))
        for lod, row in enumerate(used(sm, mesh)):                                                          # a masked shadow costs more than it shows
            for i, s in enumerate(row):
                if s == NETTING and (n == "SM_Tool_Net" or lod):                                            # the gathered net has its solid core for that
                    sm.enable_section_cast_shadow(mesh, False, lod, i)
        sm.remove_collisions(mesh)
        nan = sm.get_nanite_settings(mesh)
        if nan.enabled:
            nan.enabled = False
            sm.set_nanite_settings(mesh, nan)
        EAL.save_asset(dest + "/" + n, only_if_is_dirty=False)
        check(n, dest)


def used(sm, mesh):
    """Slot names of every section of every model"""
    names = [str(s.material_slot_name) for s in mesh.static_materials]
    return [[names[sm.get_lod_material_slot(mesh, lod, i)] for i in range(mesh.get_num_sections(lod))] for lod in range(sm.get_lod_count(mesh))]


def check(n, dest):
    """Sizes as the game sees them"""
    if not EAL.does_asset_exist(dest + "/" + n):
        return log(n + " is missing")
    sm, mesh = editor(), unreal.load_asset(dest + "/" + n)
    b, lods = mesh.get_bounding_box(), range(sm.get_lod_count(mesh))
    log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s slots %s screens %s collision %d nanite %s %s" % (
        n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in lods], used(sm, mesh), [round(s, 4) for s in sm.get_lod_screen_sizes(mesh)],
        sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh), sm.get_nanite_settings(mesh).enabled,
        [m.material_interface.get_name() if m.material_interface else "-" for m in mesh.static_materials]))


def icon():
    n = "T_Icon_IB_Net"
    t, like = bring(ROOT + "SourceArt/UI/Theme/IronBrass/%s.png" % n, UI, n), unreal.load_asset(UI + "/T_Icon_IB_ChainSaw")
    for k in ("compression_settings", "lod_group", "mip_gen_settings", "srgb", "address_x", "address_y", "filter", "never_stream"):       # as its neighbours
        t.set_editor_property(k, like.get_editor_property(k))
    EAL.save_asset(UI + "/" + n, only_if_is_dirty=False)
    log("%s %dx%d, %s %s" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("compression_settings"), t.get_editor_property("lod_group")))


if __name__ == "__main__":
    for w in [a for a in sys.argv[1:] if a in ("net", "dropper", "icon", "check")] or ["net", "dropper", "icon"]:
        if w == "icon":
            icon()
        elif w == "check":
            for s in SETS.values():
                for name in s[5]:
                    check(name, s[1])
        else:
            model(w)
