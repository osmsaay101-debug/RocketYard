# G-285 - plays the real game (-game, without a window) step by step: play.sh sends a piece of Python, it runs in the game and answers.
# The prisoner is moved like a player moves: his view is turned, he walks on his own legs along the ground, keys are pressed.
import io, math, os, sys, traceback, contextlib, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
IO = os.path.join(ROOT, "Saved", "Play", os.environ.get("RYPLAY", "host"))
os.makedirs(IO, exist_ok=True)
V, R, GS, M, L = unreal.Vector, unreal.Rotator, unreal.GameplayStatics, unreal.MathLibrary, unreal.RYTestLibrary
CMD, OUT = os.path.join(IO, "cmd.py"), os.path.join(IO, "out.txt")
ST = {"gen": None, "buf": None, "t": 0.0, "dt": 0.0, "n": 0}


def world():
    for w in unreal.ObjectIterator(unreal.World):
        if not w.get_name().startswith("Default__") and GS.get_player_controller(w, 0):
            return w
    return None


def pc():
    return GS.get_player_controller(world(), 0)


def me():
    return pc().get_controlled_pawn()


def at():
    return me().get_actor_location()


def con(c):
    unreal.SystemLibrary.execute_console_command(world(), c)


def actors(cls):
    return list(GS.get_all_actors_of_class(world(), cls))


def near(cls, r=1e9):
    """What stands round him, the nearest first: (cm, actor)"""
    a = [((x.get_actor_location() - at()).length(), x) for x in actors(cls)]
    return sorted([x for x in a if x[0] < r], key=lambda x: x[0])


def shot(name):
    f = os.path.join(IO, name + ".png").replace("\\", "/")
    if os.path.exists(f):
        os.remove(f)
    con('Shot showui filename="%s" -nosuffix' % f)
    for _ in range(12):
        yield
    print("shot", f, os.path.exists(f))


def texts():
    """Every text that is on the screen now"""
    out = []
    for w in unreal.ObjectIterator(unreal.TextBlock):
        try:
            if w.is_visible() and w.get_world() and w.get_paint_space_geometry():
                p, ok = w, True
                while p:
                    ok = ok and p.is_visible()
                    p = p.get_parent()
                t = str(w.get_text()).strip()
                if ok and t:
                    out.append(w.get_name() + ": " + t.replace("\n", " / "))
        except Exception:
            pass
    return out


def buttons():
    return [b for b in unreal.ObjectIterator(unreal.Button) if b.get_world() and not b.get_name().startswith("Default__") and b.is_visible()]


def click(name):
    b = [x for x in buttons() if x.get_name() == name]
    print("click", name, len(b))
    if b:
        L.click_later(b[-1])


def key(k):
    L.press_game_key(pc(), k)


def use():
    L.press_use_key(me().get_component_by_class(unreal.COMP_PrisonerInteraction))


def look(p):
    eye = pc().get_editor_property("player_camera_manager").get_camera_location()
    pc().set_control_rotation(M.find_look_at_rotation(eye, p))


def turn(p, rate=240.0):
    """Turns the view smoothly"""
    for _ in range(600):
        eye = pc().get_editor_property("player_camera_manager").get_camera_location()
        a, b = pc().get_control_rotation(), M.find_look_at_rotation(eye, p)
        dy, dp = (b.yaw - a.yaw + 180) % 360 - 180, (b.pitch - a.pitch + 180) % 360 - 180
        k = rate * ST["dt"]
        if abs(dy) + abs(dp) < 1.0:
            break
        pc().set_control_rotation(R(roll=0, pitch=a.pitch + max(-k, min(k, dp)), yaw=a.yaw + max(-k, min(k, dy))))
        yield


def wait(s):
    t = GS.get_time_seconds(world()) + s
    while GS.get_time_seconds(world()) < t:
        yield


def go(target, reach=120.0, limit=60.0, near_z=True):
    """Walks along the navigation path like a player; gives up after 4 s without getting nearer"""
    t0 = GS.get_time_seconds(world())
    path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), at(), target)
    pts = list(path.path_points)[1:] if path and path.is_valid() and len(path.path_points) > 1 else [target]
    if (pts[-1] - target).length_squared() > 250 ** 2:
        pts.append(target)
    n0, best, since = len(pts), 1e9, t0
    while pts:
        p, now = at(), GS.get_time_seconds(world())
        d = V(pts[0].x - p.x, pts[0].y - p.y, 0)
        if d.length() < (reach if len(pts) == 1 else 70):
            pts.pop(0)
            best, since = 1e9, now
            continue
        if d.length() < best - 15:
            best, since = d.length(), now
        if now - since > 2.5 and now - since < 2.5 + ST["dt"] * 1.5:
            me().jump()
        if now - since > 4 or now - t0 > limit:
            print("STUCK at %.0f %.0f %.0f, %.0f cm short, %d of %d points left" % (p.x, p.y, p.z, d.length(), len(pts), n0))
            return
        yaw, a, k = math.degrees(math.atan2(d.y, d.x)), pc().get_control_rotation(), 300 * ST["dt"]
        dy, ap = (yaw - a.yaw + 180) % 360 - 180, (a.pitch + 180) % 360 - 180
        pc().set_control_rotation(R(roll=0, pitch=ap - max(-90 * ST["dt"], min(90 * ST["dt"], ap + 5)), yaw=a.yaw + max(-k, min(k, dy))))
        me().add_movement_input(d.normal(), 1.0)
        yield


