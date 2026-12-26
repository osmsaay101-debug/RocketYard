"""
G-179: the match clips in the engine with what belongs in the hands, and where whistle, cards and arm bands sit on their bones. Nothing is saved but pictures.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_sports_g179.py out=C:/... [only=numbers,dunk,layup,guard,bands] [who=Prisoner_2]"

"SEAT ..." lines: the relative transform for AttachToComponent(mesh, SnapToTarget, bone) + SetRelativeTransform. They are measured here (the clip's pinch point and the body's
rest pose) and the pictures hang the things on by exactly these numbers.
"""
import os
import sys

exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "view_avatar_g161.py"), encoding="utf8").read().split('if __name__ == "__main__" and "sheet"')[0], "view_avatar_g161.py", "exec"))

WHO = opt.get("who", "Prisoner_2")
only = [c for c in opt.get("only", "").split(",") if c]
DORM, M, WORLD = "/Game/Art/DormIsland/", unreal.MathLibrary, unreal.RelativeTransformSpace.RTS_WORLD
CLIP = {n: "%s/Anim_Prisoner_V3_%s" % (RIG, n) for n in ("BallDunk", "BallLayup", "Run", "Idle")}
CLIP.update({n: "%s/Anim_Av_%s" % (D, n) for n in ("Guard_Whistle", "Guard_Card", "Guard_Idle")})
LENGTH = {n: unreal.load_asset(p).get_play_length() for n, p in CLIP.items()}
# from build_sports_anims_g179.py nums=1, cm (ahead, right, up)
PINCH = {"whistle": (15.9, 5.9, 126.6), "mouth": (12.5, 4.7, 127.2), "card": (-8.2, 15.1, 172.3)}
RING = (39.5, 0, 166.0)
BALL = {"BallDunk": {0: (36.0, 3.0, 83.0), 6: (28.9, 28.6, 69.0), 9: (44, 18, 96), 12: (44, 6, 128), 15: (29, 0, 152), 18: (14.5, 0, 165.5), 21: (23.4, 0, 162.2)},
        "BallLayup": {0: (35, 24, 70), 6: (42.1, 23.3, 91.6), 9: (43.5, 21.1, 116.7), 12: (40.1, 19.5, 142), 15: (33, 18, 163), 18: (35.8, 16.1, 176.9), 21: (37.5, 15.5, 189)}}


def space(p, at=V(0, 0, 0)):
    """(ahead, right, up) from the middle of the body -> the world of a person whose mesh has its origin at `at`: he looks along +y, his right is -x, and the
    body of every character stands 3.25 cm to his left of the origin of its mesh"""
    return V(at.x + 3.25 - p[1], at.y + p[0], at.z + p[2])


def man(who, at, clip=None, frame=0):
    a = person(who, at, CLIP[clip] if clip else None, frame / 30. / LENGTH[clip] if clip else 0)
    return a, a.skeletal_mesh_component


def thing(mesh, at=V(0, 0, 0), scale=1.):
    a = A.spawn_actor_from_class(unreal.StaticMeshActor, at)
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    a.static_mesh_component.set_static_mesh(unreal.load_asset(mesh))
    a.set_actor_scale3d(V(scale, scale, scale))
    return a


def seat(k, bone, rel, mesh):
    a = thing(DORM + mesh)
    r = unreal.AttachmentRule.SNAP_TO_TARGET
    a.root_component.k2_attach_to(k, bone, unreal.AttachLocation.SNAP_TO_TARGET, False) if not hasattr(a.root_component, "attach_to_component") else \
        a.root_component.attach_to_component(k, bone, r, r, r, False)
    a.root_component.set_relative_transform(rel, False, False)
    return a


def tell(name, bone, rel, k):
    t, r, s, b = rel.translation, rel.rotation.rotator(), rel.scale3d, k.get_socket_transform(bone, WORLD).scale3d
    log("SEAT %-10s on %-9s location (%.4f, %.4f, %.4f) rotation pitch %.2f yaw %.2f roll %.2f scale (%.5f, %.5f, %.5f); the bone's own scale here %.3f" % (
        name, bone, t.x, t.y, t.z, r.pitch, r.yaw, r.roll, s.x, s.y, s.z, b.x))
    return rel


