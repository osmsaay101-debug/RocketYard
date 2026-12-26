"""
G-187: the garden of the dorm yard, the lamps on its wall and the light in the shade (models: Tools/Blender/build_dorm_garden_g187.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_dorm_garden_g187.py <step>"
  map      plants along the walls, lamps, the sky light's lower half, saves the map
  tone     how bright the leaves are (the bake is paler than the island's other plants)
  check    what the new things touch, whether the guard's ways are free; changes nothing
Every step can run again: what it placed carries the label prefix "G187_".

Kept free: both courts, the gate, the door, the player starts, the hole in the south wall (x 12357..12755) and the strip behind
the building, which only gets two dim lamps: whoever breaks out through the hole (G-186) still has shadow there.
"""
import math
import os
import random
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_west_g27 as west

V, EAL, DEST = unreal.Vector, unreal.EditorAssetLibrary, west.DEST
TAG, FOLDER, N = "G187_", "DormIsland/Garden", "SM_Dorm_Garden_"
GROUND = ("Dorm_Yard_ConcretePad", "G27_00_Dorm_PitchGround", "G29_", "Dorm_Yard_Markings", "G27_08_Dorm_CourtGround")
SOUTH, WEST, NORTH, EAST = 0.0, -90.0, 180.0, 90.0            # which wall a thing leans on -> its yaw (the wall side of the models is y = 0)
SKY_BELOW = (0.40, 0.38, 0.34, 1.0)                           # what the ground throws back up; it was black, so every ceiling and shaded wall was too