def prompt():
    c = me().get_component_by_class(unreal.COMP_PrisonerInteraction)
    return [t for t in texts() if "[" in t or "rompt" in t]


def state():
    g = GS.get_game_state(world())
    for n in ("current_day", "current_phase", "phase_time_remaining", "shared_vault_coins"):
        try:
            print(n, g.get_editor_property(n))
        except Exception:
            pass


def do(*gens):
    def run():
        for g in gens:
            if hasattr(g, "__next__"):
                yield from g
            elif callable(g):
                r = g()
                if hasattr(r, "__next__"):
                    yield from r
    ST["gen"] = run()


ROADS = {
    "main road": [(3200, -13560), (1800, -13000), (200, -11500), (-450, -10800), (-1500, -10500), (-3600, -10400), (-5600, -10200)],
    "north road": [(-1500, -10500), (-1650, -8000), (-1750, -5600), (-1800, -3200), (-1800, 0)],
}


def tuk():
    return actors(unreal.Tuktuk)[0]


def drive(pts, limit=90):
    """Drives the tuktuk along the points like a player: gas on the straights, slow in the bends, backs away when it hits something"""
    t, t0, back, slow, i, bumps = tuk(), GS.get_time_seconds(world()), 0.0, 0.0, 0, 0
    while i < len(pts):
        now, p, r = GS.get_time_seconds(world()), t.get_actor_location(), t.get_actor_rotation()
        x, y = pts[i]
        if math.hypot(x - p.x, y - p.y) < 220:
            i += 1
            continue
        err = (math.degrees(math.atan2(y - p.y, x - p.x)) - r.yaw + 180) % 360 - 180
        if slow > 0.8:
            slow, back, bumps = 0.0, now + 1.6, bumps + 1
        turn_ = max(-1, min(1, err / 14))
        s = t.get_speed()
        if now < back:
            t.add_local_wish(unreal.Vector2D(1.0 if turn_ <= 0 else -1.0, -1.0))
        else:
            t.add_local_wish(unreal.Vector2D(turn_, 1.0 if abs(err) < 10 or s < 460 else -1.0 if s > 540 else 0.0))
        slow = slow + ST["dt"] if abs(s) < 60 and now - t0 > 1.5 and now > back else 0.0
        if bumps > 4 or now - t0 > limit:
            print("TUKTUK STUCK at", p, "point", i, "of", len(pts))
            return
        yield
    print("drove for %.0f s, bumps %d, at %.0f %.0f" % (GS.get_time_seconds(world()) - t0, bumps, t.get_actor_location().x, t.get_actor_location().y))


ACT = dict(Move=0, Look=1, Jump=2, E=3, F=4, Pick=5, Axe=6, Rod=7, Vacuum=8, Saw=9, Net=10, Hands=11, Lamp=12, LMB=13, Cam=14, Shift=15, Ctrl=16, Tab=17)
HELD = {}


def action(n):
    if ST.get("acts_of") != me().get_name():
        ST["acts"] = {int(a.get_name().split("_")[-1]) - 0: a for a in unreal.ObjectIterator(unreal.InputAction) if a.get_outer() == me()}
        ST["acts_of"], ST["acts0"] = me().get_name(), min(ST["acts"])
    return ST["acts"][ST["acts0"] + ACT[n]]


def inject(n, x=1.0, y=0.0):
    s = [s for s in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem) if not s.get_name().startswith("Default__")][0]
    s.inject_input_vector_for_action(action(n), V(x, y, 0), [], [])


def hold(n):
    """Holds a key down until let() is called"""
    HELD[n] = 1


def let(n):
    HELD.pop(n, None)


def tap(n, s=0.08):
    hold(n)
    yield from wait(s)
    let(n)
    yield


def mouse(dx, dy, s=0.3):
    """Moves the mouse by dx, dy in s seconds (dy up)"""
    done = 0.0
    while done < s:
        k = min(ST["dt"], s - done) / s
        done += ST["dt"]
        inject("Look", dx * k, dy * k)
        yield


def held_tick():
    for n in list(HELD):
        inject(n)


NS = globals()


def finish():
    with open(OUT + ".tmp", "w", encoding="utf-8") as f:
        f.write(ST["buf"].getvalue())
    os.replace(OUT + ".tmp", OUT)
    ST["buf"] = None


def tick(dt):
    ST["dt"] = min(0.1, GS.get_world_delta_seconds(world()) if world() else dt)
    if HELD and world() and me():
        held_tick()
    if ST["buf"] is None and os.path.exists(CMD):
        try:
            code = open(CMD, encoding="utf-8").read()
            os.remove(CMD)
        except OSError:
            return
        ST["buf"], ST["gen"] = io.StringIO(), None
        with contextlib.redirect_stdout(ST["buf"]):
            try:
                exec(compile(code, "cmd", "exec"), NS)
            except Exception:
                traceback.print_exc(file=ST["buf"])
        if ST["gen"] is None:
            finish()
    elif ST["gen"] is not None:
        with contextlib.redirect_stdout(ST["buf"]):
            try:
                next(ST["gen"])
                return
            except StopIteration:
                pass
            except Exception:
                traceback.print_exc(file=ST["buf"])
        ST["gen"] = None
        finish()


unreal.register_slate_post_tick_callback(tick)
unreal.log("RYPLAY ready " + IO)
