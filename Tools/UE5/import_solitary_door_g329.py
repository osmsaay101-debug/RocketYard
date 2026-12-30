"""
G-329: the cell's sliding door (Tools/Blender/build_solitary_door_g329.py): SM_SolitaryDoor (the leaf, over the old one), SM_SolitaryDoorRail and
SM_SolitaryDoorWheel in /Game/Art/Props/Gameplay, in the paint of the cell block. The leaf has a collision, one box. The map is never saved.
G-340: and SM_CheckpointPost, the post at the X-ray (Tools/Blender/build_checkpoint_post_g340.py), with a box too.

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
POST = "SM_CheckpointPost"
PARTS = {NAME: 3, NAME + "Rail": 2, NAME + "Wheel": 2, POST: 2}                        # and how many LODs each has
FILE = ROOT + "SourceArt/Art/Props/Gameplay/%s.fbx"
PAINT = "/Game/Art/DormIsland/Materials/MI_DormB_Steel"
SCREENS = {3: [1.0, 0.45, 0.16], 2: [1.0, 0.3]}
BOX = {NAME: ((7.0, -52.0, 103.0), (14.0, 138.0, 204.0)), POST: ((0.0, 0.0, 50.0), (18.0, 18.0, 100.0))}      # middle and size
V = unreal.Vector
GROUND = 399.0                                                                     # the upper step before the hall


def say(m):
    unreal.log_warning("VV [G329] " + m)


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(name, LODS):
    sm = editor()
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.remove_degenerates = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    PATH = FOLDER + "/" + name
    old = unreal.load_asset(PATH) if EAL.does_asset_exist(PATH) else None
    if old:
        sm.remove_lods(old)
        old.set_editor_property("static_materials", [])
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = FILE % name, FOLDER, name, o
    t.replace_existing = t.automated = True
    t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])             # written over, never deleted: ASolitaryCell holds it
    mesh = unreal.load_asset(PATH)
    for i in range(1, LODS):
        if sm.import_lod(mesh, i, FILE % ("%s_LOD%d" % (name, i))) != i:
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
    if name in BOX:
        at, size = BOX[name]
        for k, v in (("center", V(*at)), ("x", size[0]), ("y", size[1]), ("z", size[2])):
            e.set_editor_property(k, v)
    agg = unreal.KAggregateGeom()
    agg.set_editor_property("box_elems", [e] if name in BOX else [])
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    EAL.save_loaded_asset(mesh, only_if_is_dirty=False)


def check(name):
    sm, m = editor(), unreal.load_asset(FOLDER + "/" + name)
    say(name)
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
    cells = {}
    for tag, spot, other, slide in (("shut", V(12000, -16772, 446), False, 0), ("open", V(12000, -17172, 446), False, 130), ("shut2", V(12300, -16908, 446), True, 0), ("open2", V(12300, -17308, 446), True, 130)):
        cell = sub.spawn_actor_from_class(unreal.SolitaryCell, place(spot), unreal.Rotator(roll=0, pitch=0, yaw=turn + (180 if other else 0)))      # as ASolitaryCell::GetDoorPlace
        cells[tag] = cell
        for c in cell.get_components_by_class(unreal.StaticMeshComponent):         # as ASolitaryCell::MoveDoor
            if c.get_name() == "DoorMesh":
                c.set_relative_location(V(0, slide - 32 if other else -slide, 0), False, False)
            elif c.get_name() == "RailMesh":
                c.set_relative_location(V(0, 100 if other else 0, 0), False, False)
    for y in (-14384.0, -14226.0):
        p = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(3100, y, GROUND))
        p.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        p.static_mesh_component.set_static_mesh(unreal.load_asset(FOLDER + "/" + POST))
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
    for name, tag, eye, to, fov in (("shut", "shut", (210, -30, 150), (0, -40, 112), 80), ("open", "open", (215, -120, 150), (0, -130, 112), 85), ("open_side", "open", (75, 60, 160), (0, -150, 112), 75),
                                    ("inside", "shut", (-190, -95, 150), (0, -75, 108), 75), ("open2", "open2", (215, 60, 150), (0, 60, 112), 85), ("rail", "open", (95, -60, 215), (5, -170, 215), 60), ("post", None, (2700, -14180, 560), (3100, -14300, 460), 60)):
        t = cells[tag].get_actor_transform() if tag else None
        a, b = (M.transform_location(t, V(*eye)), M.transform_location(t, V(*to))) if tag else (V(*eye), V(*to))
        cap.set_actor_location_and_rotation(a, M.find_look_at_rotation(a, b), False, False)
        lamp.set_actor_location(a + V(0, 0, 70), False, False)
        lamp.point_light_component.set_intensity(0.0 if not tag else 25.0 if name != "rail" else 11.0)
        c.fov_angle = fov
        for _ in range(8):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(14):
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)


args = sys.argv[1:]
for part, lods in PARTS.items():
    if "import" in args:
        do_import(part, lods)
    if "check" in args or "import" in args:
        check(part)
if "look" in args:
    look(next(a[4:] for a in args if a.startswith("out=")))
say("done")
