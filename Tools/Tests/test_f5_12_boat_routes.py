# F5-12 - Boat routes, anchor points and wakes.
#   The map has a placed route (ABoatRouteActor) for every voyaging boat; each boat follows it on every machine.
#   Swept along both routes, every hull's footprint (its mesh box, 95%) touches no land, pier, rock, tree or other
#   ship; the boats that sail at the same time (the pirate boats arrive and leave together) never overlap each other,
#   nor a moored boat, nor the guard ship's trips.
#   While a boat sails it leaves a foam wake on the water on every machine; the foam is gone once it has moored.
#   What stands on a hull (deck lanterns, the club's dancer, bartender and lights) sails with it and hides with it.
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
S = {}
STEPS = 50


def voyages(k):
    out = {}
    for o in list(T.actors(k, unreal.PirateBoatBase)) + list(T.actors(k, unreal.GuardShipBase)):
        lead = o.voyage.get_lead_boat_actor()
        if lead and isinstance(lead, unreal.StaticMeshActor):
            out[lead.static_mesh_component.static_mesh.get_name().replace("SM_Boat_", "")] = o
    return out


# G-28: the dorm pier has two berths; every boat can use both but the strip club, whose gangplank fits berth 1 only
BERTH = {"Rich": 0, "Weed": 0, "Antique": 1, "StripClub_Hull": 1}


def s_berths():
    for n, o in voyages(0).items():
        if n in BERTH:
            o.voyage.set_berth(BERTH[n])


def footprint(o):
    lead = o.voyage.get_lead_boat_actor()
    box = lead.static_mesh_component.static_mesh.get_bounding_box()
    sc = lead.get_actor_scale3d()
    c = V((box.min.x + box.max.x) * 0.5 * sc.x, (box.min.y + box.max.y) * 0.5 * sc.y, 0)
    e = V((box.max.x - box.min.x) * 0.5 * abs(sc.x), (box.max.y - box.min.y) * 0.5 * abs(sc.y), 0)
    return c, e


def obb(pose, c, e):
    yaw = pose.rotation.rotator().yaw
    r = math.radians(yaw)
    f = (math.cos(r), math.sin(r))
    rt = (-math.sin(r), math.cos(r))
    p = pose.translation
    return (p.x + f[0] * c.x + rt[0] * c.y, p.y + f[1] * c.x + rt[1] * c.y, yaw, e.x, e.y)


def overlap(a, b, margin=60.0):
    # 2D separating-axis test of two boxes (cx, cy, yaw, half-length, half-width), grown by margin
    axes = []
    for bx in (a, b):
        r = math.radians(bx[2])
        axes += [(math.cos(r), math.sin(r)), (-math.sin(r), math.cos(r))]
    for ax in axes:
        def proj(bx):
            r = math.radians(bx[2])
            f, rt = (math.cos(r), math.sin(r)), (-math.sin(r), math.cos(r))
            c = bx[0] * ax[0] + bx[1] * ax[1]
            ext = (bx[3] + margin * 0.5) * abs(f[0] * ax[0] + f[1] * ax[1]) + (bx[4] + margin * 0.5) * abs(rt[0] * ax[0] + rt[1] * ax[1])
            return c - ext, c + ext
        a0, a1 = proj(a)
        b0, b1 = proj(b)
        if a1 < b0 or b1 < a0:
            return False
    return True


def c_routes():
    for k in (0, 1):
        vs = voyages(k)
        T.check("%s: every voyaging boat follows a placed route %s" % (T.side(k), sorted(vs)),
                len(vs) == 5 and all(o.voyage.has_placed_route() for o in vs.values()))
    vs = voyages(0)
    T.check("strip club's lead piece is its hull (not the gangplank)", "StripClub_Hull" in vs)
    for n, o in sorted(vs.items()):
        v = o.voyage
        m = v.get_moored_transform()
        end = v.get_path_pose(True, 1.0)
        start = v.get_path_pose(True, 0.0)
        gone = v.get_path_pose(False, 1.0)
        dy = abs(((end.rotation.rotator().yaw - m.rotation.rotator().yaw) + 180) % 360 - 180)
        T.check("%s: the arrival ends on the anchor point (%.0f cm, %.1f deg off); starts %d m out, leaves to %d m out" % (
            n, (end.translation - m.translation).length(), dy, (start.translation - m.translation).length() / 100,
            (gone.translation - m.translation).length() / 100),
            (end.translation - m.translation).length() < 5 and dy < 1 and (start.translation - m.translation).length() > 6000
            and (gone.translation - m.translation).length() > 6000)


