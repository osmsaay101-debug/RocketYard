"""
G-126: the smoke in the dorm's yard at several moments, by day and by night, without opening the game. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_smoke_g126.py out=<folder> [only=full,ring] [when=day,night,morning] [time=1] [order=1] [lights=1] [wide=1920] [eye=x,y,z to=x,y,z]"

The puffs move here as ARYSmokeField moves them (speed lost by drag, lifted by rise, 60 steps a second), with the numbers below. Shade is blacker here than in the game: the sky's light is missing. time=1 measures 60 puffs close to the eye.
"""
import json
import math
import random
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R, M, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
SMOKE = "/Game/Art/VFX/Smoke"

# ---- the numbers (cm, s); (a, b) = by chance between them; "small" is the weakest draw, "full" the strongest, anything between them is between them
mix = lambda a, b, f: a + (b - a) * f
BLOW = {  # small, full
    "seconds": (0.36, 0.70), "rate": (20.0, 46.0),
    # the cloud, and every fourth puff is a thick one in the middle of the stream
    "speed": ((75, 135), (130, 270)), "cone": (7.0, 12.0), "drag": 2.1, "rise": 6.0, "waver": 4.0,
    "size": (4.0, 6.0), "end": ((28, 42), (62, 100)), "life": ((1.5, 2.3), (2.6, 4.0)), "opacity": (0.34, 0.46),
    "core": {"every": 4, "speed": 1.1, "end": 0.6, "life": 0.55, "opacity": 1.3},
}
RING = {"puffs": 18, "radius": 2.6, "forward": 92.0, "outward": 9.5, "drag": 0.55, "rise": 1.2, "size": 3.8, "end": 12.5, "stretch": 1.45, "life": (2.5, 2.9), "opacity": 0.80, "roll": 1.35, "roll_turns": -0.55}      # minus: its inside runs forward, its outside back
COUGH = {"bursts": (0.0, 0.26, 0.52), "puffs": 7, "speed": (70, 180), "cone": 22.0, "down": 0.22, "drag": 3.0, "rise": 8.0, "waver": 3.0, "size": 4.0, "end": (18, 34), "life": (0.9, 1.6), "opacity": 0.50}
# every piece takes its place in the same wave (phase = its birth * "wave") and leans as the wave does there, so they stay one thread; two of three have the calm picture 12
THREAD = {"every": 0.15, "speed": 15.0, "drag": 0.35, "rise": 4.0, "waver": 2.4, "wave": 5.4, "size": 1.7, "end": 5.2, "stretch": 2.1, "life": (2.1, 2.3), "opacity": 0.55}
THREAD_OF_OTHERS = dict(THREAD, every=0.22, size=2.6, end=9.0, opacity=0.75)    # from some metres away the thin one is not seen
TINT = (0.80, 0.80, 0.82)
CLOUDS, THICK, STRANDS, THREADS = (0, 7), (8, 9), (10, 11), (12, 15)


def say(m):
    unreal.log_warning("VV [G126] " + m)


def fade(old):
    """opacity over a puff's life"""
    return min(1.0, old / 0.06) * (1.0 - old) ** 0.8


class Puff:
    def __init__(self, at, speed, look, size, end, life, opacity, drag, rise, waver=0.0, stretch=1.0, along=None, orbit=None):
        self.at, self.speed, self.look, self.size, self.end, self.life, self.opacity = V(*at.to_tuple()), V(*speed.to_tuple()), random.randint(*look), size, end, life, opacity
        self.drag, self.rise, self.waver, self.stretch, self.along, self.orbit, self.age = drag, rise, waver, stretch, along, orbit, 0.0
        self.roll, self.spin, self.phase = random.uniform(0, math.tau), random.uniform(-0.5, 0.5), random.uniform(0, math.tau)

    def move(self, dt):
        self.age += dt
        k = math.exp(-self.drag * dt)
        self.speed = V(self.speed.x * k, self.speed.y * k, self.speed.z * k + self.rise * dt)
        self.at += self.speed * dt

    def place(self, eye, up):
        """-> transform, custom data"""
        old = self.age / self.life
        size = (self.size + (self.end - self.size) * (1 - (1 - old) ** 2)) / 100
        at = V(*self.at.to_tuple())
        if self.orbit:                                       # a ring turns inside out: its pieces run round its core
            out, way, far, start, turns = self.orbit
            a = start + math.tau * turns * self.age
            at += (out * math.cos(a) + way * math.sin(a)) * (far * (0.4 + old))
        to = (eye - at).normal()
        if self.along:                                       # its long side lies along that line, shorter where one looks along it
            side = M.cross_vector_vector(self.along, to)
            seen = max(side.length(), 0.35)
            q = M.make_rot_from_xz(to, self.along)
            scale = V(1, size, size * mix(1.0, self.stretch, seen))
        elif self.stretch > 1:
            a = self.phase + self.age * 2.6                  # the thread's own slope where this piece is
            lean = self.waver * (math.sin(a) / self.life + old * math.cos(a) * (2.6 - THREAD["wave"])) / max(self.speed.z, 5.0)
            q = M.make_rot_from_xz(to, V(0, 0, 1) + M.get_right_vector(M.make_rot_from_xz(to, V(0, 0, 1))) * lean)
            scale = V(1, size, size * self.stretch)
        else:
            q = M.make_rot_from_xz(to, M.rotate_angle_axis(up, math.degrees(self.roll + self.spin * self.age), to))
            scale = V(1, size, size)
        at += M.get_right_vector(q) * (self.waver * old * math.sin(self.phase + self.age * 2.6))
        return unreal.Transform(at, q, scale), (self.opacity * fade(old), float(self.look), old, *TINT)


