"""G-169: finds the places where a prisoner could get below an island (read only, saves nothing).

The two islands are open shells: only their outside is a surface, and a line or a body goes through the back of it. This script lets a small
capsule run through every free place along the shore, under the piers, between the rocks and under water, and reports where it gets to the
wrong side of a shell.

    ryeditor.sh <worktree> pynull <full path>/find_island_gaps_g169.py out=<folder> area=dorm,main[,dormland,mainland][,rule]
                [r=20 hh=40 step=38 zstep=50] [box=x0,x1,y0,y1] [bare=1] [limit=<seconds for each area>]

  r, hh   radius and half height of the capsule (a prisoner: 34 and 88, crouched 55); smaller finds more, check what it finds with the real one
  ...land walks the whole island, not only its shore, with a crouched prisoner: finds holes in the ground, and rooms under the ground that are no
          mistake (the mine, the hall of the rocket): those have to be in DT_IslandSafety.Rooms or in a mine
  bare=1  without the sea floor that URYIslandSafety lays out when the level begins: what is open on the map itself
  rule    the other way round: every place on the whole map where a prisoner has room to stand and URYIslandSafety would call it "below the
          island"; what is no mine and no hole there is a false alarm

One JSON file each in the folder: gaps_dorm.json, gaps_main.json, rule.json
"""
import collections, json, os, sys, time
import unreal

ARG = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
R, HH, STEP, ZSTEP = float(ARG.get("r", 20)), float(ARG.get("hh", 40)), float(ARG.get("step", 38)), float(ARG.get("zstep", 50))
WATER = 65.0
DEEP = -300.0                                            # the middle of a diver gets no deeper (URYPrisonerMovementComponent::MaxDiveDepth)
SHELLS = ("SM_MainIsland_V2", "SM_Nature_Volcano", "SM_Nature_Seabed", "SM_DormIsland_Grass", "SM_DormIsland_Beach", "SM_DormIsland_Cliff_",
          "SM_DormIsland_Seabed")
SEABED = ("/Game/Art/DormIsland/SM_DormIsland_Seabed", "/Game/Art/MainIsland/Nature/SM_Nature_Seabed_Slope")
AREAS = {"main": (-12000, 6100, -17000, 15400), "dorm": (6200, 20000, -21600, -11300)}
BAND = float(ARG.get("band", 900))                       # this far out to sea from the last shell
LIMIT = float(ARG.get("limit", 240))
OUT = ARG["out"]
os.makedirs(OUT, exist_ok=True)


def say(text):
    unreal.log_warning("VV " + text)


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
unreal.AutomationLibrary.finish_loading_before_screenshot()    # the big meshes have no collision until they are built
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
places = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
V, SL = unreal.Vector, unreal.SystemLibrary
DT_NONE = unreal.DrawDebugTrace.NONE
if ARG.get("bare", "0") != "1":
    for path in SEABED:
        bed = places.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
        bed.static_mesh_component.set_static_mesh(unreal.load_asset(path))
