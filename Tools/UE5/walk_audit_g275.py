# Rocket Yard - G-275: walks over everything a player can reach and compares what is seen with what stops them.
# Runs in the real game (python driver, no window):
#   UnrealEditor-Cmd.exe RocketYard.uproject /Game/Maps/Main/Map_Island_Main -game -nullrhi -unattended -nosteam "-ExecCmds=py <this file>"
# 1. From the player starts and the people of the island a body-sized capsule spreads out in steps of STEP (real collision).
# 2. From the reached places rays go out at knee, belly and eye height: once against the collision, once against the seen triangles.
#    Seen before stopped = one walks into it ("through"); stopped before seen = an invisible wall ("air").
# People, balls and other loose things are left out; plants show up as "through" and are meant to be walked through.
# Writes Saved/WalkAudit/walk<TAG>.json
import unreal, time, os, json, math, collections
G = unreal.GameplayStatics; V = unreal.Vector; SL = unreal.SystemLibrary; C = unreal.CollisionChannel; R = unreal.CollisionResponseType
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "WalkAudit/"; os.makedirs(OUT, exist_ok=True)
TAG = os.environ.get("WALK_TAG", "")
STEP, RAD, HALF, UP, REACH, GAP, WAIT = 100.0, 30.0, 88.0, 46.0, 260.0, 20.0, 30.0
SEA, NEAR = 65.0, 12.0
if TAG == "_fine": STEP, GAP, NEAR = 50.0, 10.0, 7.0      # WALK_TAG=_fine: small faults too, takes some minutes
SKIP = ("Cave", "Mine", "Voxel", "Ship", "Boat", "RocketScaffold")   # G-261...G-270 and G-272 work on these
NONE = unreal.DrawDebugTrace.NONE
CAM = unreal.TraceTypeQuery.TRACE_TYPE_QUERY2

def W(): return unreal.find_object(None, "/Game/Maps/Main/Map_Island_Main.Map_Island_Main")
def log(s): unreal.log_warning("VV " + s)
def sweep(a, b, ign):
    h = SL.capsule_trace_single_by_profile(W(), a, b, RAD, HALF, "Pawn", False, ign, NONE, True)
    return h.to_tuple() if h else None
def ray(a, b, ign, seen):
    h = SL.line_trace_single(W(), a, b, CAM, True, ign, NONE, True) if seen else SL.line_trace_single_by_profile(W(), a, b, "Pawn", False, ign, NONE, True)
    return h.to_tuple() if h else None
# HitResult tuple: blocking, initial overlap, time, distance, location, impact point, normal, impact normal, phys mat, actor, component, bone, ..., item
def name_of(t):
    a, c = t[9], t[10]
    m = getattr(c, "static_mesh", None) if c else None
    return (a.get_class().get_name() if a else "?", m.get_name() if m else (c.get_name() if c else "?"), a.get_name() if a else "?", c.get_name() if c else "?")

