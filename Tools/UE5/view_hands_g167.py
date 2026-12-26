"""
G-167: the prisoner's own hands and arms through his own eyes, in every situation there is. Saves nothing but the pictures and the measurements.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering
      -script="Tools/UE5/view_hands_g167.py out=C:/... [only=empty,tools,...] [who=long,tee,...] [fov=90] [w=1920] [h=1080] [shots=0] [names=part,part]"

The pictures of a case are called <who>_<case>.png, the measurements go to <out>/hands.json (URYTestLibrary::OwnHandsReport says what they are).
Faults the numbers show by themselves are printed: "VV ! ...". A still picture may lack the morphs of a body shape (the graphics card gets them once).
"""
import json
import os
import sys

import unreal

opt = dict(a.split("=", 1) if "=" in a else (a, "1") for a in sys.argv[1:])
ROOT = unreal.SystemLibrary.get_project_directory()
OUT = opt.get("out", ROOT + "Saved/G167")
TUNES = [s for s in opt.get("tune", "").split(",") if s]                   # files with "name x,y,z" in each line: other numbers (ry.HandTune); with several files one round of pictures each
TAG = ""
ONLY = [s for s in opt.get("only", "").split(",") if s]
NAMES = [s for s in opt.get("names", "").split(",") if s]
SHOTS, FOV = opt.get("shots", "1") != "0", float(opt.get("fov", 90))
W, H = int(opt.get("w", 1920)), int(opt.get("h", 1080))
V, R, X, RL, M = unreal.Vector, unreal.Rotator, unreal.Transform, unreal.RenderingLibrary, unreal.MathLibrary
T = unreal.RYTestLibrary
CONF = json.load(open(ROOT + "Tools/UE5/avatar_g161.json", encoding="utf8"))
if not opt.get("map"):
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
else:
    unreal.EditorLoadingAndSavingUtils.load_map(opt["map"])
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
CUBE, BALL, ROD = (unreal.load_asset("/Engine/BasicShapes/" + n) for n in ("Cube", "Sphere", "Cylinder"))
os.makedirs(OUT, exist_ok=True)
found = {}


def say(m):
    unreal.log_warning("VV " + m)


# ---------------------------------------------------------------------------------------------------- looks
def look(top, **shapes):
    q = json.loads(json.dumps(CONF["presets"]["Prisoner_4"]))
    q["parts"] = [p for p in q["parts"] if not p.startswith("Top_")] + ([top] if top else [])
    q["shapes"] = shapes
    return q


WHO = dict(long=look("Top_Jumpsuit"), tee=look("Top_PrisonTee"), bare=look("Top_TankTop"), puffer=look("Top_Quilted"), hoodie=look("Top_Sweatshirt"), shirt=look("Top_Chambray"), striped=look("Top_StripedShirt"),
           overalls=look("Top_WorkBib"), thin=look("Top_TankTop", Weight=-1.), burly=look("Top_TankTop", Weight=.6, Bulk=1.), burlylong=look("Top_Quilted", Weight=.6, Bulk=1.))


def row(q):
    r = unreal.RYAvatarPresetRow()
    e = lambda cls, n: getattr(cls, "".join("_" + c if c.isupper() and i else c for i, c in enumerate(n)).upper())
    r.set_editor_property("parts", [unreal.Name(p) for p in q.get("parts", [])])
    r.set_editor_property("shapes", {e(unreal.RYAvatarShape, k): v for k, v in q.get("shapes", {}).items()})
    r.set_editor_property("colors", {e(unreal.RYAvatarColor, k): unreal.Name(v) for k, v in q.get("colors", {}).items()})
    return r


# ---------------------------------------------------------------------------------------------------- a room, a camera
def lamp(at, power, color, shadow=False):
    c = A.spawn_actor_from_class(unreal.PointLight, at).point_light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property("use_inverse_squared_falloff", False)
    c.set_attenuation_radius(3000)
    c.set_intensity(power)
    c.set_light_color(unreal.LinearColor(*color))
    c.set_cast_shadows(shadow)


