"""
G-270: is the scaffold round the rocket solid where one sees a bar, and only there? Without a game, at the site in the map.
  bars   every bar of RocketScaffold_bars.json is hit by a sweep across it, and the visible model is at the same place
  gaps   between the bars, under the stairs and where the old walls of air stood nothing is in the way
  way    a prisoner's body (34 wide, 88 half high, steps of 45) goes up the stairs, round every deck and over the planks and all the way back,
         in the middle of the way and 8 cm to either side (the stairs are 100 wide between their poles). What he carries has no collision, so with a part it is the same body.
The planks of a finished launch fold up; that is not looked at here.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<project>/Tools/UE5/check_scaffold_g270.py" -nullrhi
"""
import json
import math
import random

import unreal

V, R, ML, SL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.SystemLibrary
ROOT = SL.get_project_directory()
RADIUS, HALF, STEP = 34.0, 88.0, 45.0
SOLID = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]      # WorldStatic, WorldDynamic
NONE = unreal.DrawDebugTrace.NONE
bad = [0]


def say(m):
    unreal.log_warning("VV [G270] " + m)


def check(what, ok, more=""):
    bad[0] += 0 if ok else 1
    say("%s %s %s" % ("PASS" if ok else "FAIL", what, more))


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
SITE = [x for x in unreal.EditorLevelLibrary.get_all_level_actors() if isinstance(x, unreal.RocketSiteBase)][0]
WORLD = SITE.get_world()
COMPS = {c.get_name(): c for c in SITE.get_components_by_class(unreal.PrimitiveComponent)}
PAD = next(c for c in SITE.get_components_by_class(unreal.SceneComponent) if c.get_name() == "PadRoot").get_world_transform()
COMPS["DoorLeaf"].set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)            # it lets bodies through


def world(p):
    return ML.transform_location(PAD, p)


def name_of(hit):
    c = hit.to_tuple()[10]
    return ("%s of %s" % (c.get_name(), c.get_owner().get_actor_label()) if c.get_owner() != SITE else c.get_name()) if c else "?"


def bars():
    """(component, its transform, round bars, flat bars)"""
    with open(ROOT + "SourceArt/Art/Rocket/Delivery/RocketScaffold_bars.json") as f:
        data = json.load(f)
    for n, comp in (("SM_RocketScaffold", "ScaffoldMesh"), ("SM_RocketFlap_1", "ScafFlap_0"), ("SM_RocketFlap_2", "ScafFlap_1"), ("SM_RocketFlap_3", "ScafFlap_2")):
        yield comp, COMPS[comp].get_world_transform(), data[n]


def check_bars():
    count = missed = unseen = 0
    lost, blind = [], []
    for comp, tr, data in bars():
        for bar in data["round"]:
            a, b, r = V(*bar["a"]), V(*bar["b"]), bar["r"]
            way = ML.normal(b - a)
            side = ML.normal(ML.cross_vector_vector(way, V(0, 0, 1) if abs(way.z) < 0.9 else V(1, 0, 0)))
            for f in (0.12, 0.5, 0.88):
                p = a + (b - a) * f
                count += 1
                if comp not in [c.get_name() for c in (SL.sphere_overlap_components(WORLD, ML.transform_location(tr, p), 1.0, SOLID, None, []) or [])]:
                    missed += 1
                    lost.append((comp, round(p.x), round(p.y), round(p.z)))
                seen = False                                                       # the visible model, asked for its triangles
                for s in (side, side * -1.0, ML.cross_vector_vector(way, side), ML.cross_vector_vector(side, way)):
                    h = COMPS[comp].line_trace_component(ML.transform_location(tr, p + s * (r + 14.0)), ML.transform_location(tr, p - s * r), True, False, False)
                    if h:
                        at = ML.inverse_transform_location(tr, h[0])
                        seen = seen or abs((at - p).dot(s) - r) < 4.0
                if not seen:
                    unseen += 1
                    blind.append((comp, round(p.x), round(p.y), round(p.z)))
    check("every bar is solid", missed == 0, "%d places on bars, %d without collision %s" % (count, missed, lost[:6]))
    check("a visible bar at each", unseen <= count * 0.02, "%d of %d without the model near it %s" % (unseen, count, blind[:12]))