def girth(look):
    """How much wider a band must be than on the plain jumpsuit (x and y of its scale): measured on the sleeves in Blender"""
    q = CONF_LOOKS(look)
    h, top = q.get("shapes", {}), " ".join(q.get("parts", []))
    w = h.get("Weight", 0)
    return (1 + .12 * h.get("Bulk", 0) + (.10 if w > 0 else .06) * w) * (1.12 if "Quilted" in top else .65 if "TankTop" in top or "Vest" in top else 1)


def CONF_LOOKS(name):
    """The preset of that name, wherever avatar_g161.json keeps it"""
    todo = [CONF]
    while todo:
        d = todo.pop()
        if isinstance(d, dict):
            if isinstance(d.get(name), dict) and "parts" in d[name]:
                return d[name]
            todo += list(d.values())
    return {}


def band(k, s, colour, look):
    a, g = seat(k, s + "Arm", SEATS[s], "SM_Dorm_TeamBand_" + colour), girth(look)
    c = SEATS[s].scale3d
    a.root_component.set_relative_scale3d(V(c.x * g, c.y * g, c.z))
    return a


def seats():
    out = {}
    a, k = man("Guard_1", V(0, 0, 0), "Guard_Whistle", 20)
    hand = k.get_socket_transform("RightHand", WORLD)
    p, m = space(PINCH["whistle"]), space(PINCH["mouth"])
    log("whistle: head bone %s, hand %s, pinch %s; tips of thumb %s and index %s" % tuple(str(v) for v in (
        k.get_socket_location("Head"), hand.translation, p, k.get_socket_location("RightHandThumb4"), k.get_socket_location("RightHandIndex4"))))
    out["whistle"] = tell("whistle", "RightHand", M.make_relative_transform(unreal.Transform(p, M.make_rot_from_xz(m - p, V(0, 0, 1)), V(1, 1, 1)), hand), k)
    A.destroy_actor(a)
    a, k = man("Guard_1", V(0, 0, 0), "Guard_Card", 40)
    hand = k.get_socket_transform("RightHand", WORLD)
    p = space(PINCH["card"])
    log("card: hand %s, pinch %s; tips of thumb %s and index %s" % tuple(str(v) for v in (hand.translation, p, k.get_socket_location("RightHandThumb4"), k.get_socket_location("RightHandIndex4"))))
    p = p - V(0, 0, float(opt.get("grip", 1.5)))                                               # the fingers hold it a little above its lower edge
    out["card"] = tell("card", "RightHand", M.make_relative_transform(unreal.Transform(p, M.make_rot_from_zx(V(0, 0, 1), V(0, 1, 0)), V(1, 1, 1)), hand), k)
    A.destroy_actor(a)
    a, k = man("Prisoner_2", V(0, 0, 0))                                                        # the rest pose: arms straight out, what looks up is outside when they hang
    for s in ("Left", "Right"):
        up, el = k.get_socket_transform(s + "Arm", WORLD), k.get_socket_location(s + "ForeArm")
        log("%s arm at rest %s -> %s" % (s, up.translation, el))
        q = M.make_rot_from_zx(up.translation - el, V(0, 0, 1))
        out[s] = tell("band", s + "Arm", M.make_relative_transform(unreal.Transform((up.translation + el) / 2, q, V(1, 1, 1)), up), k)
    A.destroy_actor(a)
    return out


def shot(name, w, h, eye, at, wide, actors):
    """wide: cm that fit across the picture at `at`"""
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    c = Camera(w, h)
    c.look(eye, at, 2 * M.deg_atan(wide / 2 / (eye - at).length()))
    c.shoot(name, 10)
    A.destroy_actor(c.a)
    for a in actors:
        A.destroy_actor(a)