def block(mesh, at, size, rot=None, color=None):
    """size: half extents in cm"""
    a = A.spawn_actor_from_class(unreal.StaticMeshActor, at, rot or R(0, 0, 0))
    a.set_mobility(unreal.ComponentMobility.MOVABLE)
    a.static_mesh_component.set_static_mesh(mesh)
    a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    a.set_actor_scale3d(size if mesh not in (CUBE, BALL, ROD) else V(size.x / 50, size.y / 50, size.z / 50))
    if color:
        m = a.static_mesh_component.create_dynamic_material_instance(0, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
        m.set_vector_parameter_value("Color", unreal.LinearColor(*color))
    return a


if not opt.get("map"):
    block(CUBE, V(0, 0, -5), V(3000, 3000, 5), color=(.17, .15, .12, 1))
    for i in range(4):
        way = M.get_forward_vector(R(0, 0, 90 * i))
        block(CUBE, way * 1200 + V(0, 0, 500), V(5, 1300, 500), R(0, 0, 90 * i), color=(.13, .18, .22, 1))
    lamp(V(-120, -330, 520), 4.4, (1, .95, .88), True)
    lamp(V(420, 560, 420), 2.4, (.80, .89, 1))
    lamp(V(-260, 160, 190), 1.9, (.95, .97, 1))
    lamp(V(0, 0, 900), .9, (1, 1, 1))
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, W, H, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB, unreal.LinearColor(.12, .125, .13, 1))
c.texture_target, c.fov_angle = rt, FOV
pp = c.get_editor_property("post_process_settings")
for k, v in (("auto_exposure_min_brightness", float(opt.get("ev", 1.3))), ("auto_exposure_max_brightness", float(opt.get("ev", 1.3)))):     # every picture as bright as the last one
    pp.set_editor_property("override_" + k, True)
    pp.set_editor_property(k, v)
c.set_editor_property("post_process_settings", pp)


class Man:
    """One prisoner and what he sees"""

    def __init__(self, who, at=V(0, 0, 0), yaw=0.):
        self.who, self.things, self.first = who, [], True
        self.p = A.spawn_actor_from_class(unreal.CH_Prisoner, at + V(0, 0, 88.2), R(0, 0, yaw))
        self.cam, self.tools = self.p.first_person_camera, self.p.get_tools_component()
        self.cam.set_field_of_view(FOV)
        self.hands = self.p.get_component_by_class(unreal.RYFirstPersonHands)
        T.give_tools_for_test(self.p)
        if not T.dress_for_test(self.p.mesh, "None", row(WHO[who])):
            say("NOT DRESSED " + who)
        self.case = unreal.RYOwnViewCase()

    def go(self, seconds, **k):
        """So many seconds in this situation (the fields of FRYOwnViewCase); what is left out is as at rest"""
        self.case = q = unreal.RYOwnViewCase()
        for n, v in k.items():
            q.set_editor_property(n, v)
        self.said = json.loads(T.own_view_for_test(self.p, q, seconds) or "{}")
        return self.said

    def hold(self, mesh, inview, size, color=(.45, .30, .16, 1)):
        """A thing at its place in the view, as its own code would hang it there"""
        e = self.cam.get_world_transform()
        w = M.compose_transforms(inview, X(e.translation, e.rotation.rotator(), V(1, 1, 1)))
        self.things.append(block(mesh, w.translation, size, w.rotation.rotator(), color))

    def shot(self, name, held=True):
        """held: the measurements of go() are those of this moment; False: something else has moved the hands since"""
        s = self.said if held else json.loads(T.own_hands_report(self.p, unreal.RYOwnViewCase()) or "{}")
        self.p.headlamp_mesh.set_visibility(False)                         # he does not see his own head lamp
        full = "%s%s_%s" % (TAG, self.who, name)
        found[full] = s
        check(full, s)
        if SHOTS and (not NAMES or any(n in full for n in NAMES)):
            cap.set_actor_location_and_rotation(self.cam.get_world_location(), self.cam.get_world_rotation(), False, False)
            for i in range(8 if self.first else 5):
                c.capture_scene()
            if self.first:
                self.first = False
                unreal.AutomationLibrary.finish_loading_before_screenshot()
                for i in range(10):
                    c.capture_scene()
            RL.export_render_target(world, rt, OUT, full + ".png")
        for a in self.things:
            A.destroy_actor(a)
        self.things = []

    def gone(self):
        A.destroy_actor(self.p)


