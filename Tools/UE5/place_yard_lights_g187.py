"""
G-187: the lamps on the wall of the dorm yard and the light in the shade. The garden that came with them was taken out again (G-189).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_yard_lights_g187.py map"

map: lamps, the sky light's lower half, saves the map. It can run again: what it placed carries the label prefix "G187_".
The strip behind the building only gets two dim lamps: whoever breaks out through the hole (G-186) still has shadow there.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_west_g27 as west

V, EAL, DEST = unreal.Vector, unreal.EditorAssetLibrary, west.DEST
TAG, FOLDER = "G187_", "DormIsland/Garden"
GROUND = ("Dorm_Yard_ConcretePad", "G27_00_Dorm_PitchGround", "G29_", "Dorm_Yard_Markings", "G27_08_Dorm_CourtGround")
SOUTH, WEST, NORTH, EAST = 0.0, -90.0, 180.0, 90.0            # which wall a thing leans on -> its yaw (the wall side of the models is y = 0)
SKY_BELOW = (0.40, 0.38, 0.34, 1.0)                           # what the ground throws back up; it was black, so every ceiling and shaded wall was too

# wall lamps: x, y, yaw, lumens, radius
LAMPS = [
    (11300, -18520, SOUTH, 800, 1300), (9850, -18520, SOUTH, 900, 1400), (8808, -16300, WEST, 900, 1400), (8808, -14990, WEST, 700, 1200),
    (10420, -14148, NORTH, 800, 1300), (13522, -16620, EAST, 900, 1300), (13522, -17760, EAST, 1000, 1400), (12930, -18522, SOUTH, 260, 900), (12200, -18522, SOUTH, 120, 800), (9390, -14148, NORTH, 700, 1200),
]
LAMP_Z, WARM = 300.0, (1.0, 0.80, 0.55, 1.0)
LENS = V(0, 49, -10)                                         # middle of the pane, from the model


def log(m):
    unreal.log_warning("VV " + m)


def ground(world, x, y, skip):
    h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 640), V(x, y, 300), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, skip, unreal.DrawDebugTrace.NONE, True)
    h = h[0] if isinstance(h, tuple) else h
    t = h.to_tuple() if h else None
    return t[4].z if t and t[0] else 441.0


def others(sub):
    return [a for a in sub.get_all_level_actors() if not a.get_actor_label().startswith(GROUND) or "Tree" in a.get_actor_label() or "Bush" in a.get_actor_label()]


def put(sub, mesh, at, rot, label, solid, cull, scale=1.0, tags=()):
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, at, rot)
    a.set_actor_label(TAG + label)
    a.set_folder_path(FOLDER)
    a.set_actor_scale3d(V(scale, scale, scale))
    k = a.static_mesh_component
    k.set_static_mesh(unreal.load_asset(DEST + "/" + mesh))
    k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    if not solid:
        k.set_collision_profile_name("NoCollision")
    k.set_cull_distance(cull)
    k.set_editor_property("world_position_offset_disable_distance", 2200)       # no wind far away
    a.set_editor_property("tags", list(tags))
    return a


def do_map():
    sub, world = west.load()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for a in sub.get_all_level_actors():
        if a.get_actor_label().startswith(TAG):
            sub.destroy_actor(a)
    skip = others(sub)
    for i, (x, y, yaw, lumens, radius) in enumerate(LAMPS):
        at, rot = V(x, y, ground(world, x + (60 if yaw == WEST else -60 if yaw == EAST else 0), y + (60 if yaw == SOUTH else -60 if yaw == NORTH else 0), skip) + LAMP_Z), unreal.Rotator(0, 0, yaw)
        put(sub, "SM_Dorm_WallLamp", at, rot, "WallLamp_%d" % i, False, 9000)
        g = put(sub, "SM_Dorm_WallLamp_Glass", at, rot, "WallLamp_%d_Glass" % i, False, 9000, tags=["NightLamp"])
        g.static_mesh_component.set_editor_property("cast_shadow", False)
        g.static_mesh_component.set_default_custom_primitive_data_float(0, 1.0)
        p = unreal.Transform(at, rot, V(1, 1, 1)).transform_location(LENS + V(0, 0, -6))
        a = sub.spawn_actor_from_class(unreal.SpotLight, p, unreal.Rotator(0.0, -55.0, yaw + 90.0))
        a.set_actor_label(TAG + "WallLamp_%d_Light" % i)
        a.set_folder_path(FOLDER)
        a.set_editor_property("tags", ["NightLamp"])
        k = a.light_component
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        for key, v in (("intensity_units", unreal.LightUnits.LUMENS), ("specular_scale", 0.3), ("source_radius", 10.0), ("max_draw_distance", 4800.0), ("max_distance_fade_range", 1200.0)):
            k.set_editor_property(key, v)
        k.set_intensity(lumens)
        k.set_light_color(unreal.LinearColor(*WARM))
        k.set_attenuation_radius(radius)
        k.set_outer_cone_angle(80.0)
        k.set_inner_cone_angle(35.0)
        k.set_cast_shadows(False)
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_editor_property("lower_hemisphere_is_black", True)      # "is one colour"; the colour:
            a.light_component.set_editor_property("lower_hemisphere_color", unreal.LinearColor(*SKY_BELOW))
            log("sky light %s: below %s" % (a.get_actor_label(), SKY_BELOW))
    log("%d lamps, map saved %s" % (len(LAMPS), unreal.EditorLoadingAndSavingUtils.save_map(world, west.MAP)))


if __name__ == "__main__":
    for step in sys.argv[1:]:
        {"map": do_map}[step]()
