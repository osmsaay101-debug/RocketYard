# F5-05 - A prisoner who boards the rocket sits in a chair inside it, rides it up and plays the sitting pose.
# 1) The rocket is finished (5 parts delivered on the server); host and client board it (BoardRocket, the server
#    code the console's [E] runs).
# 2) On both machines both prisoners are attached to their own chair, walking is off and the anim graph is in
#    SitRocket.
# 3) The rocket launches: on both machines both prisoners climb with it and stay in their chairs.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def site(k):
    return T.actors(k, unreal.RocketSiteBase)[0]


def rocket(k):
    for a in T.actors(k, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and m.get_name() == "SM_Rocket_Flyer":
            return a
    return None


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def prisoners(k):
    return [a for a in T.actors(k, unreal.CH_Prisoner) if a.player_state is not None]


def s_finish_rocket():
    st = site(0)
    for _ in range(5):
        st.deliver_rocket_part(T.pc(0), "x")
    S["copy"] = server_copy_of_client()
    c = st.get_actor_location()
    T.pawn(0).set_actor_location(c + V(0, -150, 100), False, True)
    S["copy"].set_actor_location(c + V(0, 150, 100), False, True)
    T.check("rocket finished on the server", str(st.get_editor_property("current_stage")).endswith("READY_TO_LAUNCH")
            or int(st.get_editor_property("current_stage").value) == 5, str(st.get_editor_property("current_stage")))


def s_board():
    st = site(0)
    T.log("seats for this session: %d; using 4 for the test" % st.get_editor_property("max_seat_capacity"))
    st.upgrade_seat_capacity(4)
    S["b0"] = st.board_rocket(T.pc(0))
    S["b1"] = st.board_rocket(S["copy"].get_controller())
    # G-14: boarding no longer starts the clock; the cabin console's button does (after "are you sure?")
    S["countdown"] = st.start_launch_countdown(6.0)


def seat_of(k, p):
    parent = p.root_component.get_attach_parent()
    st = site(k)
    for i in range(10):
        if st.get_seat_component(i) == parent and parent is not None:
            return i
    return -1


def anim_state(p):
    ai = p.mesh.get_anim_instance()
    return str(ai.get_anim_state()) if ai else "none"


def check_seated():
    T.check("both prisoners boarded", S["b0"] and S["b1"])
    for k in (0, 1):
        ps = prisoners(k)
        T.check("%s: two prisoners on this machine" % T.side(k), len(ps) == 2, str(len(ps)))
        seats = []
        for p in ps:
            i = seat_of(k, p)
            seats.append(i)
            seat = site(k).get_seat_component(i) if i >= 0 else None
            d = p.get_actor_location().distance(seat.get_world_location()) if seat else -1
            mode = p.character_movement.movement_mode
            T.check("%s: %s sits in chair %d (%.0f cm above it), walking off" % (T.side(k), p.get_name(), i, d),
                    i >= 0 and 60 < d < 120 and mode == unreal.MovementMode.MOVE_NONE, str(mode))
            st = anim_state(p)
            T.check("%s: %s plays the rocket sitting pose (%s)" % (T.side(k), p.get_name(), st), "SIT_ROCKET" in st.upper())
            T.check("%s: chair %d is visible" % (T.side(k), i), seat is not None and seat.is_visible())
        T.check("%s: each prisoner has his own chair %s" % (T.side(k), seats), len(set(seats)) == 2 and min(seats) >= 0)
    S["z0"] = {k: [p.get_actor_location().z for p in prisoners(k)] for k in (0, 1)}
    S["rz0"] = {k: rocket(k).get_actor_location().z for k in (0, 1)}


def s_capture_seats():
    r = rocket(0)
    c = r.get_actor_location()
    T.capture(0, c + V(-420, -420, 520), c + V(0, 0, 420), "seats_lower_hull_hidden", hide=[r])
    T.capture(1, c + V(420, 420, 650), c + V(0, 0, 560), "seats_client_hull_hidden", hide=[rocket(1)])


def check_flying():
    for k in (0, 1):
        rz = rocket(k).get_actor_location().z - S["rz0"][k]
        T.check("%s: rocket climbed %.0f cm" % (T.side(k), rz), rz > 500)
        for n, p in enumerate(prisoners(k)):
            dz = p.get_actor_location().z - S["z0"][k][n]
            i = seat_of(k, p)
            seat = site(k).get_seat_component(i) if i >= 0 else None
            off = p.get_actor_location().distance(seat.get_world_location()) if seat else -1
            T.check("%s: %s rose %.0f cm with it (rocket %.0f) and is still in chair %d (%.0f cm above it)" % (T.side(k), p.get_name(), dz, rz, i, off),
                    abs(dz - rz) < 60 and i >= 0 and 60 < off < 120)
    r = rocket(0)
    c = r.get_actor_location()
    T.capture(0, c + V(-1400, -1400, 300), c + V(0, 0, 500), "flight_hull_hidden", hide=[r])


steps = [(3.0, s_finish_rocket), (1.0, s_board), (1.5, check_seated), (0.2, s_capture_seats), (10.5, check_flying)]
T.run("f5_05_rocket_seat", steps)