def near(p, data):
    """Distance from a point to the nearest body of the scaffold's bars (cm)"""
    best = 1e9
    for a, d, dd, r in data:
        t = min(1.0, max(0.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] + (p[2] - a[2]) * d[2]) / dd))
        best = min(best, math.dist(p, (a[0] + d[0] * t, a[1] + d[1] * t, a[2] + d[2] * t)) - r)
    return best


def check_gaps():
    comp, tr, data = next(bars())
    lines = [(b["a"], [y - x for x, y in zip(b["a"], b["b"])], max(1e-6, sum((y - x) ** 2 for x, y in zip(b["a"], b["b"]))), b["r"]) for b in data["round"]]
    rng, tried, wrong = random.Random(270), 0, []
    while tried < 1500:
        p = (rng.uniform(-470, 660), rng.uniform(-470, 470), rng.uniform(-55, 780))
        if near(p, lines) < 9.0:
            continue
        tried += 1
        names = [c.get_name() for c in (SL.sphere_overlap_components(WORLD, world(V(*p)), 5.0, SOLID, None, []) or [])]
        if comp in names:
            flat = [f for f in data["flat"] if math.dist(f["at"], p) < max(f["half"]) + 10]
            if not flat:
                wrong.append(tuple(round(x) for x in p))
    check("nothing solid beside the bars", not wrong, "%d places, wrong %s" % (tried, wrong[:6]))
    stray = [n for n, c in COMPS.items() if isinstance(c, unreal.BoxComponent) and not n.startswith(("ScafFloor", "FlapFloor", "SillStep"))]
    check("no other boxes at the site", not stray, str(stray))


def body(a, b):
    """Sweeps the prisoner's body; the name of what stops it and how far it came (0..1)"""
    h = SL.capsule_trace_single_by_profile(WORLD, world(a), world(b), RADIUS, HALF, "Pawn", False, [], NONE, True)
    if not h:
        return None, 1.0
    t = h.to_tuple()
    return name_of(h), 0.0 if t[1] else t[2]


def walk(way, z):
    """Feet on z at the first point; like the movement component: along the slope or up a step, forward, down again. The cave's floor is taken as flat"""
    x, y = way[0]
    for gx, gy in way[1:]:
        n = max(1, int(math.hypot(gx - x, gy - y) / 6.0))
        dx, dy = (gx - x) / n, (gy - y) / n
        for _ in range(n):
            here, met = V(x, y, z + HALF + 1.9), []
            for lift in (6.0, 20.0, STEP):
                over, up = body(here, here + V(0, 0, lift))
                high = here + V(0, 0, max(0.0, lift * up - 0.5))
                what, _ = body(high, high + V(dx, dy, 0))
                if not what:
                    break
                met.append((what, "over him: %s" % over))
            if what:
                return z, [(met, round(x), round(y), round(z))]
            x, y = x + dx, y + dy
            there = V(x, y, high.z)
            floor, f = body(there, there - V(0, 0, 100))
            z = max(-65.0, there.z - 100 * f - HALF) if floor else -65.0
        x, y = gx, gy
    return z, []