ignore, shells, others = [], [], []
for a in places.get_all_level_actors():
    label = a.get_actor_label()
    if label.startswith("Dorm_Boat_") or label == "GuardShip":
        ignore.append(a)                                 # the ships come and go
    for m in a.get_components_by_class(unreal.StaticMeshComponent):
        name = m.static_mesh.get_name() if m.static_mesh else ""
        if name.startswith(SHELLS):
            o, e = SL.get_component_bounds(m)[:2]
            shells.append((name, m, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
        elif name:
            others.append((name, m))
say("shells: %d" % len(shells))
def crossings(x, y):
    """per shell: the heights of its surfaces that look up (seen from the sky) and of those that look down (an overhang, seen from below)"""
    out = []
    for name, m, ax, bx, ay, by, az, bz in shells:
        if x < ax or x > bx or y < ay or y > by:
            continue
        both = []
        for z, end, step in ((bz + 20.0, az - 20.0, -1.5), (az - 20.0, bz + 20.0, 1.5)):
            hs = []
            while len(hs) < 12 and (end - z) * step > 0:
                hit = m.line_trace_component(V(x, y, z), V(x, y, end), True, False, False)
                if not hit:
                    break
                hs.append(hit[0].z)
                z = hit[0].z + step
            both.append(hs)
        if both[0]:
            out.append((name, both[0], both[1]))
    return out


def inside(cross, z):
    for name, tops, unders in cross:
        if sum(1 for h in tops if h > z) > sum(1 for h in unders if h > z):
            return name
    return None


def free(x, y, z, r=R, hh=HH):
    return not SL.capsule_trace_single_by_profile(world, V(x, y, z), V(x, y, z + 0.5), r, hh, "Pawn", False, ignore, DT_NONE, True)


def goes(a, b, r=R, hh=HH):
    """the capsule gets from here to there. Only a sweep tells: in a shell's back there is nothing to touch, so just behind it every place is free"""
    return not SL.capsule_trace_single_by_profile(world, V(*a), V(*b), r, hh, "Pawn", False, ignore, DT_NONE, True)


def around(points):
    """the other meshes whose box these places are in, the smallest first: what kind of room this is"""
    found = {}
    for name, m in others:
        o, e = SL.get_component_bounds(m)[:2]
        n = sum(1 for p in points if abs(p[0] - o.x) <= e.x and abs(p[1] - o.y) <= e.y and abs(p[2] - o.z) <= e.z)
        if n:
            found[name] = (max(n, found.get(name, (0, 0))[0]), e.x * e.y * e.z)
    return [(k, v[0]) for k, v in sorted(found.items(), key=lambda kv: kv[1][1])][:4]


def gaps(area):
    land = area.endswith("land")
    X0, X1, Y0, Y1 = [float(v) for v in ARG["box"].split(",")] if "box" in ARG else AREAS[area.replace("land", "")]
    R, HH, STEP = (32.0, 55.0, 50.0) if land else (globals()["R"], globals()["HH"], globals()["STEP"])
    t0 = time.time()
    nx, ny = int((X1 - X0) / STEP) + 1, int((Y1 - Y0) / STEP) + 1
    coarse = 200.0                                        # a coarse picture first: where is the shore?
    cw, ch = int((X1 - X0) / coarse) + 2, int((Y1 - Y0) / coarse) + 2
    top = [[None] * cw for _ in range(ch)]
    for j in range(ch):
        for i in range(cw):
            hs = [h[0] for n, h, u in crossings(X0 + i * coarse, Y0 + j * coarse) if "Seabed" not in n]
            top[j][i] = max(hs) if hs else None
    reach = int(BAND / coarse) + 1
    wanted = [[False] * cw for _ in range(ch)]
    for j in range(ch):
        for i in range(cw):
            t = top[j][i]
            near = [top[q][p] for q in range(max(0, j - reach), min(ch, j + reach + 1)) for p in range(max(0, i - reach), min(cw, i + reach + 1))]
            sea = any(h is None or h < WATER for h in near)
            ground_near = any(h is not None for h in near)
            wanted[j][i] = t is not None and t > WATER - 120.0 if land else sea and ground_near
    say("coarse %d x %d in %.0f s, wanted %d" % (cw, ch, time.time() - t0, sum(map(sum, wanted))))

    cols, state, leaks, over = {}, {}, {}, []             # state: (i, j, k) -> 1 free outside, 2 free inside; what no neighbour gets to is not in it
    queue = collections.deque()
    for j in range(ch):
        for i in range(cw):
            if wanted[j][i]:                              # from every open water and from all the ground of the band
                t = top[j][i]
                x, y = X0 + i * coarse, Y0 + j * coarse
                if t is None and not unreal.SeaWaterLibrary.is_point_in_water(world, V(x, y, 0.0)):
                    continue                              # the hole that the mine makes in the ground
                for z in ([0.0] if t is None or t < -150.0 else [t + 110.0] if t > WATER else []):
                    n = (int(round((x - X0) / STEP)), int(round((y - Y0) / STEP)), int(round(z / ZSTEP)))
                    x, y, z = X0 + n[0] * STEP, Y0 + n[1] * STEP, n[2] * ZSTEP
                    if n not in state and not inside(crossings(x, y), z) and free(x, y, z, R, HH):
                        state[n] = 1
                        queue.append(n)
    seeds, tests = len(queue), 0
    while queue and time.time() - t0 < LIMIT:
        i, j, k = queue.popleft()
        for di, dj, dk in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            n = (i + di, j + dj, k + dk)
            if n in state:
                continue
            a, b, c = n
            if a < 0 or b < 0 or a >= nx or b >= ny:
                continue
            x, y, z = X0 + a * STEP, Y0 + b * STEP, c * ZSTEP
            if z < DEEP or not wanted[int(round((y - Y0) / coarse))][int(round((x - X0) / coarse))]:
                continue
            col = cols.get((a, b))
            if col is None:
                cr = crossings(x, y)
                up = [h[0] for m, h, u in cr if "Seabed" not in m]
                col = cols[(a, b)] = (cr, max(max(up) if up else WATER, WATER) + 170.0)
            if z > col[1]:
                continue
            tests += 1
            if not goes((X0 + i * STEP, Y0 + j * STEP, k * ZSTEP), (x, y, z), R, HH):
                continue
            shell = inside(col[0], z)
            if shell:
                state[n] = 2
                leaks[n] = (shell, (i, j, k))
                continue
            state[n] = 1
            if any(h > z + HH for m, hs, u in col[0] for h in hs):
                over.append((round(x), round(y), round(z)))
            queue.append(n)

    groups, seen = [], set()                              # leaks that touch each other are one gap
    for n in leaks:
        if n in seen:
            continue
        todo, g = [n], []
        seen.add(n)
        while todo:
            q = todo.pop()
            g.append(q)
            for d in ((a, b, c) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2) for c in (-2, -1, 0, 1, 2)):
                p = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                if p in leaks and p not in seen:
                    seen.add(p)
                    todo.append(p)
        groups.append(g)
    groups.sort(key=len, reverse=True)

    def at(q):
        return [round(X0 + q[0] * STEP), round(Y0 + q[1] * STEP), round(q[2] * ZSTEP)]

    def real(g):
        """the prisoner's own capsule, standing or crouched, goes in somewhere: from a little before the mouth of the gap to a little behind it"""
        for hh in (88.0, 55.0):
            for q in g:
                p, o = at(q), at(leaks[q][1])
                d = [p[a] - o[a] for a in range(3)]
                for side in ((0, 0, 0), (12, 0, 0), (-12, 0, 0), (0, 12, 0), (0, -12, 0), (0, 0, 15), (0, 0, -15)):
                    a = [o[e] - 0.5 * d[e] + side[e] for e in range(3)]
                    b = [p[e] + 0.8 * d[e] + side[e] for e in range(3)]
                    if free(*a, 34.0, hh) and goes(a, b, 34.0, hh) and inside(crossings(b[0], b[1]), b[2]):
                        return hh
        return 0
    res = {"area": area, "r": R, "hh": HH, "step": STEP, "visited": len(state), "free": sum(1 for v in state.values() if v == 1), "done": not queue, "seconds": round(time.time() - t0),
           "leaks": [{"n": len(g), "real": real(g), "shell": collections.Counter(leaks[q][0] for q in g).most_common(3), "lo": [min(at(q)[a] for q in g) for a in range(3)],
                      "hi": [max(at(q)[a] for q in g) for a in range(3)], "some": [at(q) for q in g[:: max(1, len(g) // 60)]],
                      "from": [at(leaks[q][1]) for q in g[:: max(1, len(g) // 60)]], "in": around([at(q) for q in g[:: max(1, len(g) // 60)]])} for g in groups],
           "overhang": over[:: max(1, len(over) // 400)], "overhang_n": len(over), "top": top, "coarse": coarse, "x0": X0, "y0": Y0}
    json.dump(res, open(os.path.join(OUT, "gaps_%s.json" % area), "w"))
    say("%s: %d starts, %d cells visited, %d free, %d tests, finished %s, %.0f s; overhang cells %d" % (area, seeds, len(state), res["free"], tests, not queue, time.time() - t0, len(over)))
    for g in res["leaks"][:70]:
        say("gap n %d real %s %s from %s to %s in %s" % (g["n"], g["real"], g["shell"], g["lo"], g["hi"], g["in"]))
    say("gaps in %s: %d" % (area, len(groups)))


def rule():
    t0, step, found, stands = time.time(), 150.0, [], 0
    for X0, X1, Y0, Y1 in AREAS.values():
        y = Y0
        while y < Y1:
            x = X0
            while x < X1:
                cr = crossings(x, y)
                z, low = 4300.0, -600.0
                n = 0
                while cr and z > low and n < 40:
                    n += 1
                    hit = SL.line_trace_single_by_profile(world, V(x, y, z), V(x, y, low), "Pawn", False, ignore, DT_NONE, True)
                    if not hit:
                        break
                    h = hit.to_tuple()                    # as BreakHitResult: 1 initial overlap, 5 impact point, 7 its normal, 9 actor, 10 component
                    if h[1]:
                        z -= 25.0
                        continue
                    at = h[5].z
                    z = at - 3.0
                    if h[7].z > 0.7 and free(x, y, at + 92.0, 34.0, 88.0):
                        stands += 1
                        shell = inside(cr, at + 88.0 + 20.0)
                        if shell:
                            c = h[10]
                            mesh = c.static_mesh.get_name() if isinstance(c, unreal.StaticMeshComponent) and c.static_mesh else str(c.get_name()) if c else "?"
                            found.append((round(x), round(y), round(at), shell, mesh, h[9].get_actor_label() if h[9] else "?"))
                x += step
            y += step
    json.dump({"found": found, "stands": stands}, open(os.path.join(OUT, "rule.json"), "w"))
    say("rule: %d places to stand, %d of them below a shell, %.0f s" % (stands, len(found), time.time() - t0))
    by = collections.defaultdict(list)
    for f in found:
        by[(f[3], f[4])].append(f)
    for (shell, mesh), g in sorted(by.items(), key=lambda kv: -len(kv[1]))[:50]:
        say("below %s on %s: %d, x %d..%d y %d..%d z %d..%d" % (shell, mesh, len(g), min(f[0] for f in g), max(f[0] for f in g), min(f[1] for f in g), max(f[1] for f in g),
                                                               min(f[2] for f in g), max(f[2] for f in g)))


for what in ARG.get("area", "dorm,main,rule").split(","):
    if what == "rule":
        rule()
    else:
        gaps(what)
