# F5-11 - The antique, rich and weed boats each have their own night look, so they can be told apart from 50 m:
#   rich (mafia)    : white radar mast with a masthead light, white bulbs bow-mast-stern, gold light strips on the hull
#   weed (stoner)   : a tall pole with a big glowing green flag, green lanterns on four posts, green glow on the water
#   antique (drunk) : a mast with a big striped canvas sail, amber oil lanterns bow-mast-stern
# Checks: the parts are built on the server and on the client (the strip club keeps its own neon), they sail with the
# boat, and a night screenshot from about 50 m shows all three (night_three_50m.png, judged by eye).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
S = {}
NAMES = {17500: "rich", 19750: "weed", 20250: "antique"}


def boats(k):
    out = {}
    for b in T.actors(k, unreal.PirateBoatBase):
        m = b.voyage.get_moored_location()
        out[NAMES.get(int(round(m.x / 250.0) * 250), "club")] = b
    return out


def s_night():
    gm = unreal.GameplayStatics.get_game_mode(T.world(0))
    gm.set_editor_property("phase_timer_frozen", True)
    gm.advance_phase()
    gm.advance_phase()


def s_all_in():
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 0.5)
        b.voyage.set_editor_property("leave_seconds", 3.0)
        b.voyage.start_arrive()


def c_parts():
    for k in (0, 1):
        bs = boats(k)
        counts = {n: b.get_night_look_part_count() for n, b in bs.items()}
        T.check("%s: rich, weed and antique carry their night looks, the club keeps its own %s" % (T.side(k), counts),
                all(counts.get(n, 0) >= 10 for n in ("rich", "weed", "antique")) and counts.get("club", 0) == 0)
        T.check("%s: three different kits (part counts differ) %s" % (T.side(k), counts), len({counts["rich"], counts["weed"], counts["antique"]}) == 3)


def shot():
    bs = boats(1)
    three = [bs[n].voyage.get_moored_location() for n in ("rich", "weed", "antique")]
    c3 = V(sum(m.x for m in three) / 3, sum(m.y for m in three) / 3, 0)
    cam = c3 + V(0, 4800, 1500)
    d = [round((cam - m).length() / 100) for m in three]
    T.check("camera about 50 m from the three boats: rich/weed/antique %s m" % d, all(40 <= x <= 62 for x in d))
    T.capture(1, cam, c3 + V(0, 0, 250), "night_three_50m")
    for n in ("rich", "weed", "antique"):
        m = bs[n].voyage.get_moored_location()
        side = 1.0 if m.y > -14765 else -1.0
        T.capture(1, m + V(900, side * 1500, 500), m + V(0, 0, 250), "night_%s_close" % n)


def s_offsets():
    S["off"] = {}
    for n, b in boats(1).items():
        if n != "club":
            S["off"][n] = (b.get_night_look_center() - b.voyage.get_boat_location(), b.voyage.get_boat_location())


def s_leave():
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.start_leave()


def c_sailed():
    for n, b in boats(1).items():
        if n == "club":
            continue
        off0, loc0 = S["off"][n]
        loc1 = b.voyage.get_boat_location()
        off1 = b.get_night_look_center() - loc1
        moved = (loc1 - loc0).length()
        drift = (off1 - off0).length()
        T.check("client: %s's look sails with it (boat moved %.0f m, parts drifted %.0f cm from it)" % (n, moved / 100, drift), moved > 500 and drift < 400)


T.run("f5_11_boat_looks", [(3.0, s_night), (0.5, s_all_in), (3.0, c_parts), (0.2, shot), (1.0, s_offsets), (0.1, s_leave), (2.0, c_sailed)])
