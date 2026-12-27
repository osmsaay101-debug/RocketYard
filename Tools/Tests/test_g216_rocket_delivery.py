# G-216..G-219 - the whole way of the rocket's parts with a host and a client: the host walks up the scaffold to the third deck and over the plank to
# the door; the parts are ordered, the helicopter drops them, the client cuts the net, carries each part to its place and fits it with the rules' bot.
import math, os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

SHORT = os.environ.get("RY_G216_SHORT") == "1"  # stops after the way up with a part

L, V = unreal.RYTestLibrary, unreal.Vector
TABLE = unreal.load_asset("/Game/Data/DT_RocketParts")
PARTS = [str(p) for p in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(TABLE, "PartId")]
# where one stands at each place: rocket space, angle and distance, the feet's height (RocketFitSpot.cpp, RocketScaffold.cpp)
STAND = {1: (135, 400, -65), 2: (90, 290, -65), 3: (90, 300, 205), 4: (135, 280, 440), 5: (90, 200, 675), 6: (90, 300, 205), 7: (255, 385, 205), 8: (62, 395, 205),
         9: (180, 385, 205), 10: (90, 280, -65), 11: (90, 130, 205), 12: (180, 385, -65)}
S = {"took": {}, "walk": 0, "since": time.time(), "part": 1, "phase": "take", "asked": 0.0, "from": time.time(), "shot": False, "stuck": None}


def site(k):
    return T.actors(k, unreal.RocketSiteBase)[0]


def rocket(x, y, z):
    """Rocket space -> world"""
    return unreal.MathLibrary.transform_location(S["pad"], V(x, y, z))


def client_ctrl():
    return [p for p in T.actors(0, unreal.PC_PrisonerController) if p != T.pc(0)][0]


def body(k):
    return T.pawn(0) if k == 0 else client_ctrl().get_controlled_pawn()


def s_setup():
    pad = [c for c in site(0).get_components_by_class(unreal.SceneComponent) if c.get_name() == "PadRoot"][0]
    S["pad"] = pad.get_world_transform()
    T.check("twelve places on the rocket on both machines", len(T.actors(0, unreal.RocketFitSpot)) == 12 and len(T.actors(1, unreal.RocketFitSpot)) == 12)
    body(0).set_actor_location(rocket(505, -260, 40), False, True)
    S["since"] = time.time()


# ---------------------------------------------------------------- up the scaffold on foot
WAY = [(505, -140)]
for low, high in ((-65, 205), (205, 440), (440, 675)):
    WAY += [(505, 140), (605, 140), (605, -140), (505, -140)]
WAY += [(395, -140), (395, 130), (285, 290), (0, 395), (0, 260)]


def walk():
    """The host's own feet; true at the end of the way (or when he is stuck)"""
    if S["walk"] >= len(WAY):
        return True
    p = body(0)
    at = unreal.MathLibrary.inverse_transform_location(S["pad"], p.get_actor_location())
    x, y = WAY[S["walk"]]
    dx, dy = x - at.x, y - at.y
    d = math.hypot(dx, dy)
    if d < 28:
        T.log("  %d: (%.0f, %.0f) feet at %.0f" % (S["walk"], at.x, at.y, at.z - 90))
        S["walk"] += 1
        S["since"] = time.time()
        return S["walk"] >= len(WAY)
    if time.time() - S["since"] > 12:
        S["stuck"] = (S["walk"], round(at.x), round(at.y), round(at.z))
        return True
    p.add_movement_input(unreal.MathLibrary.transform_direction(S["pad"], V(dx / d, dy / d, 0)), 1.0)
    return False


def c_walk():
    at = unreal.MathLibrary.inverse_transform_location(S["pad"], body(0).get_actor_location())
    T.check("walked up to the third deck and over its plank", S["stuck"] is None and at.z > 700, "stuck %s, now (%.0f, %.0f, %.0f)" % (S["stuck"], at.x, at.y, at.z))
    T.capture(0, rocket(900, 1500, 500), rocket(0, 0, 350), "scaffold")
    body(0).set_actor_location(rocket(-300, -560, 60), False, True)