def c_sweep():
    world = T.world(0)
    water = unreal.SeaWaterLibrary.get_sea_level_z(world)
    vs = voyages(0)
    pieces = set()
    for o in vs.values():
        for a in o.voyage.get_boat_actors():
            pieces.add(a.get_name())
    S["obb"] = {}
    for n, o in sorted(vs.items()):
        c, e = footprint(o)
        own = list(o.voyage.get_boat_actors())
        for arriving in (True, False):
            hits = {}
            boxes = []
            for i in range(STEPS + 1):
                pose = o.voyage.get_path_pose(arriving, i / float(STEPS))
                b = obb(pose, c, e)
                boxes.append(b)
                res = unreal.SystemLibrary.box_trace_multi(world, V(b[0], b[1], water + 1200), V(b[0], b[1], water - 150),
                                                           V(b[3] * 0.95, b[4] * 0.95, 10), unreal.Rotator(roll=0, pitch=0, yaw=b[2]),
                                                           unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, own, unreal.DrawDebugTrace.NONE, True) or []
                for h in res:
                    t = h.to_tuple()
                    a, comp = t[9], t[10]
                    if a is None or isinstance(a, unreal.Pawn) or a.get_name() in pieces:
                        continue
                    if comp and not comp.is_visible():
                        continue   # invisible walls for swimmers
                    nm = comp.static_mesh.get_name() if hasattr(comp, "static_mesh") and comp.static_mesh else a.get_class().get_name()
                    hits.setdefault(nm, i / float(STEPS))
            S["obb"][(n, arriving)] = boxes
            T.check("%s %s: hull footprint touches no land, pier or ship %s" % (n, "arrival" if arriving else "departure", hits or ""), not hits)


def c_pairs():
    ob = S["obb"]
    names = sorted({n for n, _ in ob})
    pirates = [n for n in names if n != "GuardShip"]
    moored = {n: ob[(n, True)][-1] for n in names}
    bad = []
    for arriving in (True, False):
        for i in range(STEPS + 1):
            for x in range(len(pirates)):
                for y in range(x + 1, len(pirates)):
                    a, b = pirates[x], pirates[y]
                    if BERTH.get(a) == BERTH.get(b):
                        continue  # they share a berth, so they never come on the same night
                    if overlap(ob[(a, arriving)][i], ob[(b, arriving)][i]):
                        bad.append(("together", a, b, arriving, i))
    T.check("pirate boats arriving and leaving together never overlap %s" % bad[:4], not bad)
    bad = []
    for n in names:
        for arriving in (True, False):
            for i, bx in enumerate(ob[(n, arriving)]):
                for m in names:
                    if m != n and BERTH.get(m, -1) != BERTH.get(n, -2) and overlap(bx, moored[m]):
                        bad.append((n, arriving, i, m))
    T.check("no boat's trip runs into another boat moored at its anchor point %s" % bad[:4], not bad)
    bad = []
    g = ob[("GuardShip", True)] + ob[("GuardShip", False)]
    for n in pirates:
        for bx in ob[(n, True)] + ob[(n, False)]:
            if any(overlap(bx, gb) for gb in g):
                bad.append(n)
                break
    T.check("the guard ship's trips never cross a pirate boat's %s" % bad, not bad)
    minsep = min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in g for n in pirates for b in ob[(n, True)] + ob[(n, False)])
    T.log("guard ship to pirate boats, closest centres %.0f m" % (minsep / 100))


def s_arrive():
    for o in T.actors(0, unreal.PirateBoatBase):
        o.voyage.set_berth(-1)  # all four at once: each to its own place on the map
        o.voyage.set_editor_property("arrive_seconds", 14.0)
        o.voyage.set_editor_property("leave_seconds", 14.0)
        o.voyage.start_arrive()


def rel(k):
    out = {}
    for n, o in voyages(k).items():
        acts = list(o.voyage.get_boat_actors())
        l = acts[0].get_actor_location()
        out[n] = {a.get_name(): round((a.get_actor_location() - l).length()) for a in acts[1:]}
    return out


