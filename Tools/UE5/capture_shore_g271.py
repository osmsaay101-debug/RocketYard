"""G-271: looks straight down on the ground of both islands and writes how high it is, for Tools/build_shore_map_g271.py. The level is not saved.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
X0, Y0, SIZE, TOP, PIXELS = -15500.0, -22500.0, 39936.0, 20000.0, 4096       # the square of the shore map, cm; four of its pixels are one of the map's
LAND, ROCKS = ("SM_MainIsland_V2", "SM_Nature_Volcano", "SM_Nature_Seabed", "SM_DormIsland_"), "SM_Dorm_Rock_"
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
show, rocks = [], []
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        n = c.static_mesh.get_name() if c.static_mesh else ""
        if n.startswith(LAND):
            show.append(c)
        elif n.startswith(ROCKS) and "Pebbles" not in n and not isinstance(c, unreal.InstancedStaticMeshComponent):
            rocks.append(c)
for path in ("/Game/Art/DormIsland/SM_DormIsland_Seabed", "/Game/Art/MainIsland/Nature/SM_Nature_Seabed_Slope"):    # laid out when the level begins
    bed = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    bed.static_mesh_component.set_static_mesh(unreal.load_asset(path))
    show.append(bed.static_mesh_component)
cap = EAS.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(X0 + SIZE / 2, Y0 + SIZE / 2, TOP), unreal.Rotator(0, -90, 0))
c = cap.capture_component2d
c.capture_every_frame = c.capture_on_movement = False
c.projection_type, c.ortho_width = unreal.CameraProjectionMode.ORTHOGRAPHIC, SIZE
c.primitive_render_mode = unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
c.capture_source = unreal.SceneCaptureSource.SCS_SCENE_DEPTH
RL = unreal.RenderingLibrary
rt = RL.create_render_target2d(world, PIXELS, PIXELS, unreal.TextureRenderTargetFormat.RTF_RGBA32F)
c.texture_target = rt
for some, name in ((show, "shore_ground.exr"), (rocks, "shore_rocks.exr")):          # the second one: the ground and the rocks on it
    for s in some:
        s.set_editor_property("forced_lod_model", 1)
        c.show_only_component(s)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(4):
        c.capture_scene()
    RL.export_render_target(world, rt, opt["out"], name)
unreal.log_warning("VV %d pieces of ground, %d rocks" % (len(show), len(rocks)))