# ---------------------------------------------------------------- the order and the helicopter
def s_order():
    for i, p in enumerate(PARTS):
        L.order_rocket_part_for_test(T.world(0), p, i == len(PARTS) - 1)
        if i < len(PARTS) - 1:
            pass
    g = T.gs(0)
    T.log("ordered %d, owned %d" % (len(g.get_editor_property("rocket_parts_ordered")), len(g.get_editor_property("rocket_parts_owned"))))


def delivery(k):
    a = T.actors(k, unreal.RocketDelivery)
    return a[0] if a else None


def s_in_air():
    T.check("the delivery is on both machines", delivery(0) is not None and delivery(1) is not None)
    at = delivery(1).get_actor_location()
    T.capture(1, at + V(500, 250, 150), at + V(0, 0, 4000), "heli_from_below")


def s_falls():
    at = delivery(1).get_actor_location()
    T.capture(1, at + V(800, 500, 160), at + V(0, 0, 900), "load_falls")


def s_landed():
    at = delivery(1).get_actor_location()
    T.capture(1, at + V(420, 300, 190), at + V(0, 0, 60), "load_down")
    L.call_later(delivery(0), "Interact %s" % client_ctrl().get_path_name(), 0.0)


def c_open():
    n = len(PARTS) if len(T.gs(0).get_editor_property("rocket_parts_ordered")) == 0 else 1
    T.check("the parts lie beside the pallet on both machines", len(T.actors(0, unreal.RocketCargo)) == n == len(T.actors(1, unreal.RocketCargo)), "%d, %d" % (len(T.actors(0, unreal.RocketCargo)), len(T.actors(1, unreal.RocketCargo))))
    S["from"] = time.time()
    at = delivery(1).get_actor_location()
    T.capture(1, at + V(480, 420, 330), at + V(0, 0, 20), "parts_lie")


# ---------------------------------------------------------------- up again with the crest in his hands
def s_host_takes():
    c = cargo(5)
    body(1).set_actor_location(c.get_actor_location() + V(260, 260, 100), False, True)  # near enough to see him
    body(0).set_actor_location(c.get_actor_location() + V(0, 110, 100), False, True)
    T.pc(0).set_control_rotation(unreal.Rotator(0, -45, -90))


def s_host_key():
    T.shot(0, "key_on_part")
    L.press_use_key(T.pawn(0).get_interaction_component())


def s_host_way():
    seen = [p.get_name() for p in T.actors(1, unreal.CH_Prisoner) if p.get_carried_actor()]
    T.check("the host has the part, the client sees it in his hands", bool(body(0).get_carried_actor()) and len(seen) == 1, "%s, %s of %d" % (body(0).get_carried_actor(), seen, len(T.actors(1, unreal.CH_Prisoner))))
    at = body(0).get_actor_location()
    T.capture(1, at + V(230, 170, 60), at, "in_his_hands")
    S["walk"], S["stuck"], S["since"] = 0, None, time.time()
    body(0).set_actor_location(rocket(505, -260, 40), False, True)


def c_host_up():
    at = unreal.MathLibrary.inverse_transform_location(S["pad"], body(0).get_actor_location())
    T.check("walked up with the part in his hands", S["stuck"] is None and at.z > 700 and bool(body(0).get_carried_actor()), "stuck %s, now (%.0f, %.0f, %.0f)" % (S["stuck"], at.x, at.y, at.z))
    T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pc(0).player_camera_manager.get_camera_location(), rocket(0, 0, 760)))


def s_host_shot():
    T.shot(0, "key_on_place")


def s_host_down():
    """At its place, but the ones before it are missing: [E] only puts it down, there on the third deck"""
    L.press_use_key(T.pawn(0).get_interaction_component())


def c_host_down():
    z = unreal.MathLibrary.inverse_transform_location(S["pad"], cargo(5).get_actor_location()).z
    T.check("too early: no game, it lies on the third deck", not body(0).get_carried_actor() and not str(T.pawn(0).get_tactile_component().debug_local_task_state())
            and site(0).get_editor_property("parts_built") == 0 and z > 600, "at height %.0f" % z)
    L.call_later(cargo(5), "Interact %s" % T.pc(0).get_path_name(), 0.0)


def s_host_out():
    S["had"] = bool(body(0).get_carried_actor())
    body(0).set_actor_location(S["pad"].translation + V(0, 0, 60) + V(0, -6000, 1500), False, True)


