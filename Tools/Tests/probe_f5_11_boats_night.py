# F5-11 probe: brings the antique, rich and weed boats to their moorings at night and shoots them from about 50 m
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
S = {}


def s_night():
    gm = unreal.GameplayStatics.get_game_mode(T.world(0))
    gm.set_editor_property("phase_timer_frozen", True)
    gm.advance_phase()
    gm.advance_phase()


def s_all_in():
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 0.5)
        b.voyage.start_arrive()


def shots():
    ms = []
    for b in T.actors(1, unreal.PirateBoatBase):
        m = b.voyage.get_moored_location()
        bid = {17500: "rich", 19750: "weed", 20250: "antique"}.get(int(round(m.x / 250.0) * 250), "club")
        T.log("boat %s %s moored %s parts %d" % (b.get_name(), bid, (round(m.x), round(m.y)), b.get_night_look_part_count()))
        ms.append((bid, m))
        b0 = b.voyage.get_boat_location()
        T.log("   lead now at %s" % b0)
    pts = [m for _, m in ms]
    c = V(sum(m.x for m in pts) / len(pts), sum(m.y for m in pts) / len(pts), 0)
    T.capture(1, c + V(0, 5000, 900), c + V(0, 0, 150), "night_all_boats_50m")
    # the antique moors on the other side of the pier: from the south-west all three show, 50 m from the nearest
    three = [m for bid, m in ms if bid != "club"]
    c3 = V(sum(m.x for m in three) / 3, sum(m.y for m in three) / 3, 0)
    for name, off in (("n_high", V(0, 4800, 1500)), ("ne_high", V(2600, 4200, 1500)), ("nw_high", V(-2600, 4200, 1500)), ("s_high", V(0, -4900, 1500))):
        cam = c3 + off
        T.log("cam %s at %s: distances to rich/weed/antique %s m" % (name, (round(cam.x), round(cam.y)), [round((cam - m).length() / 100) for m in three]))
        T.capture(1, cam, c3 + V(0, 0, 250), "night_three_%s" % name)
    for bid, m in ms:
        side = 1.0 if m.y > -14765 else -1.0   # the open water side of the pier
        T.capture(1, m + V(0, side * 5000, 600), m + V(0, 0, 200), "night_%s_50m" % bid)
        T.capture(1, m + V(900, side * 1500, 500), m + V(0, 0, 250), "night_%s_close" % bid)
    T.check("shots", True)


T.run("probe_f5_11_boats_night", [(3.0, s_night), (0.5, s_all_in), (3.0, shots)])
