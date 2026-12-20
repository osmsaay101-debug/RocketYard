"""
G-41: imports the stone crab and the cave bat of the mine into /Game/Art/MineCreatures.

  textures  T_Mine<Name>_BC / _N / _ORE (R occlusion, G roughness, B eye glint)
  material  M_Mine<Name> (used with skeletal meshes: switched on and saved, otherwise the game draws the mesh grey)
  mesh      SK_Mine<Name> with two cheaper versions, its skeleton, the clips Anim_Mine<Name>_<Clip>
  shot      one picture of both in Unreal (Tools/Blender/Work/g41/ue_crabbat.png), nothing is saved

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_mine_crabbat_g41.py crab bat shot"
The files come from Tools/Blender/build_mine_crabbat_g41.py.
"""
import os
import sys

import unreal

DEST = "/Game/Art/MineCreatures"
SRC = unreal.SystemLibrary.get_project_directory() + "Tools/Blender/Work/g41/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
CLIPS = {"MineCrab": ("Sleep", "Wake", "Walk", "Attack", "Hit", "Death"), "MineBat": ("Sleep", "Fly", "Attack", "Hit", "Death")}


def log(m):
    unreal.log_warning("VV [G41] " + m)


def task(filename, name, options=None):
    if not os.path.exists(filename):
        log("NO FILE %s" % filename)
        return None
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, DEST, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(DEST + "/" + name)
    if not a:
        log("FAILED %s, got %s" % (name, list(t.imported_object_paths)))
    return a


def save(a):
    path = a.get_path_name().split(".")[0]
    if not EAL.save_asset(path, only_if_is_dirty=False):
        log("NOT SAVED %s" % path)


