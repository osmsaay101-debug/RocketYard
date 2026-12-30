"""
The user's list for the island (31.12.2026), on the map:
  G-325  wind turbine on the shoulder of the mountain, three more power poles and the line between them
  G-326  watchtowers: the searchlight's housing, glass and beam hang on the spotlight, which stands in the middle of the housing now
  G-327  the signposts go    G-328  the yellow half boxes on the yard's concrete go    G-335  the fire on the dorm island's pier goes

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_island_g325.py [import] [map]"
Models: Tools/Blender/build_roadside_g36_posts.py -- posts tower turbine
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as road  # noqa: E402

V, R = unreal.Vector, unreal.Rotator
ART = "/Game/Art/MapOverhaul/"
GONE = ("MapV2_Sign_Checkpoint", "MapV2_Sign_Hub", "MapV2_Sign_Farm", "MapV2_Sign_Logging", "Dorm_Yard_Markings", "Dorm_Pier_BurnBarrel", "Dorm_Light_Pier", "MapV2_Amb_Fire_DormPier")
DEAD = (ART + "SM_RoadSignpost", "/Game/Art/DormIsland/SM_Dorm_YardMarkings")
HEAD = V(175.0, 0.0, 834.5)                                                        # middle of the lamp's housing on the tower
FOLDER = "MainIsland/PowerLine"


def log(m):
    unreal.log_warning("VV [G325] " + m)


def do_import():
    for n in ("Tower", "Turbine", "Posts"):
        tex = {k: road.texture("T_Road_%s_%s" % (n, k)) for k in ("BC", "N", "ORM")}
        road.instance("MI_Road_" + n, unreal.load_asset(road.DORM + "M_Dorm_Baked"), tex)
    road.instance("MI_Road_TowerBeam", unreal.load_asset(road.DORM + "M_Dorm_YardMast_Beam"), {}, {"Strength": 0.085})
    road.do_import(["SM_GuardWatchtower", "SM_GuardTower_Searchlight", "SM_GuardTower_SearchlightBeam", "SM_WindTurbine", "SM_WindTurbine_Rotor", "SM_PowerPole", "SM_NightGuide_LanternPost", "SM_PowerWires"])
    for n, flag in (("SM_GuardWatchtower", True), ("SM_GuardTower_SearchlightBeam", False)):
        m = unreal.load_asset(ART + n)
        if flag:                                                                   # G-276: its own triangles stop the body, so the stairs can be walked
            m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_asset(ART + n, only_if_is_dirty=False)


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(road.MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    for n in [n for n in acts if n in GONE or n.startswith("G325_") or n.startswith("G326_")]:
        sub.destroy_actor(acts.pop(n))
        log("gone: " + n)

    def put(mesh, label, at, rot, move=False, tags=(), solid=True, shadow=True):
        a = sub.spawn_actor_from_class(unreal.StaticMeshActor, at, rot)
        a.set_actor_label(label)
        a.set_folder_path(FOLDER)
        c = a.static_mesh_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE if move else unreal.ComponentMobility.STATIC)
        c.set_static_mesh(unreal.load_asset(mesh))
        c.set_editor_property("cast_shadow", shadow)
        if not solid:
            c.set_collision_profile_name("NoCollision")
        a.set_editor_property("tags", list(tags))
        return a
    like = acts["MapV2_PowerPole_06"].static_mesh_component
    for k in ("9", "10", "11"):
        x, y, z, yaw = road.PLAN["poles"][k]
        a = put(ART + "SM_PowerPole", "MapV2_PowerPole_%02d" % int(k), V(x, y, z), R(yaw=yaw)) if "MapV2_PowerPole_%02d" % int(k) not in acts else acts["MapV2_PowerPole_%02d" % int(k)]
        a.set_actor_location_and_rotation(V(x, y, z), R(yaw=yaw), False, True)
        a.static_mesh_component.set_collision_profile_name(like.get_collision_profile_name())
        a.static_mesh_component.set_editor_property("ld_max_draw_distance", like.get_editor_property("ld_max_draw_distance"))
    x, y, z, yaw = road.PLAN["ends"]["T"][:4]
    mast = put(ART + "SM_WindTurbine", "G325_WindTurbine", V(x, y, z), R(yaw=yaw))
    hub = unreal.MathLibrary.transform_location(mast.get_actor_transform(), V(155, 0, 1400))
    put(ART + "SM_WindTurbine_Rotor", "G325_WindTurbine_Rotor", hub, R(yaw=yaw), True, ("WindRotor",), False, False)
    for n in ("Hub", "Logging"):
        tower, lamp = acts["MapV2_Watchtower_" + n], acts["MapV2_Searchlight_" + n]
        c = lamp.get_component_by_class(unreal.SpotLightComponent)
        log("%s spot: cone %.0f/%.0f reach %.0f pitch %.0f shadows %s" % (n, c.get_editor_property("inner_cone_angle"), c.get_editor_property("outer_cone_angle"), c.get_editor_property("attenuation_radius"),
                                                                       lamp.get_actor_rotation().pitch, c.get_editor_property("cast_shadows")))
        yaw = tower.get_actor_rotation().yaw
        at = unreal.MathLibrary.transform_location(tower.get_actor_transform(), HEAD)
        lamp.set_actor_location_and_rotation(at, R(pitch=-24.0, yaw=yaw), False, True)
        for part, rot, tags in (("", R(yaw=yaw), ("NightLamp",)), ("Beam", R(pitch=-24.0, yaw=yaw), ("NightLamp", "NightLampBeam"))):
            a = put(ART + "SM_GuardTower_Searchlight" + part, "G326_%s_Searchlight%s" % (n, part), at, rot, True, tags, False, False)
            a.attach_to_actor(lamp, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
            if part:
                a.static_mesh_component.set_editor_property("translucency_sort_priority", 1)
    ok = unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), road.MAP)
    log("map saved: %s" % ok)
    for p in DEAD:
        users = unreal.EditorAssetLibrary.find_package_referencers_for_asset(p, False) if unreal.EditorAssetLibrary.does_asset_exist(p) else None
        if users == [] or users is not None and not len(users):
            unreal.EditorAssetLibrary.delete_asset(p)
        log("%s used by %s" % (p, users))


if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if a in ("import", "map")] or ["import", "map"]
    if "import" in want:
        do_import()
    if "map" in want:
        do_map()
