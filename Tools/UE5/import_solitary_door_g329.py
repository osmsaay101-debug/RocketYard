"""
G-329: the cell's sliding door (Tools/Blender/build_solitary_door_g329.py): SM_SolitaryDoor (the leaf, over the old one), SM_SolitaryDoorRail and
SM_SolitaryDoorWheel in /Game/Art/Props/Gameplay, in the paint of the cell block. Only the leaf has a collision, one box. The map is never saved.

  import     meshes, LODs, material, collision
  check      size, triangles, collision
  look out=<folder>    pictures of the real actor in Map_Island_Main: two cells, shut and open (with -AllowCommandletRendering)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_solitary_door_g329.py import check"
"""
import sys

import unreal

EAL = unreal.EditorAssetLibrary
ROOT = unreal.SystemLibrary.get_project_directory()
FOLDER, NAME = "/Game/Art/Props/Gameplay", "SM_SolitaryDoor"
PARTS = {NAME: 3, NAME + "Rail": 2, NAME + "Wheel": 2}                                 # and how many LODs each has
FILE = ROOT + "SourceArt/Art/Props/Gameplay/%s.fbx"
PAINT = "/Game/Art/DormIsland/Materials/MI_DormB_Steel"
SCREENS = {3: [1.0, 0.45, 0.16], 2: [1.0, 0.3]}
BOX = ((7.0, -52.0, 103.0), (14.0, 138.0, 204.0))                                  # middle and size
V = unreal.Vector


def say(m):
    unreal.log_warning("VV [G329] " + m)


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(NAME, LODS):
    sm = editor()
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.remove_degenerates = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    PATH = FOLDER + "/" + NAME
    old = unreal.load_asset(PATH) if EAL.does_asset_exist(PATH) else None
    if old:
        sm.remove_lods(old)
        old.set_editor_property("static_materials", [])
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = FILE % NAME, FOLDER, NAME, o
    t.replace_existing = t.automated = True
    t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])             # written over, never deleted: ASolitaryCell holds it
    mesh = unreal.load_asset(PATH)
    for i in range(1, LODS):
        if sm.import_lod(mesh, i, FILE % ("%s_LOD%d" % (NAME, i))) != i:
            say("LOD %d FAILED" % i)
    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, unreal.load_asset(PAINT))
    for i in range(LODS):
        b = sm.get_lod_build_settings(mesh, i)
        for k, v in (("use_full_precision_u_vs", True), ("generate_lightmap_u_vs", False), ("recompute_normals", False), ("remove_degenerates", False)):
            b.set_editor_property(k, v)
        sm.set_lod_build_settings(mesh, i, b)
    sm.set_lod_screen_sizes(mesh, SCREENS[LODS])
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", ns)
    sm.remove_collisions(mesh)
    e = unreal.KBoxElem()
    for k, v in (("center", V(*BOX[0])), ("x", BOX[1][0]), ("y", BOX[1][1]), ("z", BOX[1][2])):
        e.set_editor_property(k, v)
    agg = unreal.KAggregateGeom()
    agg.set_editor_property("box_elems", [e] if LODS == 3 else [])
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    EAL.save_loaded_asset(mesh, only_if_is_dirty=False)


def check():
    sm, m = editor(), unreal.load_asset(PATH)
    b, body = m.get_bounding_box(), m.get_editor_property("body_setup")
    say("min %s max %s" % ([round(q, 2) for q in b.min.to_tuple()], [round(q, 2) for q in b.max.to_tuple()]))
    say("tris %s sections %s screens %s" % ([m.get_num_triangles(i) for i in range(m.get_num_lods())], [m.get_num_sections(i) for i in range(m.get_num_lods())], [round(q, 3) for q in sm.get_lod_screen_sizes(m)]))
    say("slots %s" % [(str(s.material_slot_name), s.material_interface.get_name() if s.material_interface else None) for s in m.static_materials])
    say("collision %s boxes %s" % (body.get_editor_property("collision_trace_flag"), [(e.get_editor_property("center").to_tuple(), [e.get_editor_property(k) for k in "xyz"]) for e in body.get_editor_property("agg_geom").get_editor_property("box_elems")]))


def look(out):
    RL, M = unreal.RenderingLibrary, unreal.MathLibrary
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.IslandAtmosphereController):
            a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    csv = unreal.DataTableFunctionLibrary.export_data_table_to_csv_string(unreal.load_asset("/Game/Data/DT_DormLayout"))
    row = next(q for q in csv.splitlines() if q.startswith("Dorm,"))
    middle, turn = V(*[float(q.split("=")[1]) for q in row.split('"')[1].strip("()").split(",")]), float(row.replace('"', '').rsplit(",", 1)[1])
    house = unreal.Transform(middle, unreal.Rotator(roll=0, pitch=0, yaw=turn))    # as RYDormLayout::Dorm()
    place = lambda p: M.transform_location(house, p - V(12150, -17500, 445))
    at = V(12000, -16772, 446)                                                     # ASolitaryCell::DoorHinge: the game mode spawns it
    cell = sub.spawn_actor_from_class(unreal.SolitaryCell, place(at), unreal.Rotator(roll=0, pitch=0, yaw=turn))
    for c in cell.get_components_by_class(unreal.StaticMeshComponent):
        if c.get_name() == "DoorMesh":
            c.set_relative_location(V(0, 0, 0), False, False)
        c.set_visibility(c.get_name() in ("DoorMesh", "LockCase"))
    lamp = sub.spawn_actor_from_class(unreal.PointLight, V(12000, -16772, 700))
    lamp.point_light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    lamp.point_light_component.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lamp.point_light_component.set_editor_property("attenuation_radius", 900.0)
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1200, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    for name, eye, to, fov in (("corridor", (210, -30, 150), (0, -40, 112), 80), ("near", (105, -130, 135), (0, -85, 100), 62), ("inside", (-190, -95, 150), (0, -75, 108), 75), ("foot", (90, -20, 75), (0, -70, 45), 62)):
        a, b = place(at + V(*eye)), place(at + V(*to))
        cap.set_actor_location_and_rotation(a, M.find_look_at_rotation(a, b), False, False)
        lamp.set_actor_location(a + V(0, 0, 70), False, False)
        lamp.point_light_component.set_intensity(30.0 if name in ("corridor", "inside") else 11.0)
        c.fov_angle = fov
        for _ in range(8):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(14):
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)


args = sys.argv[1:]
if "import" in args:
    do_import()
if "check" in args or "import" in args:
    check()
if "look" in args:
    look(next(a[4:] for a in args if a.startswith("out=")))
say("done")
