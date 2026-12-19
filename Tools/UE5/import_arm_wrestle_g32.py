"""
G-32: imports the arm wrestling set.

  props   SM_ArmW_* (cable drum table, stool, elbow pad, peg, bet) with the baked material of the dorm island
  arms    SK_ArmW_Clasp / _Open / _Grip, the sitting clip and M_ArmW_Skin

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_arm_wrestle_g32.py props arms"
"""
import os
import sys

import unreal

PROPS, RIG = "/Game/Art/Props/ArmWrestle", "/Game/Art/Characters/Rigged"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/"
PSRC = SRC + "Props/ArmWrestle/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
PARENT = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
# mesh: (texture set, collision, cheaper far versions)
MESHES = {
    "SM_ArmW_SpoolTable": ("SpoolTable", "drum", True),
    "SM_ArmW_Stool": ("Stool", "hull", True),
    "SM_ArmW_ElbowPad": ("ElbowPad", None, True),
    "SM_ArmW_Peg": ("Peg", None, True),
    "SM_ArmW_Stake": ("Stake", None, True),
}
EXTRA = ("Stool_Orange", "ElbowPad_Orange")  # side B: only the colour texture is its own


def log(m):
    unreal.log_warning("VV [G32] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def texture(name):
    for d in (PSRC + "Textures/", PSRC):
        if os.path.exists(d + name + ".png"):
            t = task(d + name + ".png", PROPS + "/Textures", name)
            if not name.endswith("_BC"):
                kind = "TC_NORMALMAP" if name.endswith("_N") else "TC_MASKS"
                t.set_editor_property("compression_settings", getattr(unreal.TextureCompressionSettings, kind))
                t.set_editor_property("srgb", False)
            EAL.save_asset(PROPS + "/Textures/" + name, only_if_is_dirty=False)
            return t
    log("no texture file %s" % name)


def instance(which):
    name = "MI_ArmW_" + which
    path = PROPS + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(
        name, PROPS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(PARENT))
    for s in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, s, texture("T_ArmW_%s_%s" % (which if s == "BC" else which.replace("_Orange", ""), s)))
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def do_props():
    mats = {w: instance(w) for w in sorted({m[0] for m in MESHES.values()} | set(EXTRA))}
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (texs, col, lods) in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(PSRC + n + ".fbx", PROPS, n, o)
        if not mesh:
            continue
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mats[texs])
        if lods:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in ((1.0, 1.0), (0.45, 0.22), (0.15, 0.07))]
            sm.set_lods(mesh, opt)
        sm.remove_collisions(mesh)
        if col == "drum":
            # one hull would be solid where the seated player's feet are: the farthest version's own triangles (about 1700)
            mesh.set_editor_property("lod_for_collision", 2)
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        elif col:
            sm.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.NDOP26)
        EAL.save_asset(PROPS + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, %d verts, %d lods, slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, sm.get_number_verts(mesh, 0), sm.get_lod_count(mesh),
            [(str(m.material_slot_name), m.material_interface.get_name()) for m in mesh.static_materials]))


def skin_material():
    """The character's own material with a colour that only multiplies bare skin (vertex colour red)"""
    path = RIG + "/M_ArmW_Skin"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = EAL.duplicate_asset(RIG + "/M_SK_Prisoner_V3", path)
    bc = unreal.MaterialProperty.MP_BASE_COLOR
    src = MEL.get_material_property_input_node(m, bc)
    pin = MEL.get_material_property_input_node_output_name(m, bc)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n
    tint = node("VectorParameter", -500, -500, parameter_name="SkinTint", default_value=unreal.LinearColor(1, 1, 1, 1))
    mask = node("VertexColor", -500, -300)
    lerp = node("LinearInterpolate", -250, -450, const_a=1.0)
    mul = node("Multiply", -100, -300)
    ok = [MEL.connect_material_expressions(tint, "", lerp, "B"), MEL.connect_material_expressions(mask, "R", lerp, "Alpha"),
          MEL.connect_material_expressions(src, pin, mul, "A"), MEL.connect_material_expressions(lerp, "", mul, "B"),
          MEL.connect_material_property(mul, "", bc)]
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("M_ArmW_Skin from %s.%s, links %s" % (src.get_name(), pin, ok))
    return m


def do_arms():
    skin = skin_material()
    skeleton = None
    for n in ("SK_ArmW_Clasp", "SK_ArmW_Open", "SK_ArmW_Grip"):
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_animations = True, False, False, False
        o.import_as_skeletal = True
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
        o.create_physics_asset = False
        o.skeletal_mesh_import_data.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        o.skeletal_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(SRC + "Characters/Rigged/%s.fbx" % n, RIG, n, o)
        if not mesh:
            continue
        mats = mesh.materials
        for m in mats:
            m.set_editor_property("material_interface", skin)
        mesh.set_editor_property("materials", mats)
        EAL.save_asset(RIG + "/" + n, only_if_is_dirty=False)
        sk = mesh.skeleton
        EAL.save_asset(sk.get_path_name().split(".")[0], only_if_is_dirty=False)
        b = mesh.get_bounds()
        log("%s centre %s extent %s skeleton %s" % (n, b.origin, b.box_extent, sk.get_name()))
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = False, False, False, False
    o.import_animations = True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    o.skeleton = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean_Skeleton")
    n = "Anim_Prisoner_V3_Sit_ArmWrestle"
    a = task(SRC + "Characters/Rigged/%s.fbx" % n, RIG, n, o)
    a.set_editor_property("enable_root_motion", False)
    EAL.save_asset(RIG + "/" + n, only_if_is_dirty=False)
    log("%s %.2f s" % (n, a.get_play_length()))


if __name__ == "__main__":
    for step in [a for a in sys.argv if a in ("props", "arms")]:
        {"props": do_props, "arms": do_arms}[step]()