def row_of(clip, frames, who, name, turn=0., step=150., extra=None, eye=V(260, 900, 170), lift=0., bands=None):
    all_, n = [], len(frames)
    for i, f in enumerate(frames):
        at = V((n - 1) * step / 2 - i * step, 0, lift)
        a, k = man(who, at, clip, f)
        all_.append(a)
        if f in BALL.get(clip, {}):
            b = thing(DORM + "SM_Dorm_Basketball") if unreal.EditorAssetLibrary.does_asset_exist(DORM + "SM_Dorm_Basketball") else thing("/Engine/BasicShapes/Sphere")
            box = b.static_mesh_component.static_mesh.get_bounding_box()
            s = 24. / (box.max.z - box.min.z)
            b.set_actor_scale3d(V(s, s, s))
            b.set_actor_location(space(BALL[clip][f], at) - (box.max + box.min) * .5 * s, False, False)
            all_.append(b)
        if clip == "BallDunk" and 22 <= f <= 41:
            for j in range(40):                                                                 # the ring, drawn with little balls
                q = 6.2832 * j / 40
                o = thing("/Engine/BasicShapes/Sphere", space((RING[0] - 22.5 * M.cos(q), 22.5 * M.sin(q), RING[2]), at), .022)
                all_.append(o)
        for s, col in (bands or {}).items():
            all_.append(band(k, s, col, who))
        if extra:
            all_ += extra(k, i, f)
    shot(name, 1920, 760, V(eye.x, eye.y, eye.z + lift), V(0, 0, 95 + lift), n * step + 40, all_)


def guards():
    hold = lambda what, mesh: (lambda k, i, f: [seat(k, "RightHand", SEATS[what], mesh)])
    row_of("Guard_Whistle", (0, 9, 15, 25, 33, 45), "Guard_1", "guard_whistle_row", extra=hold("whistle", "SM_Dorm_RefWhistle"))
    row_of("Guard_Card", (0, 9, 15, 24, 45, 62), "Guard_1", "guard_card_row", extra=lambda k, i, f: [seat(k, "RightHand", SEATS["card"], "SM_Dorm_RefCard_" + ("Yellow", "Red")[i % 2])] if f > 10 else [])
    for name, clip, f, what, mesh, at, wide in (("whistle", "Guard_Whistle", 25, "whistle", "SM_Dorm_RefWhistle", V(0, 0, 128), 75), ("card", "Guard_Card", 45, "card", "SM_Dorm_RefCard_Yellow", V(-8, 0, 160), 90),
                                                ("card_red", "Guard_Card", 45, "card", "SM_Dorm_RefCard_Red", V(-8, 0, 160), 90)):
        for tag, eye in (("front", V(0, 500, 150)), ("side", V(-430, 300, 170))):
            a, k = man("Guard_1", V(0, 0, 0), clip, f)
            shot("guard_%s_%s" % (name, tag), 900, 900, eye, at, wide, [a, seat(k, "RightHand", SEATS[what], mesh)])


def bands():
    both = {"Left": "Red", "Right": "Red"}
    row_of("Run", [LENGTH["Run"] * 30 * q for q in (.05, .3, .55, .8)], WHO, "bands_run_front", bands=both, eye=V(200, 900, 170))
    row_of("Run", [LENGTH["Run"] * 30 * q for q in (.05, .3, .55, .8)], WHO, "bands_run_back", bands={"Left": "Blue", "Right": "Blue"}, eye=V(500, -800, 170))
    looks = ["Prisoner_%d" % i for i in (2, 1, 3, 4, 5, 6, 8)]
    all_ = []
    for i, who in enumerate(looks):
        a, k = man(who, V(390 - 130 * i, 0, 0), "Idle", 5)
        all_ += [a] + [band(k, s, ("Red", "Blue")[i % 2], who) for s in ("Left", "Right")]
    shot("bands_idle", 1920, 620, V(330, 900, 170), V(0, 0, 90), 930, all_)


studio()
SEATS = seats()
want = lambda n: not only or n in only
if want("dunk"):
    row_of("BallDunk", (0, 6, 12, 18, 21, 26, 34), WHO, "dunk_a", lift=40.)
    row_of("BallDunk", (40, 45, 51, 60, 70, 77, 89), WHO, "dunk_b", lift=40.)
    row_of("BallDunk", (30, 36, 80), WHO, "dunk_side", lift=40., eye=V(850, 350, 140))
    row_of("BallDunk", (30, 72, 77), WHO, "dunk_front", lift=40., eye=V(0, 900, 120), step=170.)
if want("layup"):
    row_of("BallLayup", (0, 6, 9, 12, 15, 18, 21, 32), WHO, "layup")
    row_of("BallLayup", (12, 15, 18, 21), WHO, "layup_side", eye=V(-850, 350, 150))
if want("guard"):
    guards()
if want("bands"):
    bands()
log("zz done")