def cone(way, degrees):
    return M.random_unit_vector_in_cone_in_degrees(way, degrees)


def blow(mouth, way, amount, t):
    """all puffs of one breath at the moment t"""
    b, out, dt, debt, n = BLOW, [], 1 / 60, 0.0, 0
    two = lambda k: tuple(mix(b[k][0][i], b[k][1][i], amount) for i in (0, 1))
    for f in range(int(t / dt)):
        for p in out:
            p.move(dt)
        if f * dt < mix(*b["seconds"], amount):
            debt += dt * mix(*b["rate"], amount)
        while debt >= 1:
            debt -= 1
            n += 1
            c = b["core"] if n % b["core"]["every"] == 0 else None
            g = lambda k: c[k] if c else 1.0
            out.append(Puff(mouth + way * random.uniform(0, 5), cone(way, mix(*b["cone"], amount) * (0.5 if c else 1)) * random.uniform(*two("speed")) * g("speed"), THICK if c else CLOUDS, mix(*b["size"], amount),
                            random.uniform(*two("end")) * g("end"), random.uniform(*two("life")) * g("life"), mix(*b["opacity"], amount) * g("opacity"), b["drag"], b["rise"], b["waver"]))
    return [p for p in out if p.age < p.life]


def ring(mouth, way, t):
    q, out = RING, []
    side = M.cross_vector_vector(V(0, 0, 1), way).normal()
    over = M.cross_vector_vector(way, side)
    for i in range(q["puffs"]):
        a = math.tau * i / q["puffs"]
        o = side * math.cos(a) + over * math.sin(a)
        tangent = side * -math.sin(a) + over * math.cos(a)
        out.append(Puff(mouth + way * 4 + o * q["radius"], way * q["forward"] + o * q["outward"], STRANDS, q["size"], q["end"], random.uniform(*q["life"]), q["opacity"], q["drag"], q["rise"], 0.0, q["stretch"], tangent,
                        (o, way, q["roll"], math.pi * (i % 2) + random.uniform(-.4, .4), q["roll_turns"])))
    for f in range(int(t * 60)):
        for p in out:
            p.move(1 / 60)
    return [p for p in out if p.age < p.life]


def cough(mouth, way, t):
    q, out = COUGH, []
    for start in q["bursts"]:
        for i in range(q["puffs"]):
            p = Puff(mouth, cone((way - V(0, 0, q["down"])).normal(), q["cone"]) * random.uniform(*q["speed"]), THICK if i % 3 == 0 else CLOUDS, q["size"], random.uniform(*q["end"]), random.uniform(*q["life"]), q["opacity"], q["drag"], q["rise"], q["waver"])
            left = t - start - 0.012 * i
            for f in range(int(left * 60)):
                p.move(1 / 60)
            if 0 < p.age < p.life:
                out.append(p)
    return out


def thread(tip, t, q=THREAD):
    out = []
    for k in range(int(t / q["every"])):                     # k = how many pieces have left after this one
        p = Puff(tip, V(0, 0, q["speed"]), THREADS if k % 3 == 0 else (12, 12), q["size"], q["end"], random.uniform(*q["life"]), q["opacity"], q["drag"], q["rise"], q["waver"], q["stretch"])
        p.phase = -k * q["every"] * q["wave"]
        for f in range(int(k * q["every"] * 60)):
            p.move(1 / 60)
        if p.age < p.life:
            out.append(p)
    return out