def check(name, s):
    """What nobody has to look for"""
    if not s or not s.get("shown"):
        return
    for side in "LR":
        h, bad = s[side], []
        seen = [k for k in ("cut90", "cut110", "cut43") if h[k] > 0]
        if seen:
            bad.append("cut end seen " + " ".join("%s=%.2f" % (k[3:], h[k]) for k in seen))
        if h["clipped"]:
            bad.append("%d points clipped" % h["clipped"])
        if h["stretch"] > 1.12:
            bad.append("arm x%.2f" % h["stretch"])
        if abs(h["elbow_twist"]) > 75:
            bad.append("elbow twist %d" % h["elbow_twist"])
        if abs(h["wrist_twist"]) > 60:
            bad.append("wrist twist %d" % h["wrist_twist"])
        if h["wrist_bend"] > 55:
            bad.append("wrist bend %d" % h["wrist_bend"])
        if h.get("gap"):
            inside = ["%s %.1f" % (n, -g) for n, g in zip(("thumb", "index", "middle", "ring", "little", "palm"), h["gap"]) if g < -.45]
            away = ["%s %.1f" % (n, g) for n, g in zip(("thumb", "index", "middle", "ring", "little", "palm"), h["gap"]) if .8 < g < 1e5]
            if inside:
                bad.append("inside: " + ", ".join(inside))
            if away:
                bad.append("off: " + ", ".join(away))
        if bad:
            say("! %s %s: %s" % (name, side, "; ".join(bad)))


# ---------------------------------------------------------------------------------------------------- the situations
def turned(at, pitch=0., yaw=0., roll=0.):
    return X(at, R(roll, pitch, yaw), V(1, 1, 1))


def along(at, z, x):
    """Its +Z along z, +X as near to x as it goes"""
    return X(at, M.make_rot_from_zx(z, x), V(1, 1, 1))


def empty(m):
    m.go(1.5)
    m.shot("a_stand")
    m.go(.8, look=R(0, -55, 0))
    m.shot("a_stand_down")
    m.go(.8, look=R(0, 55, 0))
    m.shot("a_stand_up")
    m.go(.35, look=R(0, 0, 0), turning=R(0, 0, 220))
    m.shot("a_turning")
    m.go(1.2)
    m.go(1.5, speed=300.)
    for i in range(4):
        m.go(.142, speed=300.)
        m.shot("b_walk%d" % i)
    m.go(1.5, speed=600.)
    for i in range(4):
        m.go(.113, speed=600.)
        m.shot("c_run%d" % i)
    m.go(.15, speed=300., falling=380.)
    m.shot("d_jump")
    m.go(.35, speed=300., falling=-420.)
    m.shot("d_fall")
    m.go(.07, speed=300.)
    m.shot("d_land1")
    m.go(.10, speed=300.)
    m.shot("d_land2")


TOOLS = {"pick": 1, "axe": 2, "rod": 3}
BLOW = (0.05, 0.05, 0.05, 0.05, 0.05, 0.05, 0.05)