# name, x, y, yaw, height above the ground (None: stands on it)
PLACE = [
    ("BedA", 9560, -14146, NORTH), ("BedB", 9880, -14146, NORTH), ("BedB", 10590, -14146, NORTH), ("BedA", 11700, -14146, NORTH),
    ("BedA", 13522, -15900, EAST), ("BedB", 13522, -15590, EAST),
    ("BedB", 11330, -18520, SOUTH), ("BedA", 11690, -18520, SOUTH), ("BedB", 11990, -18520, SOUTH),
    ("BedA", 12088, -16700, EAST), ("BedB", 13090, -16424, SOUTH), ("BedA", 8808, -15130, WEST),
    ("Drum", 12150, -16370, 20), ("Drum", 8850, -14775, 100), ("Drum", 11440, -14185, 200), ("Drum", 13478, -15362, 320),
    ("TyreA", 11790, -15640, 15), ("TyreB", 12025, -17765, 70), ("TyreB", 10060, -14790, 120), ("TyreA", 9620, -14560, 210),
    ("TyreA", 10560, -15080, 300), ("TyreB", 11010, -17030, 40), ("TyreB", 13400, -16370, 250),
    ("PalletBox", 12430, -15610, 2), ("PalletBox", 11000, -15470, 88), ("PalletBox", 11440, -16555, 271),
    ("Hedge", 10880, -15640, 90), ("Hedge", 10880, -15840, 90), ("Hedge", 10880, -16690, 90), ("Hedge", 10880, -17230, 90),
    ("Hedge", 10880, -17890, 90), ("Hedge", 10880, -18090, 90),
    # climbing plants in uneven groups, each with its own width and height
    ("IvyA", 9080, -18522, SOUTH, 1.25, 1.05), ("IvyB", 9330, -18522, SOUTH, 1.0, 0.8), ("IvyB", 10470, -18522, SOUTH, 1.3, 1.1), ("IvyA", 10700, -18520, SOUTH, 0.9, 0.75),
    ("IvyA", 11560, -18520, SOUTH, 1.35, 1.1), ("IvyB", 11810, -18520, SOUTH, 1.0, 0.85),
    ("IvyA", 9930, -14148, NORTH, 1.2, 1.1), ("IvyB", 10190, -14148, NORTH, 1.1, 0.8), ("IvyB", 10960, -14148, NORTH, 0.9, 0.95),
    ("IvyA", 12020, -14148, NORTH, 1.2, 1.12), ("IvyB", 12240, -14148, NORTH, 0.9, 0.7), ("IvyB", 13230, -14148, NORTH, 1.3, 1.0),
    ("IvyA", 13522, -14620, EAST, 0.85, 0.8), ("IvyB", 13522, -15390, EAST, 1.0, 0.8), ("IvyA", 13522, -15660, EAST, 1.35, 1.12), ("IvyB", 13522, -15960, EAST, 1.0, 0.9),
    ("IvyA", 13522, -17000, EAST, 1.2, 1.0), ("IvyB", 13522, -17240, EAST, 0.9, 0.75), ("IvyB", 13522, -18230, EAST, 1.1, 1.0),
    ("IvyB", 8808, -15310, WEST, 0.9, 0.8), ("IvyA", 8808, -15540, WEST, 1.3, 1.1), ("IvyA", 8808, -17080, WEST, 1.0, 0.85), ("IvyB", 8808, -17300, WEST, 1.25, 1.08),
    ("IvyA", 12090, -17890, EAST, 1.15, 0.95),
]
PLACE += [("Stones", 10958, y, 90) for y in range(-15800, -16200, -200)] + [("Stones", 10958, y, 90) for y in range(-16600, -17400, -200)]
PLACE += [("Stones", 10958, y, 90) for y in range(-17700, -18300, -200)]
BUSHES = [(8890, -15290, 0.8), (10700, -14230, 0.8), (13440, -18420, 0.7), (8880, -14990, 0.65), (10260, -14205, 0.7)]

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
    skip, rnd = others(sub), random.Random(187)
    for i, (n, x, y, yaw, *wide) in enumerate(PLACE):
        off = 60 if n[:3] in ("Bed", "Ivy") else 0                      # on the ground in front of the wall, not on its foot
        z = ground(world, x + (off if yaw == WEST else -off if yaw == EAST else 0), y + (off if yaw == SOUTH else -off if yaw == NORTH else 0), skip)
        soft = n.startswith("Ivy") or n == "Stones"
        a = put(sub, N + n, V(x, y, z), unreal.Rotator(0, 0, yaw), "%02d_%s" % (i, n), not soft, 14000 if n[:3] in ("Ivy", "Bed", "Hed") else 7000)
        skip.append(a)
        if wide:
            a.set_actor_scale3d(V(wide[0], 1.0, wide[1]))
        if n == "Stones":
            a.static_mesh_component.set_editor_property("cast_shadow", False)
    for i, (x, y, s) in enumerate(BUSHES):
        put(sub, "SM_Dorm_ShoreBush", V(x, y, ground(world, x, y, skip) - 3), unreal.Rotator(0, 0, rnd.uniform(0, 360)), "Bush_%d" % i, False, 9000, s)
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
    sow(world, skip, rnd)
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_editor_property("lower_hemisphere_is_black", True)      # "is one colour"; the colour:
            a.light_component.set_editor_property("lower_hemisphere_color", unreal.LinearColor(*SKY_BELOW))
            log("sky light %s: below %s" % (a.get_actor_label(), SKY_BELOW))
    log("%d things, %d lamps, map saved %s" % (len(PLACE) + len(BUSHES), len(LAMPS), unreal.EditorLoadingAndSavingUtils.save_map(world, west.MAP)))