def run():
    t0 = time.time(); w = W()
    pawns = list(G.get_all_actors_of_class(w, unreal.Pawn)); ign = pawns
    seeds = [a.get_actor_location() for a in list(G.get_all_actors_of_class(w, unreal.PlayerStart)) + pawns]
    for a in G.get_all_actors_of_class(w, unreal.Actor):
        if "Npc" in a.get_class().get_name() or "NPC" in a.get_class().get_name(): seeds.append(a.get_actor_location())
    seen, todo, spots = set(), collections.deque(), []
    def key(p): return (round(p.x / STEP), round(p.y / STEP), round(p.z / 120.0))
    def stand(x, y, z):
        h = sweep(V(x, y, z), V(x, y, z - 700.0), ign)
        if not h or h[1] or h[7].z < 0.69: return None
        return V(x, y, h[4].z)
    for s in seeds:
        p = stand(round(s.x / STEP) * STEP, round(s.y / STEP) * STEP, s.z + 60.0)
        if p and key(p) not in seen: seen.add(key(p)); todo.append(p); spots.append(p)
    log("seeds %d of %d" % (len(spots), len(seeds)))
    while todo and len(spots) < 200000:
        p = todo.popleft()
        for dx, dy in ((STEP, 0), (-STEP, 0), (0, STEP), (0, -STEP)):
            a = V(p.x, p.y, p.z + UP); b = V(p.x + dx, p.y + dy, p.z + UP)
            if (round(b.x / STEP), round(b.y / STEP), round(p.z / 120.0)) in seen: continue
            h = sweep(a, b, ign)
            if h: continue
            q = stand(b.x, b.y, b.z)
            if not q or q.z - HALF < SEA - 60.0: continue
            k = key(q)
            if k in seen: continue
            seen.add(k); todo.append(q); spots.append(q)
    log("reached %d places in %d s" % (len(spots), time.time() - t0))
    dirs = [(math.cos(i * math.pi / 6), math.sin(i * math.pi / 6)) for i in range(12)]
    use = [p for p in spots if (round(p.x / STEP) + round(p.y / STEP)) % 2 == 0]
    first = []
    for p in use:
        f = p.z - HALF
        for z in (30.0, 95.0, 160.0):
            a = V(p.x, p.y, f + z)
            for d in dirs: first.append(ray(a, V(a.x + d[0] * REACH, a.y + d[1] * REACH, a.z), ign, False))
    under = [ray(V(p.x, p.y, p.z), V(p.x, p.y, p.z - 400.0), ign, False) for p in spots]    # before anything below is switched on
    log("collision rays %d, %d s" % (len(first), time.time() - t0))
    n = 0
    for a in G.get_all_actors_of_class(w, unreal.Actor):
        for c in a.get_components_by_class(unreal.PrimitiveComponent):
            show = isinstance(c, unreal.StaticMeshComponent) and c.static_mesh and c.is_visible() and not c.get_editor_property("hidden_in_game") and not a.get_editor_property("hidden")
            if show and c.get_collision_enabled() in (unreal.CollisionEnabled.NO_COLLISION, unreal.CollisionEnabled.PHYSICS_ONLY): c.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY); c.set_collision_response_to_all_channels(R.ECR_IGNORE); n += 1
            c.set_collision_response_to_channel(C.ECC_CAMERA, R.ECR_BLOCK if show else R.ECR_IGNORE)
    log("shown without any collision: %d components" % n)
    groups = {}; i = 0
    def add(kind, h, g, z, p):
        nm = name_of(h)
        if any(k in nm[0] or k in nm[1] for k in SKIP): return
        e = groups.setdefault((kind,) + nm[:2], {"n": 0, "gap": [], "z": collections.Counter(), "at": {}})
        e["n"] += 1; e["gap"].append(min(g, 300)); e["z"][int(z)] += 1
        o = e["at"].setdefault(nm[2] + "." + nm[3], {"n": 0, "from": [round(p.x), round(p.y), round(p.z - HALF)], "hit": [round(h[5].x), round(h[5].y), round(h[5].z)]}); o["n"] += 1
    def near(q, look, d):                            # is there a counterpart within NEAR of the point? (a ray that grazes an edge is no fault)
        e = V(q.x + d[0], q.y + d[1], q.z)
        h = SL.sphere_trace_single(w, q, e, NEAR, CAM, True, ign, NONE, True) if look else SL.sphere_trace_single_by_profile(w, q, e, NEAR, "Pawn", False, ign, NONE, True)
        return h is not None
    def flick(a, b, c, p):                           # two seen faces in one plane fight for the picture
        o = ray(a, b, ign + [c[9]], True)
        if o and not o[1] and abs(o[3] - c[3]) < 0.12 and abs(o[6].x * c[6].x + o[6].y * c[6].y + o[6].z * c[6].z) > 0.999: add("flicker", c, 0, 0, p); add("flicker2", o, 0, 0, p)
    for p, s in zip(spots, under):                   # under the feet: stands in the air, or sunk
        a = V(p.x, p.y, p.z); b = V(p.x, p.y, p.z - 400.0)
        c = ray(a, b, ign, True)
        if not s or s[1] or (c and c[1]): continue
        dc = c[3] if c else 400.0
        if c: flick(a, b, c, p)
        if dc - s[3] > 7: add("float", s, dc - s[3], 0, p)
        elif s[3] - dc > 7: add("sunk", c, s[3] - dc, 0, p)
    for p in use:
        f = p.z - HALF
        for z in (30.0, 95.0, 160.0):
            a = V(p.x, p.y, f + z)
            for d in dirs:
                s = first[i]; i += 1
                c = ray(a, V(a.x + d[0] * REACH, a.y + d[1] * REACH, a.z), ign, True)
                if c and not c[1] and d in (dirs[0], dirs[3], dirs[6], dirs[9]): flick(a, V(a.x + d[0] * REACH, a.y + d[1] * REACH, a.z), c, p)
                ds = s[3] if s else 999.0; dc = c[3] if c else 999.0
                if s and s[1] or c and c[1]: continue
                if dc < REACH - 30 and ds - dc > GAP: kind, h, g = "through", c, ds - dc
                elif ds < REACH - 30 and dc - ds > GAP: kind, h, g = "air", s, dc - ds
                else: continue
                if near(h[5], kind == "air", d): continue
                add(kind, h, g, z, p)
    rows = []
    for k, e in sorted(groups.items(), key=lambda kv: -kv[1]["n"]):
        g = sorted(e["gap"]); at = sorted(e["at"].items(), key=lambda kv: -kv[1]["n"])
        rows.append({"kind": k[0], "class": k[1], "mesh": k[2], "n": e["n"], "gap": round(g[len(g) // 2]), "z": dict(e["z"]), "parts": len(at), "at": [[n_, o] for n_, o in at[:12]]})
    folk = {}
    for a in G.get_all_actors_of_class(w, unreal.Actor):
        for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
            m = c.get_skeletal_mesh_asset()
            if not m or not c.is_visible() or a.get_editor_property("hidden"): continue
            solid = [x.get_name() for x in a.get_components_by_class(unreal.PrimitiveComponent) if x.get_collision_enabled() in (unreal.CollisionEnabled.QUERY_ONLY, unreal.CollisionEnabled.QUERY_AND_PHYSICS) and x.get_collision_response_to_channel(C.ECC_PAWN) == R.ECR_BLOCK]
            if not solid: folk.setdefault(a.get_class().get_name() + " " + m.get_name(), []).append(a.get_name())
    log("bodies that stop nobody: " + str({k: len(v) for k, v in folk.items()}))
    json.dump({"folk": folk, "places": len(spots), "rows": rows, "spots": [[round(p.x), round(p.y), round(p.z - HALF)] for p in spots]}, open(OUT + "walk%s.json" % TAG, "w"))
    log("DONE %d groups, %d s" % (len(rows), time.time() - t0))

st = {"t": time.time(), "d": False}
def tick(dt):
    if st["d"] or time.time() - st["t"] < WAIT: return
    st["d"] = True
    try: run()
    except Exception as x:
        import traceback; log("FAILED " + traceback.format_exc().replace("\n", " | "))
    SL.execute_console_command(W(), "quit")
unreal.register_slate_post_tick_callback(tick)
