"""F1-16: give the solid farm props simple collision and turn their collision on in the map.

Run in the editor (StaticMeshEditorSubsystem is not loaded in a commandlet):
  UnrealEditor.exe RocketYard.uproject "-ExecCmds=py Tools/UE5/fix_f1_16_collision.py" -RenderOffscreen -unattended

Every mesh that Tools/UE5/audit_collision.py lists has a decision in docs/STIL_REHBERI.md ("Çarpışma").
Only two of them are solid things a player should bump into and are placed by hand in the map:
  - SM_Farm_Scarecrow  (Farm_Detailed_Scarecrow)
  - SM_Farm_HayAndCart (WorkFarm_HayCart_01)
Both get a few convex hulls (convex decomposition hugs the shape better than one box: the scarecrow's arms and
the cart's wheels would make a single box far too wide) and their map components get the BlockAll profile.
Safe to run again: the hulls are rebuilt, the profile is set again.
"""
import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
# mesh path -> (map actor label, convex hull count)
SOLID_PROPS = {
    "/Game/Art/MapOverhaul/Farm/SM_Farm_Scarecrow": ("Farm_Detailed_Scarecrow", 6),
    "/Game/Art/WorkZones/SM_Farm_HayAndCart": ("WorkFarm_HayCart_01", 8),
}
MAX_HULL_VERTS = 16
HULL_PRECISION = 100000

SMES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(msg):
    unreal.log("F116 " + msg)


def fix_meshes():
    for path, (_label, hulls) in SOLID_PROPS.items():
        mesh = unreal.load_asset(path)
        SMES.remove_collisions(mesh)
        ok = SMES.set_convex_decomposition_collisions(mesh, hulls, MAX_HULL_VERTS, HULL_PRECISION)
        n = SMES.get_simple_collision_count(mesh)
        saved = unreal.EditorAssetLibrary.save_loaded_asset(mesh, False)
        log("mesh %s: convex ok %s, simple shapes %d, saved %s" % (mesh.get_name(), ok, n, saved))


def fix_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    by_label = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    for path, (label, _hulls) in SOLID_PROPS.items():
        a = by_label.get(label)
        if a is None:
            log("actor %s not found" % label)
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            if c.static_mesh is None or c.static_mesh.get_path_name().split(".")[0] != path:
                continue
            a.modify()
            c.modify()
            c.set_collision_profile_name("BlockAll")
            c.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
            log("actor %s/%s: profile %s, %s" % (label, c.get_name(), c.get_collision_profile_name(), c.get_collision_enabled()))
    world = unreal.EditorLevelLibrary.get_editor_world()
    log("map saved: %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, MAP))


fix_meshes()
fix_map()
log("done")
unreal.SystemLibrary.quit_editor()
