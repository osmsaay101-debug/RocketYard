"""
G-41: imports the tunnel rat of the mine into /Game/Art/MineCreatures.

  SK_MineRat (3 LODs) with its skeleton, Anim_MineRat_Idle / _Run / _Attack / _Hit / _Death, T_MineRat_BC / _N / _ORM, M_MineRat

The files come from Tools/Blender/build_mine_rat_g41.py (Tools/Blender/Work/g41, not committed).
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_mine_rat_g41.py" -AllowCommandletRendering
"""
import os

import unreal

DEST = "/Game/Art/MineCreatures"
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Tools/Blender/Work/g41/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LOOPS = {"Idle": 2.667, "Run": 0.6, "Attack": 0.7, "Hit": 0.367, "Death": 1.1}


def log(m):
    unreal.log_warning("VV [G41 rat] " + m)


def task(filename, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = SRC + filename, DEST, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(DEST + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def save(name):
    if not EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False):
        log("NOT SAVED %s" % name)


def textures():
    out = {}
    for s in ("BC", "N", "ORM"):
        n = "T_MineRat_" + s
        t = task(n + ".png", n)
        if s != "BC":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP if s == "N" else unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
        save(n)
        out[s] = t
    return out


def material(tex):
    path = DEST + "/M_MineRat"
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = TOOLS.create_asset("M_MineRat", DEST, unreal.Material, unreal.MaterialFactoryNew())
    # without this saved flag the game draws the skinned mesh grey
    m.set_editor_property("used_with_skeletal_mesh", True)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n
    T, P = unreal.MaterialSamplerType, unreal.MaterialProperty
    bc = node("TextureSampleParameter2D", -700, -300, parameter_name="BC", texture=tex["BC"], sampler_type=T.SAMPLERTYPE_COLOR)
    nm = node("TextureSampleParameter2D", -700, 0, parameter_name="N", texture=tex["N"], sampler_type=T.SAMPLERTYPE_NORMAL)
    orm = node("TextureSampleParameter2D", -700, 300, parameter_name="ORM", texture=tex["ORM"], sampler_type=T.SAMPLERTYPE_MASKS)
    tint = node("VectorParameter", -700, -550, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    glow = node("ScalarParameter", -700, 550, parameter_name="EyeGlow", default_value=0.12)
    body, shine, light = node("Multiply", -350, -350), node("Multiply", -350, 450), node("Multiply", -150, 250)
    ok = [MEL.connect_material_expressions(bc, "RGB", body, "A"), MEL.connect_material_expressions(tint, "", body, "B"), MEL.connect_material_property(body, "", P.MP_BASE_COLOR),
          MEL.connect_material_property(nm, "RGB", P.MP_NORMAL), MEL.connect_material_property(orm, "R", P.MP_AMBIENT_OCCLUSION), MEL.connect_material_property(orm, "G", P.MP_ROUGHNESS),
          MEL.connect_material_expressions(orm, "B", shine, "A"), MEL.connect_material_expressions(glow, "", shine, "B"),
          MEL.connect_material_expressions(bc, "RGB", light, "A"), MEL.connect_material_expressions(shine, "", light, "B"), MEL.connect_material_property(light, "", P.MP_EMISSIVE_COLOR)]
    MEL.recompile_material(m)
    save("M_MineRat")
    log("M_MineRat links ok %s, used with skeletal mesh %s" % (all(ok), m.get_editor_property("used_with_skeletal_mesh")))
    return m


def skeletal_mesh(mat):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_animations, o.import_as_skeletal = True, False, False, False, True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.create_physics_asset = False
    d = o.skeletal_mesh_import_data
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task("SK_MineRat.fbx", "SK_MineRat", o)
    unreal.load_module("SkeletalMeshEditor")
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
    for lod in (1, 2):
        got = sub.import_lod(mesh, lod, SRC + "SK_MineRat_LOD%d.fbx" % lod)
        if got != lod:
            log("LOD %d not imported (%s)" % (lod, got))
    mats = mesh.materials
    for i in range(len(mats)):
        m = mats[i]
        m.set_editor_property("material_interface", mat)
        mats[i] = m
    mesh.set_editor_property("materials", mats)
    save("SK_MineRat")
    sk = mesh.skeleton
    EAL.save_asset(sk.get_path_name().split(".")[0], only_if_is_dirty=False)
    b = mesh.get_bounds()
    lo, hi = b.origin - b.box_extent, b.origin + b.box_extent
    log("SK_MineRat x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, LODs %d, vertices %s, slots %s, skeleton %s" % (
        lo.x, hi.x, lo.y, hi.y, lo.z, hi.z, sub.get_lod_count(mesh), [sub.get_num_verts(mesh, i) for i in range(sub.get_lod_count(mesh))],
        [(str(m.material_slot_name), m.material_interface.get_name()) for m in mesh.materials], sk.get_path_name()))
    return mesh


def clips(skeleton):
    for n, want in LOOPS.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal, o.import_animations = False, False, False, False, True
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        o.skeleton = skeleton
        name = "Anim_MineRat_" + n
        a = task(name + ".fbx", name, o)
        a.set_editor_property("enable_root_motion", False)
        save(name)
        root = unreal.AnimationLibrary.get_bone_pose_for_frame(a, "root", 0, False)
        head = unreal.AnimationLibrary.get_bone_pose_for_frame(a, "Pelvis", 0, False)
        log("%s %.3f s (wanted %.3f), %d frames, root at %s turned %s scale %s, pelvis %s" % (
            name, a.get_play_length(), want, unreal.AnimationLibrary.get_num_frames(a), *[q.to_tuple() for q in (root.translation, root.rotation.rotator(), root.scale3d, head.translation)]))


if __name__ == "__main__":
    mesh = skeletal_mesh(material(textures()))
    clips(mesh.skeleton)
    log("in the folder: %s" % sorted(p.split(".")[-1] for p in EAL.list_assets(DEST) if "Rat" in p))