def tools(m):
    for name, slot in TOOLS.items():
        m.go(1.2)
        if name != "axe":
            for i in range(3):                                             # he takes it out
                m.go(.07, tool_slot=slot)
                m.shot("e_%s_draw%d" % (name, i))
        m.go(1.5, tool_slot=slot)
        m.shot("e_%s" % name)
        if name == "rod":
            m.go(.02, tool_slot=3, charge=True)
            for i in range(4):
                m.go(.27, tool_slot=3)
                m.shot("e_rod_charge%d" % i)
            m.p.get_tools_component().handle_primary_use_release() if hasattr(m.p.get_tools_component(), "handle_primary_use_release") else None
            continue
        t = 0.
        m.go(1 / 60., tool_slot=slot, swing=True)
        for d in BLOW:
            m.go(d, tool_slot=slot)
            t += d
            m.shot("e_%s_blow%03d" % (name, round(t * 1000)))
        m.go(1., tool_slot=slot, speed=600.)
        m.shot("e_%s_run" % name)


def power(m):
    for name, kind, slot in (("vacuum", unreal.COMP_SoilVacuum, 5), ("saw", unreal.COMP_ChainSaw, 6), ("net", unreal.COMP_FishingNet, 8)):
        if name != "vacuum":
            m.gone()                                                       # what belongs to the last machine would stay in the picture
            m.__init__(m.who)
        tool = m.p.get_component_by_class(kind)
        m.go(.5)
        for part, on, secs, pitch in (("", False, 1.5, 0), ("_on", True, 1.2, 0), ("_down", False, 1., -50), ("_up", False, 1., 45)):
            if name == "net" and on:
                continue
            said = tool.debug_picture(on, secs, pitch, False)
            m.go(1 / 60., tool_slot=slot, look=R(0, pitch, 0))
            m.shot("f_%s%s" % (name, part))
        say("%s: %s" % (name, said))
        m.go(1.)
        if name == "net":
            m.go(1 / 60., tool_slot=slot, swing=True)
            for i in range(4):
                m.go(.055, tool_slot=slot)
                m.shot("f_net_throw%d" % i)


GESTURES = dict(Grab=(V(80, 6, -30), (.05, .13, .20, .28)), Press=(V(75, 10, -5), (.06, .13, .24)), Pull=(V(75, 5, 0), (.13, .28, .36)), Push=(V(75, 5, -5), (.07, .16, .30)), Turn=(V(70, 5, -10), (.13, .22, .30, .38)),
                Give=(V(80, 0, -5), (.08, .2, .36)), Throw=(V(200, 0, 0), (.05, .1, .2, .3)), Punch=(V(60, 0, -5), (.05, .1, .16, .28)))


def gestures(m):
    for name, (at, times) in GESTURES.items():
        m.go(1.)
        t = 0.
        for i, d in enumerate(times):
            m.go(d - t, **(dict(gesture=name, at=at) if i == 0 else {}))
            t = d
            m.shot("g_%s%02d" % (name.lower(), round(d * 100)))
    m.go(1., tool_slot=1)                                                  # the left hand takes something while the right one has the pick
    m.go(.13, tool_slot=1, gesture="Grab", at=V(80, -6, -30))
    m.shot("g_grab_pick")