# ---- the scene
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sky = [a for a in EAS.get_all_level_actors() if isinstance(a, unreal.IslandAtmosphereController)][0]
field = EAS.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
field.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=sub.k2_gather_subobject_data_for_instance(field)[0], new_class=unreal.InstancedStaticMeshComponent))
quads = field.get_component_by_class(unreal.InstancedStaticMeshComponent)
quads.set_mobility(unreal.ComponentMobility.MOVABLE)
quads.set_static_mesh(unreal.load_asset(SMOKE + "/SM_SmokePuff"))
quads.set_editor_property("num_custom_data_floats", 6)
quads.set_cast_shadow(False)

cap = EAS.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
W = int(opt.get("wide", 1280))
rt = RL.create_render_target2d(world, W, W * 9 // 16, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def lay(puffs, eye, up, sort=True):
    if sort:
        puffs = sorted(puffs, key=lambda p: -(p.at - eye).length())
    quads.clear_instances()
    both = [p.place(eye, up) for p in puffs]
    quads.add_instances([t for t, _ in both], False, True)
    for i, (_, data) in enumerate(both):
        for k, v in enumerate(data):
            quads.set_custom_data_value(i, k, v, k == 5)


def camera(eye, at, fov, frames=12):
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, at), False, False)
    c.fov_angle = fov
    for _ in range(frames):
        c.capture_scene()