def check_way():
    decks = (-65.0, 205.0, 440.0, 675.0)
    # lane by lane up; the turns are on the landings
    for side in (0.0, -8.0, 8.0):
        z = decks[0]
        for d in range(3):
            up = [(505 + side, -230 if d == 0 else -140 + side), (505 + side, 140 + side), (605 + side, 140 + side), (605 + side, -140 - side), (505 + side, -140 - side)]
            z1, stops = walk(up, z)
            check("up to deck %d, %+d cm beside the middle" % (d + 1, side), not stops and abs(z1 - decks[d + 1]) < 6, "feet at %.0f %s" % (z1, stops))
            z2, stops = walk(up[::-1], decks[d + 1])
            check("and down again", not stops and abs(z2 - z) < 6, "feet at %.0f %s" % (z2, stops))
            z = decks[d + 1]
    # G-282: the decks have 3, 2 and 1 sides, from the stairs towards the door
    for d, sides in ((1, 3), (2, 2), (3, 1)):
        for r in (384.0, 395.0, 406.0):
            ring = [(r, -100.0)] + [(r / math.cos(math.pi / 8) * math.cos(math.radians(45 * k + 22.5)), r / math.cos(math.pi / 8) * math.sin(math.radians(45 * k + 22.5))) for k in range(sides - 1)]
            last = math.radians(45 * (sides - 1))
            ring.append((r * math.cos(last) - 100 * math.sin(last), r * math.sin(last) + 100 * math.cos(last)))
            z, stops = walk(ring, decks[d])
            check("round deck %d, %d cm from the middle" % (d, r), not stops and abs(z - decks[d]) < 6, "feet at %.0f %s" % (z, stops))
        z, stops = walk([(505, -140), (425, -138), (395, -100)], decks[d])
        check("from the landing onto deck %d" % d, not stops and abs(z - decks[d]) < 6, str(stops))
    for d, angle, reach in ((1, 90.0, 235.0), (2, 45.0, 272.0), (3, 0.0, 200.0)):
        out = [(q * math.cos(math.radians(angle)), q * math.sin(math.radians(angle))) for q in (395.0, reach)]
        for side in (0.0, -15.0, 15.0):
            sx, sy = -math.sin(math.radians(angle)) * side, math.cos(math.radians(angle)) * side
            line = [(x + sx, y + sy) for x, y in out]
            z, stops = walk(line, decks[d])
            check("out on the plank of deck %d, %+d cm" % (d, side), not stops and abs(z - decks[d]) < 6, "feet at %.0f %s" % (z, stops))
    # the places one fits from the ground, and the one inside the door (STAND in test_g216_rocket_delivery.py); the others lie on the ways above
    for n, angle, start, reach, z in ((1, 135.0, 540.0, 400.0, -65.0), (2, 90.0, 600.0, 290.0, -65.0), (10, 90.0, 600.0, 280.0, -65.0), (12, 180.0, 600.0, 385.0, -65.0), (11, 90.0, 235.0, 130.0, 205.0)):
        a = math.radians(angle)
        z1, stops = walk([(start * math.cos(a), start * math.sin(a)), (reach * math.cos(a), reach * math.sin(a))], z)
        check("to place %d" % n, not stops, "feet at %.0f %s" % (z1, stops))
    # through the rails and off the deck: he must not
    for d in range(1, 4):
        held, through = 0, []
        for g in range(-15, 45 * (4 - d) - 25, 5):                                  # over the deck's own sides
            if g < 25:
                continue                                                           # the stairs stand there
            a = math.radians(g)
            z = decks[d] + HALF + 3
            what, _ = body(V(395 * math.cos(a), 395 * math.sin(a), z), V(600 * math.cos(a), 600 * math.sin(a), z))
            held += 1 if what else 0
            if not what:
                through.append(g)
        if held or through:                                                        # the third deck has only the side at the stairs
            check("nobody walks through the rail of deck %d" % d, not through, "held at %d places, open at %s" % (held, through))
        # and not off the deck's two ends
        open_ends = []
        for g, way in ((0.0, -1.0), (45.0 * (3 - d), 1.0)):
            a = math.radians(g)
            for r in (375.0, 385.0, 395.0, 405.0, 415.0):
                x, y = r * math.cos(a), r * math.sin(a)
                what, _ = body(V(x, y, decks[d] + HALF + 3), V(x - math.sin(a) * 330 * way, y + math.cos(a) * 330 * way, decks[d] + HALF + 3))
                if not what:
                    open_ends.append((round(g), r))
        check("nor off the ends of deck %d" % d, not open_ends, "open at %s" % open_ends)


check_bars()
check_gaps()
check_way()
say("%d FAILED" % bad[0] if bad[0] else "ALL PASS")