def sow(world, skip, rnd):
    """grass with flowers at the foot of the walls, on the grass strip and round the trees"""
    path = DEST + "/Foliage/FT_Garden_WildTuft"
    f = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "FT_Garden_WildTuft", DEST + "/Foliage", unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory())
    f.set_editor_property("mesh", unreal.load_asset(N and DEST + "/" + N + "WildTuft"))
    f.set_editor_property("cull_distance", unreal.Int32Interval(3500, 5000))
    f.set_editor_property("cast_shadow", False)
    EAL.save_asset(path, only_if_is_dirty=False)
    unreal.InstancedFoliageActor.remove_all_instances(world, f)
    at = []
    for x0, x1, y0, y1, n in ((9300, 10800, -14230, -14165, 12), (10820, 10935, -18300, -15250, 26), (8820, 8860, -15400, -14900, 5), (13470, 13510, -18400, -16500, 14),
                              (9100, 9400, -15200, -14900, 5), (9600, 9900, -15200, -14930, 6), (10050, 10330, -14460, -14200, 6), (9300, 10750, -15300, -14700, 14),
                              (11200, 11900, -18470, -18410, 7), (13480, 13510, -15450, -14500, 5)):
        for _ in range(n):
            at.append((rnd.uniform(x0, x1), rnd.uniform(y0, y1)))
    at = [(x, y) for x, y in at if all(math.hypot(x - q[1], y - q[2]) > 75 for q in PLACE if q[0] in ("TyreA", "TyreB", "Drum", "PalletBox"))]
    tf = [unreal.Transform(V(x, y, ground(world, x, y, skip) - 1), unreal.Rotator(0, 0, rnd.uniform(0, 360)), V(1, 1, 1) * rnd.uniform(0.55, 1.0)) for x, y in at]
    unreal.InstancedFoliageActor.add_instances(world, f, tf)
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.InstancedFoliageActor):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            c.set_collision_profile_name("NoCollision")
    log("%d tufts" % len(tf))


def do_tone():
    for n, bright, colour in (("IvyA", 0.55, 0.85), ("IvyB", 0.55, 0.85), ("Hedge", 0.72, 0.9)):
        path = "%s/Textures/T_Dorm_Garden_%s_BC" % (DEST, n)
        t = unreal.load_asset(path)
        t.set_editor_property("adjust_brightness", bright)
        t.set_editor_property("adjust_saturation", colour)
        EAL.save_asset(path, only_if_is_dirty=False)
    log("tone set")


def do_check():
    sub, world = west.load()
    acts, box = sub.get_all_level_actors(), {}
    for a in acts:
        l = a.get_actor_label()
        o, e = a.get_actor_bounds(True if l.startswith(TAG) else False)
        if 8700 < o.x < 13700 and -18700 < o.y < -14000 and 0 < e.x < 700 and e.y < 700 and not isinstance(a, unreal.Light):
            box[l] = (o, e)
    hit = lambda a, b, m=0: abs(a[0].x - b[0].x) < a[1].x + b[1].x + m and abs(a[0].y - b[0].y) < a[1].y + b[1].y + m and abs(a[0].z - b[0].z) < a[1].z + b[1].z
    mine = {l: q for l, q in box.items() if l.startswith(TAG) and q[1].z > 1}
    for l, q in sorted(mine.items()):
        o, e = q
        near = [k for k, r in box.items() if k != l and hit(q, r) and not k.startswith(GROUND[:2] + ("Dorm_Wall", "Dorm_Yard_Mark"))]
        log("%-22s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f %s" % (l, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z, near or ""))
    for a in acts:
        if isinstance(a, unreal.AI_GuardPatrol):
            w = [p for p in a.get_editor_property("patrol_waypoints")]
            log("%s ways %s" % (a.get_actor_label(), [(round(p.x), round(p.y)) for p in w]))
            for p, q in zip(w, w[1:] + w[:1]):
                for i in range(101):
                    x, y = p.x + (q.x - p.x) * i / 100, p.y + (q.y - p.y) * i / 100
                    for l, (o, e) in mine.items():
                        if abs(o.x - x) < e.x + 45 and abs(o.y - y) < e.y + 45:
                            log("IN HIS WAY %s at %.0f %.0f" % (l, x, y))
                            break


if __name__ == "__main__":
    for step in sys.argv[1:]:
        {"map": do_map, "check": do_check, "tone": do_tone}[step]()