def material(name):
    tex = {}
    for s in ("BC", "N", "ORE"):
        t = task(SRC + "T_%s_%s.png" % (name, s), "T_%s_%s" % (name, s))
        if s != "BC":
            kind = unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS
            t.set_editor_property("compression_settings", kind)
            t.set_editor_property("srgb", False)
        save(t)
        tex[s] = t
    path = DEST + "/M_" + name
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_" + name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def sample(s, y, kind):
        return node("TextureSampleParameter2D", -700, y, parameter_name=s, texture=tex[s], sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
    P = unreal.MaterialProperty
    bc, n, ore = sample("BC", -300, "COLOR"), sample("N", 0, "NORMAL"), sample("ORE", 300, "MASKS")
    glint = node("ScalarParameter", -700, 600, parameter_name="EyeGlint", default_value=0.6)
    a, b = node("Multiply", -400, 450), node("Multiply", -200, 450)
    spec = node("Constant", -300, 100, r=0.35)
    ok = [MEL.connect_material_property(bc, "RGB", P.MP_BASE_COLOR), MEL.connect_material_property(n, "RGB", P.MP_NORMAL),
          MEL.connect_material_property(ore, "R", P.MP_AMBIENT_OCCLUSION), MEL.connect_material_property(ore, "G", P.MP_ROUGHNESS),
          MEL.connect_material_property(spec, "", P.MP_SPECULAR), MEL.connect_material_expressions(ore, "B", a, "A"),
          MEL.connect_material_expressions(glint, "", a, "B"), MEL.connect_material_expressions(a, "", b, "A"),
          MEL.connect_material_expressions(bc, "RGB", b, "B"), MEL.connect_material_property(b, "", P.MP_EMISSIVE_COLOR)]
    m.set_editor_property("two_sided", name == "MineBat")                     # the wing skin is one sheet
    MEL.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    m.set_editor_property("used_with_skeletal_mesh", True)
    MEL.recompile_material(m)
    save(m)
    log("M_%s links %s, skeletal %s, two sided %s" % (name, all(ok), m.get_editor_property("used_with_skeletal_mesh"), m.get_editor_property("two_sided")))
    return m


def creature(name):
    mat = material(name)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_animations = True, False, False, False
    o.import_as_skeletal, o.create_physics_asset = True, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.skeletal_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(SRC + "SK_%s.fbx" % name, "SK_" + name, o)
    if not mesh:
        return
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
    for i in (1, 2):
        got = sub.import_lod(mesh, i, SRC + "SK_%s_LOD%d.fbx" % (name, i))
        if got != i:
            log("version %d of %s not imported (%s)" % (i, name, got))
    mesh.set_editor_property("materials", [unreal.SkeletalMaterial(material_interface=mat, material_slot_name="M_" + name)])
    sk = mesh.skeleton
    save(mesh)
    save(sk)
    b = mesh.get_bounds()
    log("SK_%s centre (%.1f %.1f %.1f) half size (%.1f %.1f %.1f), %s, versions %d, points %s, slots %s" % (
        name, b.origin.x, b.origin.y, b.origin.z, b.box_extent.x, b.box_extent.y, b.box_extent.z, sk.get_name(), sub.get_lod_count(mesh),
        [sub.get_num_verts(mesh, i) for i in range(sub.get_lod_count(mesh))], [x.material_interface.get_name() for x in mesh.materials]))
    for c in CLIPS[name]:
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal, o.import_animations = False, False, False, False, True
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        o.skeleton = sk
        n = "Anim_%s_%s" % (name, c)
        a = task(SRC + n + ".fbx", n, o)
        if not a:
            continue
        a.set_editor_property("enable_root_motion", False)
        save(a)
        lib = unreal.AnimationLibrary
        r = lib.get_bone_pose_for_time(a, "root", 0.0, False)
        log("%s %.3f s, %d tracks, root at %s turned %s scale %s" % (n, a.get_play_length(), len(lib.get_animation_track_names(a)), tuple(round(v, 2) for v in r.translation.to_tuple()),
                                                                     tuple(round(v, 1) for v in (r.rotation.rotator().pitch, r.rotation.rotator().yaw, r.rotation.rotator().roll)), tuple(round(v, 3) for v in r.scale3d.to_tuple())))


def shot():
    """Both creatures in an empty level, lit like by a lantern"""
    unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Entry")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    act = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    fl = act.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    fl.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    fl.static_mesh_component.set_static_mesh(plane)
    fl.set_actor_scale3d(unreal.Vector(30, 30, 1))
    rock = unreal.load_asset("/Game/Art/Cave/Materials/M_Cave_PBRRock")
    if rock:
        fl.static_mesh_component.set_material(0, rock)
    for mesh, clip, t, x, y, z, yaw in (("MineCrab", "Walk", 0.1, 0, -75, 0, 215), ("MineCrab", "Sleep", 0.0, -60, 60, 0, 150), ("MineBat", "Fly", 0.10, -70, 5, 92, 200)):
        a = act.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw))
        c = a.skeletal_mesh_component
        c.set_skinned_asset_and_update(unreal.load_asset(DEST + "/SK_" + mesh))
        c.set_update_animation_in_editor(True)
        c.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        d = c.get_editor_property("animation_data")
        d.set_editor_property("anim_to_play", unreal.load_asset(DEST + "/Anim_%s_%s" % (mesh, clip)))
        d.set_editor_property("saved_position", t)
        d.set_editor_property("saved_playing", False)
        c.set_editor_property("animation_data", d)
        c.set_position(t, False)
    for x, y, z, e, col in ((-190, -60, 130, 9000, (1.0, 0.72, 0.42)), (-150, 160, 160, 4500, (0.9, 0.92, 1.0)), (170, 0, 170, 4000, (0.7, 0.8, 1.0))):
        li = act.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, z))
        k = li.point_light_component
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        k.set_editor_property("intensity_units", unreal.LightUnits.UNITLESS)
        k.set_intensity(e)
        k.set_light_color(unreal.LinearColor(*col))
    cap = act.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(-235, 0, 105))
    cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(-235, 0, 105), unreal.Vector(0, 0, 42)), False)
    c = cap.capture_component2d
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1400, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.set_editor_property("texture_target", rt)
    c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    c.set_editor_property("fov_angle", 62.0)
    c.set_editor_property("capture_every_frame", False)
    s = c.get_editor_property("post_process_settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", 10.0)
    c.set_editor_property("post_process_settings", s)
    c.set_editor_property("always_persist_rendering_state", True)
    for _ in range(3):
        for _ in range(8):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
    unreal.RenderingLibrary.export_render_target(world, rt, SRC, "ue_crabbat.png")
    log("picture %s" % os.path.exists(SRC + "ue_crabbat.png"))


if __name__ == "__main__":
    for step in [a for a in sys.argv if a in ("crab", "bat", "shot")]:
        {"crab": lambda: creature("MineCrab"), "bat": lambda: creature("MineBat"), "shot": shot}[step]()