def between(m):
    things = [("ball", BALL, turned(V(49.2, 0, -21)), V(12, 12, 12), "Ball", (.75, .32, .10, 1)), ("smallball", BALL, turned(V(45.1, 0, -19.3)), V(11, 11, 11), "Ball", (.8, .8, .8, 1)),
              ("bigball", BALL, turned(V(57.4, 0, -36.5)), V(26, 26, 26), "Ball", (.6, .2, .5, 1)),
              ("box", CUBE, turned(V(46, 0, -22)), V(11, 11, 11), "Box", (.45, .30, .16, 1)), ("smallbox", CUBE, turned(V(42, 0, -17)), V(5, 6, 5), "Box", (.45, .30, .16, 1)),
              ("crate", CUBE, turned(V(60, 0, -34)), V(24, 30, 18), "Box", (.45, .30, .16, 1)), ("widebox", CUBE, turned(V(52, 0, -28)), V(14, 22, 12), "Box", (.45, .30, .16, 1)),
              ("log", ROD, along(V(52, 0, -30), V(0, 1, 0), V(1, 0, 0)), V(11, 11, 45), "Rod", (.45, .30, .16, 1)), ("bar", ROD, along(V(48, 0, -24), V(0, 1, 0), V(1, 0, 0)), V(2, 2, 40), "Rod", (.5, .5, .55, 1)),
              ("plate", ROD, X(V(46.7, 0, -26.1), R(0, 18, 0), V(1, 1, 1)), V(23, 23, 2.2), "Rod", (.10, .10, .11, 1)), ("stone", BALL, turned(V(44, 0, -20)), V(9, 13, 8), "Box", (.35, .33, .30, 1)),
              # sizes and places of things that are really carried (DT_CaveOddities, the loot's hold offsets)
              ("wood", ROD, along(V(60, 0, -32), V(0, 1, 0), V(1, 0, 0)), V(14, 15, 46), "Rod", (.42, .28, .15, 1)), ("rock", BALL, turned(V(52, 0, -28)), V(17, 15, 12.5), "Box", (.33, .31, .29, 1)),
              ("fish", BALL, turned(V(46, 0, -24)), V(9, 30, 9), "Box", (.35, .42, .48, 1)), ("mackerel", BALL, turned(V(40, 0, -19)), V(4.5, 16, 3), "Box", (.30, .40, .50, 1)),
              ("basket", CUBE, turned(V(58, 0, -40)), V(22, 36.5, 17), "Box", (.50, .36, .20, 1)), ("horn", ROD, along(V(48, 10, -15), V(1, 0, 0), V(0, 0, 1)), V(8, 8, 25), "Rod", (.60, .45, .15, 1)),
              ("gnome", BALL, turned(V(52, 0, -36)), V(13, 15, 31), "Box", (.55, .20, .15, 1)), ("soap", CUBE, turned(V(42, 0, -20)), V(7.5, 5, 3.5), "Box", (.75, .55, .60, 1))]
    for name, mesh, at, half, solid, color in things:
        m.go(1.2, holds="Between", held=at, half_size=half, solid=solid)
        m.hold(mesh, at, half, color)
        m.shot("h_%s" % name)


def fist(m):
    glass = turned(V(37, 16, -25), 3, -6, 4)
    for name, at, half, color in (("glass", glass, V(3.4, 3.4, 6.5), (.55, .7, .75, 1)),
                                  ("glass_mouth", turned(V(34, 2, -7), 112, 0, 15), V(3.4, 3.4, 6.5), (.55, .7, .75, 1)),
                                  ("dice", turned(V(38, 9, -14), 0, -8, 6), V(1.2, 1.2, 1.2), (.9, .9, .85, 1)),
                                  ("dumbbell", None, V(1.6, 1.6, 8), (.3, .3, .33, 1)), ("dumbbell_up", None, V(1.6, 1.6, 8), (.3, .3, .33, 1)),
                                  ("notes", turned(V(36, 17, -27), 0, -10, 0), V(1.5, 1.5, 7), (.35, .5, .35, 1))):
        if at is None:
            up = 1. if name.endswith("up") else 0.
            at = V(44 - 11 * up, 19 - 5 * up, -23 + 11 * up)
            f = M.get_forward_vector(R(0, 6, 78 - 6 * up))
            at = along(at, f, V(0, 0, 1))
        m.go(1.2, holds="Fist", held=at, half_size=half, solid="Rod")
        m.hold(ROD, at, half, color)
        m.shot("i_%s" % name)


ARMS = unreal.load_asset("/Game/Art/Characters/Avatar/SK_Av_FPArms")


