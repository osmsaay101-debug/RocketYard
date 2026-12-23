"""
G-81: the thief mole of the corn field: textures, M_FarmMole with MI_FarmMoleHill, and six meshes with their far versions
in /Game/Art/MapOverhaul/Farm/Mole. The files come from Tools/Blender/build_farm_mole_g81.py (Tools/Blender/Work/g81, not committed).
No map is opened or saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_farm_mole_g81.py [tex] [mat] [mesh]" -AllowCommandletRendering
"""
import sys

import unreal

D = "/Game/Art/MapOverhaul/Farm/Mole"
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Tools/Blender/Work/g81/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SETS = ("FarmMole", "FarmMoleHill")
# screen sizes from which each version is drawn
MESHES = {"Body": ("FarmMole", [1.0, 0.16, 0.05]), "Head": ("FarmMole", [1.0, 0.13, 0.04]), "Nose": ("FarmMole", [1.0, 0.035, 0.01]), "Arm": ("FarmMole", [1.0, 0.13, 0.04]),
          "Hill": ("FarmMoleHill", [1.0, 0.16, 0.05]), "Trail": ("FarmMoleHill", [1.0, 0.10, 0.035])}


def log(m):
    unreal.log_warning("VV [G81] " + m)


def task(filename, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = SRC + filename, D, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(D + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def save(name):
    if not EAL.save_asset(D + "/" + name, only_if_is_dirty=False):
        log("NOT SAVED %s" % name)


def do_tex():
    for k in SETS:
        for s in ("BC", "N", "ORM"):
            n = "T_%s_%s" % (k, s)
            t = task(n + ".png", n)
            if s != "BC":
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS)
                t.set_editor_property("srgb", False)
            if k == "FarmMoleHill":
                t.set_editor_property("max_texture_size", 512)
            save(n)


def do_mat():
    path = D + "/M_FarmMole"
    if EAL.does_asset_exist(path):
        return                                                            # emptying a loaded material crashes the commandlet; delete the asset to rebuild it
    m = TOOLS.create_asset("M_FarmMole", D, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_instanced_static_meshes", True)      # the trail of heaps
    ok = []
    for y, (s, kind) in enumerate((("BC", "COLOR"), ("N", "NORMAL"), ("ORM", "MASKS"))):
        n = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, y * 300)
        n.set_editor_property("parameter_name", s)
        n.set_editor_property("texture", unreal.load_asset(D + "/T_FarmMole_" + s))
        n.set_editor_property("sampler_type", getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
        for pin, to in {"BC": (("RGB", "BASE_COLOR"),), "N": (("RGB", "NORMAL"),), "ORM": (("R", "AMBIENT_OCCLUSION"), ("G", "ROUGHNESS"))}[s]:
            ok.append(MEL.connect_material_property(n, pin, getattr(unreal.MaterialProperty, "MP_" + to)))
    MEL.recompile_material(m)
    save("M_FarmMole")
    p = D + "/MI_FarmMoleHill"
    mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset("MI_FarmMoleHill", D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, m)
    for s in ("BC", "N", "ORM"):
        ok.append(MEL.set_material_instance_texture_parameter_value(mi, s, unreal.load_asset(D + "/T_FarmMoleHill_" + s)))
    MEL.update_material_instance(mi)
    save("MI_FarmMoleHill")
    log("material links %s" % ok)


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for k, (mat, screens) in MESHES.items():
        n = "SM_FarmMole_" + k
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.remove_degenerates = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(D + "/" + n):
            sm.remove_lods(unreal.load_asset(D + "/" + n))
        mesh = task(n + ".fbx", n, o)
        for i in range(1, len(screens)):
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("LOD %d of %s FAILED" % (i, n))
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, unreal.load_asset(D + "/" + {"FarmMole": "M_FarmMole", "FarmMoleHill": "MI_FarmMoleHill"}[mat]))
        for i in range(len(screens)):
            b = sm.get_lod_build_settings(mesh, i)
            for q in ("generate_lightmap_u_vs", "recompute_normals", "remove_degenerates"):
                b.set_editor_property(q, False)
            sm.set_lod_build_settings(mesh, i, b)
        sm.set_lod_screen_sizes(mesh, screens)
        sm.remove_collisions(mesh)
        save(n)
        b = mesh.get_bounding_box()
        log("%s %s %s tris %s screens %s slots %s" % (n, [round(q, 1) for q in b.min.to_tuple()], [round(q, 1) for q in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())],
            [round(q, 3) for q in sm.get_lod_screen_sizes(mesh)], [s.material_interface.get_name() for s in mesh.static_materials]))


if __name__ == "__main__":
    want = sys.argv[1:] or ["tex", "mat", "mesh"]
    for w, f in (("tex", do_tex), ("mat", do_mat), ("mesh", do_mesh)):
        if w in want:
            f()
