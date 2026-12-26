# G-190 - The punch bag of the dorm yard: how far one punch swings it on both machines, how long it goes on, and that a row of punches from every side never
# hangs it into its own post.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g190_bag.py
import math, os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
S = {"most": [0.0, 0.0], "post": 999.0}


def bag(k):
    return T.actors(k, unreal.GymBag)[0]


def mesh(k):
    return bag(k).get_component_by_class(unreal.StaticMeshComponent)


def to_post():
    return bag(0).get_actor_right_vector() * -1.0


def tilt(k):
    """(degrees from straight down, the part of it towards the post)"""
    down = mesh(k).get_up_vector() * -1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, -down.z)))), math.degrees(math.asin(max(-1.0, min(1.0, down.dot(to_post())))))


def stand(way):
    """The host in front of the bag, WAY from him to it"""
    S["way"] = way
    at = bag(0).get_actor_location() - way * 74.0
    L.move_later(T.pawn(0), V(at.x, at.y, T.pawn(0).get_actor_location().z if S.get("z") is None else S["z"]), 0.0)


def look():
    eye = T.pawn(0).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(0).set_control_rotation(M.find_look_at_rotation(eye, bag(0).get_actor_location() - V(0, 0, 101)))


def measure():
    for k in (0, 1):
        S["most"][k] = max(S["most"][k], tilt(k)[0])
    S["near"] = max(S.get("near", -99.0), tilt(0)[1])


def begin():
    hook = bag(0).get_actor_location()
    S["z"] = hook.z - 227.0 + T.pawn(0).get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height() + 3.0
    stands = [a for a in T.actors(0, unreal.StaticMeshActor) if a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name() == "SM_Dorm_Gym_Sandbag"]
    box = stands[0].static_mesh_component.static_mesh.get_bounding_box()
    T.check("the post stands where the code thinks", box.min.y < -75.0 and box.max.y < 60.0, "frame y %.0f..%.0f" % (box.min.y, box.max.y))
    around = sorted((round((V(a.get_actor_location().x, a.get_actor_location().y, 0) - V(hook.x, hook.y, 0)).length()), a.static_mesh_component.static_mesh.get_name())
                    for a in T.actors(0, unreal.StaticMeshActor) if a.static_mesh_component.static_mesh and a not in stands)[:5]
    T.log("next to the bag (cm): %s" % around)
    stand(bag(0).get_actor_forward_vector())


def punch():
    S["most"], S["near"], S["t"] = [0.0, 0.0], -99.0, time.time()
    L.press_primary_use_later(T.pawn(0), True)


def release():
    L.press_primary_use_later(T.pawn(0), False)


def away():
    """He steps back, so that the bag does not swing against him"""
    at = bag(0).get_actor_location() - S["way"] * 260.0
    L.move_later(T.pawn(0), V(at.x, at.y, S["z"]), 0.0)


def watch(seconds):
    def step():
        measure()
        return time.time() - S["t"] > seconds
    return step


def c_one():
    T.check("one punch swings it at least 19 degrees (it was about 8), on both machines alike", min(S["most"]) >= 19.0 and abs(S["most"][0] - S["most"][1]) < 2.0, "host %.1f, guest %.1f" % tuple(S["most"]))
    S["most"], S["t"] = [0.0, 0.0], time.time()


def c_long():
    T.check("six seconds later it still swings", S["most"][0] >= 6.0, "%.1f degrees" % S["most"][0])


def row(seconds):
    """Punches as fast as he can, looking at it"""
    def step():
        look()
        measure()
        now = time.time()
        if now - S.get("last", 0.0) > 0.2:
            S["last"], S["down"] = now, not S.get("down", False)
            L.press_primary_use_later(T.pawn(0), S["down"])
        return now - S["t"] > seconds
    return step


def start_row(way):
    def go():
        S["most"], S["near"], S["t"] = [0.0, 0.0], -99.0, time.time() + 1.0
        stand(way())
    return go


def c_row(name):
    def go():
        T.check("a row of punches %s: it leans far, but never into the post" % name, 15.0 < S["most"][0] <= 31.5 and S["near"] <= 20.5,
                "most %.1f, towards the post %.1f" % (S["most"][0], S["near"]))
    return go


T.run("g190_bag", [
    (4.0, begin), (1.5, look), (0.3, punch), (0.25, release), (0.05, away), ("until", 4.0, watch(1.6), "the first swing"), (0.0, c_one),
    (4.0, lambda: S.update(most=[0.0, 0.0], t=time.time())), ("until", 4.0, watch(2.0), "the later swing"), (0.0, c_long),
    (0.2, start_row(to_post)), ("until", 10.0, row(6.0), "punches towards the post"), (0.0, c_row("towards the post")),
    (0.2, start_row(lambda: bag(0).get_actor_forward_vector() * -1.0)), ("until", 10.0, row(6.0), "punches from the side"), (0.0, c_row("from the side")),
], tools=False)