def small(m):
    canteen = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormCanteen"), V(-2400, 0, 0))
    butts = set(A.get_all_level_actors())
    canteen.debug_picture(1, 0, None, 0)                                   # fills the table of brands
    smoke, fx = m.p.get_component_by_class(unreal.COMP_Smoking), unreal.RYSmokeFx
    for name, kind, drawn, secs, left, lit in (("pack", fx.TAKE_OUT, 0, .45, 1, False), ("light", fx.LIGHT, 0, .75, 1, False), ("rest", fx.NONE, 0, 1.6, .8, True), ("draw", fx.NONE, 1.4, .2, .7, True),
                                               ("flick", fx.FLICK, 0, .3, .05, True)):
        m.go(.05)
        smoke.debug_picture(ARMS, 0, kind, drawn, secs, left, lit, True, -4, V())
        m.shot("j_smoke_%s" % name, False)
    A.destroy_actor(canteen)
    for a in set(A.get_all_level_actors()) - butts:
        say("left over: " + a.get_class().get_name())
        A.destroy_actor(a)


def gym(m):
    """The real weights, and the punch at the bag"""
    for name, kind, pitch, charge, curl in (("dumbbell", 0, -10, 0, 0), ("dumbbell_curl", 0, -10, 0, .5), ("dumbbell_throw", 0, -10, 1, 0), ("dumbbell_big", 4, -10, 0, 0), ("plate", 5, -10, 0, 0), ("plate_big", 10, -10, 0, 0)):
        man = Man(m.who, V(0, 300, 0))
        T.gym_own_view_for_test(man.p, ARMS, pitch, kind, charge, curl)
        man.shot("m_%s" % name, False)
        for w in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.GymWeight):
            A.destroy_actor(w)
        man.gone()


def seats(m):
    """The wheel, the handle and the rail of the tuktuk; the bars and the barbell of the gym"""
    tuktuk = A.spawn_actor_from_class(unreal.Tuktuk, V(0, -800, 0))
    tuktuk.debug_put(V(0, -800, 0), 0)
    places = {c.get_name(): c for c in tuktuk.get_components_by_class(unreal.SceneComponent)}
    P = unreal.RYSeatPose
    for i, (name, pose, views) in enumerate((("wheel", P.DRIVE, ((0, -5), (0, -40), (50, -15))), ("handle", P.RIDE_FRONT, ((0, -5), (35, -30))), ("rail", P.RIDE_BACK, ((0, -5), (0, -45))))):
        man = Man(m.who)
        man.go(.02)
        man.p.sit_in_seat(places["Seat_%d" % i], pose)
        for yaw, pitch in views:
            said = man.tools.debug_seat_picture(None, .8, True, yaw, pitch)
            man.shot("n_%s_%d_%d" % (name, yaw, -pitch), False)
        say("%s: %s" % (name, said))
        man.gone()
    A.destroy_actor(tuktuk)
    G = unreal.GymStationType
    for name, what, mesh, bar, views in (("pullup", G.PULL_UP, "SM_Dorm_Gym_PullUpBars", V(-70, 0, 234.5), ((0, 0), (0, 40))), ("dips", G.DIPS, "SM_Dorm_Gym_ParallelBars", V(0, 0, 122.9), ((0, 0), (0, -45))),
                                         ("bench", G.BENCH, "SM_Dorm_Gym_Bench", V(0, -48, 98), ((0, 0), (0, -30)))):
        steel = block(unreal.load_asset("/Game/Art/DormIsland/" + mesh), V(0, 800, 0), V(1, 1, 1))
        st = unreal.GymStation.spawn_over(world, what, steel.get_actor_transform(), bar)
        man = Man(m.who, V(0, 800, 200))
        man.go(.02)
        st.debug_put_on(man.p, False)
        for part in (0, 1):
            st.debug_hold_at(part)
            for yaw, pitch in views:
                man.tools.debug_seat_picture(None, .8, True, yaw, pitch)
                man.shot("n_%s%d_%d_%d" % (name, part, yaw, pitch), False)
        for a in (st, man.p, steel):
            A.destroy_actor(a)