def c_wake():
    S["rel_moving"] = rel(1)
    for k in (0, 1):
        vs = voyages(k)
        n = {x: vs[x].voyage.get_active_wake_puffs() for x in ("Rich", "Weed", "Antique", "StripClub_Hull")}
        T.check("%s: the boats sailing in leave foam on the water %s" % (T.side(k), n), all(v >= 4 for v in n.values()))
    vs = voyages(1)
    r = vs["Rich"].voyage.get_lead_boat_actor().get_actor_location()
    T.capture(1, r + V(-1400, 2600, 1300), r + V(600, 0, 0), "arrival_wake_rich")
    a = vs["Antique"].voyage.get_lead_boat_actor().get_actor_location()
    T.capture(1, a + V(-1600, -2600, 1300), a + V(500, 0, 0), "arrival_wake_antique")


def c_docked():
    for k in (0, 1):
        vs = voyages(k)
        st = {x: T.ename(vs[x].voyage.get_voyage_state()) for x in vs if x != "GuardShip"}
        n = {x: vs[x].voyage.get_active_wake_puffs() for x in vs if x != "GuardShip"}
        off = {x: round((vs[x].voyage.get_lead_boat_actor().get_actor_location() - vs[x].voyage.get_moored_transform().translation).length()) for x in st}
        T.check("%s: moored at the anchor points (%s, cm off %s) and the foam is gone %s" % (T.side(k), st, off, n),
                all(s.endswith("DOCKED") for s in st.values()) and all(v < 30 for v in off.values()) and all(v == 0 for v in n.values()))


def c_riders():
    vs = voyages(1)
    labels = {n: sorted(a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name() for a in o.voyage.get_boat_actors()[1:]) for n, o in vs.items()}
    T.log("riders: %s" % labels)
    # G-50: the lamps of a deck are the hull's own now, the lantern posts are gone
    lamps = {n: sum(1 for c in o.voyage.get_lead_boat_actor().get_components_by_class(unreal.PointLightComponent) if c.get_name().startswith("G50_Lamp")) for n, o in vs.items()}
    club = labels["StripClub_Hull"]
    T.check("client: the deck lamps sail with their boats %s" % lamps, all(lamps[n] >= 2 for n in ("Rich", "Weed", "Antique", "StripClub_Hull", "GuardShip")))
    # F7-07 (4404659) merged the club's four lights into one (StagePink)
    T.check("client: the club's dancer, bartender, disco ball and its light sail with it",
            all(any(w in x for x in club) for w in ("Dancer", "Bartender", "DiscoBall", "Interior", "Gangplank"))
            and sum(1 for x in club if "Light_" in x) >= 1)
    now = rel(1)
    drift = max(abs(now[n][a] - S["rel_moving"][n].get(a, -999)) for n in now if n != "GuardShip" for a in now[n])
    T.check("client: riders keep their place on the deck while sailing (max %d cm)" % drift, drift <= 5)


def c_gone():
    vs = voyages(1)
    shown = [a.get_name() for n, o in vs.items() if n != "GuardShip" for a in o.voyage.get_boat_actors() if not a.get_editor_property("hidden")]
    T.check("client: the boats have sailed off, hull and riders hidden %s" % shown[:5], not shown)


def s_leave():
    for o in T.actors(0, unreal.PirateBoatBase):
        o.voyage.start_leave()


def c_leave_wake():
    vs = voyages(1)
    n = {x: vs[x].voyage.get_active_wake_puffs() for x in vs if x != "GuardShip"}
    T.check("client: the boats pulling away leave foam too %s" % n, all(v >= 2 for v in n.values()))
    w = vs["Weed"].voyage.get_lead_boat_actor().get_actor_location()
    T.capture(1, w + V(-2500, -1500, 1500), w, "departure_wake_weed")


T.run("f5_12_boat_routes", [(3.0, s_berths), (1.0, c_routes), (0.2, c_sweep), (0.1, c_pairs), (0.2, s_arrive), (6.0, c_wake), (13.0, c_docked), (0.1, c_riders),
                            (0.2, s_leave), (5.0, c_leave_wake), (12.0, c_gone)])