def c_host_out():
    far = (cargo(5).get_actor_location() - delivery(0).get_actor_location()).length()
    T.check("carried out of the cave it comes back beside the pallet", S["had"] and not body(0).get_carried_actor() and far < 600, "%s, %.0f cm from it" % (S["had"], far))
    body(0).set_actor_location(rocket(-300, -560, 60), False, True)
    S["from"] = time.time()


# ---------------------------------------------------------------- each part: take, carry, fit
def cargo(n):
    """The load whose model has this number"""
    for c in T.actors(0, unreal.RocketCargo):
        m = c.get_component_by_class(unreal.StaticMeshComponent).static_mesh
        if m and m.get_name().endswith("%02d" % n):
            return c


def works():
    return bool(str(T.pawn(1).get_tactile_component().debug_local_task_state()))


def go_on():
    n, now = S["part"], time.time()
    if n > 12:
        return True
    if now - S["from"] > 100:
        T.log("part %d hangs in phase %s" % (n, S["phase"]))
        return True
    if site(0).get_editor_property("parts_built") >= n:
        S["took"][n] = round(now - S["from"], 1)
        S["part"], S["phase"], S["from"], S["asked"], S["shot"] = n + 1, "take", now, 0.0, False
        return False
    me = body(1)
    if S["phase"] == "take":
        if me.get_carried_actor():
            a, far, z = STAND[n]
            to = rocket(far * math.cos(math.radians(a)), far * math.sin(math.radians(a)), z + 100)
            me.set_actor_location(to, False, True)
            S["phase"], S["asked"] = "carry", now
        elif not works() and now - S["asked"] > 2.5 and cargo(n):  # the last game has been put away
            S["asked"] = now
            me.set_actor_location(cargo(n).get_actor_location() + V(0, 90, 100), False, True)
            L.call_later(cargo(n), "Interact %s" % client_ctrl().get_path_name(), 0.4)
    elif S["phase"] == "carry":
        if works() and not cargo(n):
            S["phase"], S["asked"] = "fit", now
        elif now - S["asked"] > 1.5:
            S["asked"] = now + 1.0
            if n in (2, 5, 8):
                eye = T.pc(1).player_camera_manager.get_camera_location()
                T.capture(1, eye, rocket(0, 0, STAND[n][2] + 120), "carry_%02d" % n, [T.pawn(1)])
            L.press_use_key(T.pawn(1).get_interaction_component())
    elif works():
        T.pawn(1).get_tactile_component().debug_set_task_bot(True)
        if not S["shot"] and now - S["asked"] > 2.5:
            S["shot"] = True
            cam = T.pc(1).player_camera_manager
            eye = cam.get_camera_location()
            if 1 in T._CAPS:
                T._CAPS[1].capture_component2d.set_editor_property("fov_angle", cam.get_fov_angle())
            T.capture(1, eye, eye + unreal.MathLibrary.get_forward_vector(cam.get_camera_rotation()) * 1000.0, "fit_%02d" % n, [T.pawn(1)])
    elif now - S["asked"] > 6.0:
        S["asked"] = now
        T.log("part %d: again" % n)
        L.press_use_key(T.pawn(1).get_interaction_component())
    return False


def c_end():
    T.check("all twelve parts are on, on both machines", site(0).get_editor_property("parts_built") == site(1).get_editor_property("parts_built") == 12,
            "%d and %d, seconds %s" % (site(0).get_editor_property("parts_built"), site(1).get_editor_property("parts_built"), S["took"]))
    T.check("nothing is left over", len(T.gs(0).get_editor_property("rocket_parts_owned")) == 0 and not T.actors(1, unreal.RocketCargo))
    T.capture(1, rocket(900, 1500, 500), rocket(0, 0, 350), "finished")


T.run("g216_rocket_delivery", [(3.0, s_setup), ("until", 150.0, walk, "the way up"), (0.3, c_walk), (0.5, s_order), (18.0, s_in_air), (15.0, s_falls),
                               (10.0, s_landed), (1.5, c_open), (0.5, s_host_takes), (1.0, s_host_key), (1.2, s_host_way), ("until", 150.0, walk, "the way up with a part"),
                               (0.3, c_host_up), (0.7, s_host_shot), (0.5, s_host_down), (1.0, c_host_down), (1.0, s_host_out), (0.7, c_host_out), *([] if SHORT else [("until", 700.0, go_on, "twelve parts"), (2.0, c_end)])])