EYE, AHEAD = V(12450, -15350, 613), V(12250, -16450, 608)    # in the yard, the house before him
if "eye" in opt:
    EYE, AHEAD = (V(*(float(q) for q in opt[k].split(","))) for k in ("eye", "to"))
    camera(EYE, AHEAD, 90)                                   # the world answers traces only after it has been drawn
    hit = unreal.SystemLibrary.line_trace_single(world, EYE + V(0, 0, 100), EYE - V(0, 0, 2000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    if hit:
        EYE = V(EYE.x, EYE.y, hit.to_tuple()[4].z + 172)
        say("his eye is at %s" % [round(q) for q in EYE.to_tuple()])
for a in EAS.get_all_level_actors_of_class(unreal.Pawn) if hasattr(EAS, "get_all_level_actors_of_class") else unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Pawn):
    if (a.get_actor_location() - EYE).length() < 900:        # a guard has his post here
        a.set_is_temporarily_hidden_in_editor(True)
view = M.find_look_at_rotation(EYE, AHEAD)
F, S, U = M.get_forward_vector(view), M.get_right_vector(view), M.get_up_vector(view)
MOUTH, WAY = EYE + F * 17 + S * 0.5 - U * 8.5, (F - U * 0.04).normal()
TIP = EYE + F * 34 + S * 13 - U * 13                         # the cigarette rests in his right hand
# he smokes 4 m away, seen from his side; his lips are 165 cm above the ground
HE = EYE + F * 400 - U * 8
HIS = (S + V(0, 0, 0.06)).normal()
own = lambda f: (f, (EYE, AHEAD, 90))
far = lambda f: (f, (EYE, HE + S * 45 - V(0, 0, 25), 50))
SHOTS = {
    "small_a": own(lambda: blow(MOUTH, WAY, 0.0, 0.35)), "small_b": own(lambda: blow(MOUTH, WAY, 0.0, 0.9)),
    "full_a": own(lambda: blow(MOUTH, WAY, 1.0, 0.25)), "full_b": own(lambda: blow(MOUTH, WAY, 1.0, 0.7)), "full_c": own(lambda: blow(MOUTH, WAY, 1.0, 1.5)), "full_d": own(lambda: blow(MOUTH, WAY, 1.0, 2.5)),
    "ring_a": own(lambda: ring(MOUTH, WAY, 0.35)), "ring_b": own(lambda: ring(MOUTH, WAY, 1.0)), "ring_c": own(lambda: ring(MOUTH, WAY, 2.0)),
    "cough_a": own(lambda: cough(MOUTH, WAY, 0.40)), "cough_b": own(lambda: cough(MOUTH, WAY, 1.0)),
    "thread": own(lambda: thread(TIP, 6.0)),
    "far_full_a": far(lambda: blow(HE, HIS, 1.0, 0.6)), "far_full_b": far(lambda: blow(HE, HIS, 1.0, 1.6)), "far_ring": far(lambda: ring(HE, HIS, 0.9)), "far_thread": far(lambda: thread(HE + S * 14 - U * 55, 6.0, THREAD_OF_OTHERS)),
}
if "lights" in opt:                                          # what shines here
    for a in EAS.get_all_level_actors():
        for l in a.get_components_by_class(unreal.LocalLightComponent):
            d = (l.get_world_location() - EYE).length()
            if d < l.get_editor_property("attenuation_radius") + 200:
                k = l.get_editor_property("light_color")
                say("light %s %.0f cm away, reach %.0f, strength %.0f, colour %d %d %d, shadows %s, visible %s" % (a.get_actor_label(), d, l.get_editor_property("attenuation_radius"), l.get_editor_property("intensity"), k.r, k.g, k.b, l.get_editor_property("cast_shadows"), l.is_visible()))
PRESETS = {"day": "DAY_NOON", "morning": "DAY_MORNING", "evening": "EVENING_SUNSET", "night": "NIGHT_MOON"}
he = EAS.spawn_actor_from_class(unreal.SkeletalMeshActor, V(HE.x, HE.y, HE.z - 165) - HIS * 14, R(0, 0, M.make_rot_from_x(HIS).yaw - 90))
look = next(q for n, q in json.load(open(unreal.SystemLibrary.get_project_directory() + "Tools/UE5/looks_g50.json", encoding="utf8")).items() if n.startswith("Prisoner"))
he.skeletal_mesh_component.set_skinned_asset_and_update(unreal.load_asset("%s/SK_%s" % (look.get("folder", "/Game/Art/Characters/G50"), look["body"])))
unreal.AutomationLibrary.finish_loading_before_screenshot()
for when in opt.get("when", "day,night").split(","):
    sky.set_editor_property("preview_preset", getattr(unreal.IslandAtmospherePreset, PRESETS[when]))
    camera(EYE, AHEAD, 90)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    camera(EYE, AHEAD, 90, 40)                               # the eye gets used to the light
    for name, (make, (eye, at, fov)) in SHOTS.items():
        if "only" in opt and not any(name.startswith(w) for w in opt["only"].split(",")):
            continue
        random.seed(3)
        he.set_is_temporarily_hidden_in_editor(not name.startswith("far"))
        puffs = make()
        lay(puffs, eye, M.get_up_vector(M.find_look_at_rotation(eye, at)))
        camera(eye, at, fov)
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        camera(eye, at, fov, 14)
        RL.export_render_target(world, rt, opt["out"], "%s_%s.png" % (name, when))
        say("%s %s: %d puffs" % (name, when, len(puffs)))

if "order" in opt:                                           # do later instances lie over earlier ones?
    for first in (0, 1):
        quads.clear_instances()
        for i in range(2):
            red = (i == 0) == (first == 0)
            to = (EYE - (EYE + F * 90)).normal()
            quads.add_instances([unreal.Transform(EYE + F * (90 + i * 0.5) + S * (-8 if red else 8), M.make_rot_from_xz(to, U), V(1, .5, .5))], False, True)
            for k, v in enumerate((1.0, 8.0, 0.0, *((1, .1, .1) if red else (.1, .3, 1)))):
                quads.set_custom_data_value(i, k, v, True)
        camera(EYE, AHEAD, 60)
        RL.export_render_target(world, rt, opt["out"], "order_%s_laid_last.png" % ("blue" if first == 0 else "red"))

if "time" in opt:                                            # the same 60 puffs laid `times` times over each other: what they cost stands out from the noise of the machine
    he.set_is_temporarily_hidden_in_editor(True)
    random.seed(3)
    puffs, times = [], 20
    while len(puffs) < 60:                                   # two full breaths, one into the other: most of the picture is smoke
        puffs += blow(MOUTH, WAY, 1.0, random.uniform(0.6, 1.4))
    lay(puffs[:60], EYE, U)
    camera(EYE, AHEAD, 90, 20)
    if "out" in opt:
        RL.export_render_target(world, rt, opt["out"], "timed.png")
    lay(puffs[:60] * times, EYE, U)
    runs = {True: [], False: []}
    for turn in range(24):
        shown = turn % 2 == 0
        quads.set_visibility(shown)
        camera(EYE, AHEAD, 90, 6)
        RL.read_render_target_pixel(world, rt, 0, 0)
        s = time.perf_counter()
        for _ in range(12):
            c.capture_scene()
        RL.read_render_target_pixel(world, rt, 0, 0)
        runs[shown].append((time.perf_counter() - s) / 12 * 1000)
    a, b = sorted(runs[True]), sorted(runs[False])
    say("%d x %d: %d puffs %.2f ms, none %.2f ms (best runs), %.2f and %.2f (middle ones): 60 puffs cost %.2f .. %.2f ms" % (W, W * 9 // 16, 60 * times, a[0], b[0], a[6], b[6], (a[0] - b[0]) / times, (a[6] - b[6]) / times))