def push(m):
    """The mine cart: with its tub (the thin rim) and without (the end beam)"""
    cave = A.spawn_actor_from_class(unreal.DailyCave, V(0, 9000, 0))
    cave.debug_build_for_editor_picture(1, 7, 2)
    for name, place in (("tub", 0), ("beam", 2)):
        cave.debug_show_cart(False, 2500, 0, place, 3, 0)
        cart = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.BrakeCart)[0]
        spot = cart.get_actor_location()
        light = A.spawn_actor_from_class(unreal.PointLight, spot + V(0, 0, 210)).point_light_component
        light.set_mobility(unreal.ComponentMobility.MOVABLE)
        light.set_intensity(30)
        light.set_attenuation_radius(900)
        man = Man(m.who)
        man.go(.02)
        say("%s: %s" % (name, cart.debug_push_pose(man.p, True, 60, 4, 0, 0, .1)))
        for yaw, pitch, secs, speed in ((0, -10, 1.5, 60), (0, -10, .4, 60), (0, -45, .5, 60), (40, -20, .5, 0)):
            said = man.tools.debug_push_picture(yaw, pitch, secs, speed)
            man.shot("o_%s_%d_%d_%d" % (name, yaw, -pitch, round(secs * 10)), False)
        say("%s: %s" % (name, said))
        man.gone()
        A.destroy_actor(light.get_owner())
    A.destroy_actor(cave)


def cards(m):
    """The fans of APistiTable (OwnFan...): four cards, and the thirteen of batak, seen from the stool"""
    d, up = V(.9925, 0, -.122), V(.122, 0, .9925)
    for name, radius, n, step in (("four", 26., 4, 12.), ("batak", 40., 13, 4.46)):
        fan = along(V(40 * d.x, 0, 40 * d.z) - up * radius, d * -1., up)
        m.go(1.2, holds="Cards", held=fan, shoulder=V(21.9, -20, -27.2), cards_up=radius - 3.35)
        for k in range(n):
            one = M.compose_transforms(X(V(radius, 0, 0), R(0, 0, 0), V(1, 1, 1)), X(V(0, 0, .09 * k), R(0, 0, step * (k - (n - 1) / 2)), V(1, 1, 1)))
            m.hold(CUBE, M.compose_transforms(one, fan), V(5.35, 3.75, .02), (.9 - .05 * (k % 2), .88 - .05 * (k % 2), .82, 1))
        m.shot("k_cards_%s" % name)


def swim(m):
    m.go(1.)
    for i in range(4):
        m.go(.37, swims=True, speed=150.)
        m.shot("l_swim%d" % i)


GROUPS = dict(empty=empty, tools=tools, power=power, gestures=gestures, between=between, fist=fist, small=small, cards=cards, swim=swim, gym=gym, seats=seats, push=push)

def tuned(file):
    """Other numbers from here on"""
    unreal.SystemLibrary.execute_console_command(world, "ry.HandTune")
    for q in [s.split() for s in open(file).read().splitlines() if s.strip() and s[0] != "#"] if file else []:
        unreal.SystemLibrary.execute_console_command(world, "ry.HandTune " + " ".join(q))


if __name__ == "__main__":
    for tune, who in [(t, w) for t in TUNES or [""] for w in opt.get("who", "long").split(",")]:
        tuned(tune)
        TAG = os.path.splitext(os.path.basename(tune))[0] + "_" if len(TUNES) > 1 else ""
        for g, f in GROUPS.items():
            if ONLY and g not in ONLY:
                continue
            there = set(A.get_all_level_actors())
            m = Man(who)
            try:
                f(m)
            except Exception as e:                                                       # the other situations still want their pictures
                say("%s %s: %r" % (who, g, e))
            m.gone()
            for a in set(A.get_all_level_actors()) - there:                                  # a cigarette end on the floor belongs into nobody else's picture
                A.destroy_actor(a)
    with open(OUT + "/hands.json", "w") as f:
        json.dump(found, f, indent=0)
    say("done: %d cases" % len(found))
