"""
G-206: the guard at the X-ray, on the shared body (arms_g167.Take), 30 frames a second, no root motion. The hand detector is in his right fist (grip) all the time.

  Anim_Av_Guard_Scan   2.4 s  loop: leans to the prisoner, looks at what he searches, the detector before him (the game puts his right hand where it has to be: AXRaySearch)
  Anim_Av_Guard_Pass   1.8 s  a nod, the left arm shows the way (.45 - 1.25)
  Anim_Av_Guard_Take   1.2 s  the left hand goes to the prisoner's chest (.30), closes and comes back with what it has

  blender -b --factory-startup -P Tools/Blender/build_xray_search_anims_g206.py -- [only=Guard_Scan,...] [pics=<folder>] [write=0] [fat=1]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import build_sports_anims_g179 as S  # noqa: E402
import audit_clips_g167 as Q  # noqa: E402
import fix_clips_g167 as F  # noqa: E402
from arms_g167 import A, Take, ap, rot  # noqa: E402

# (outward, forward, up) from the chest
READY = dict(u=(.28, .18, -.94), f=(.05, .97, .22), p=(-1, 0, .10))                                  # elbow at his side, the detector upright before him
BELT = "belt"


def wand(k, w=1.):
    """The right arm carries the detector"""
    was = k.keep("Right")
    k.limb("Right", [(0, READY), (1, READY)], base="Spine2", clear=("body", "head", "legs"))
    if np.min(w) < 1:
        k.mix("Right", was, w)
    k.hand("Right", [(0, "grip"), (1, "grip")])


def scan(name):
    n = 72
    turn, hips, _ = S.first("Guard_Idle")
    k = Take(Q.Clip(np.repeat(turn[None], n + 1, 0), np.repeat(hips[None], n + 1, 0), True, name), name)
    t = 2 * np.pi * np.arange(k.n) / n
    sway, nod = np.sin(t), np.sin(2 * t)
    S.lean(k, rot("x", 9 + 1.2 * nod) @ rot("z", 2.5 * sway) @ rot("y", 1.2 * sway), rot("x", 13 + 2.5 * nod) @ rot("z", 5 * sway))
    S.on_hips(k, np.ones(k.n))
    wand(k)
    k.hand("Left", [(0, BELT), (1, BELT)])
    return k


def give(name):
    k = S.guard(name, 54)
    f = np.arange(k.n, dtype=float)
    w, nod = F.hump(f, 3, 13, 36, 50), F.hump(f, 2, 7, 9, 15)
    S.lean(k, rot("z", 9 * w) @ rot("y", 2 * w), rot("z", 16 * w) @ rot("x", 11 * nod))
    S.on_hips(k, np.ones(k.n))
    wand(k, 1 - S.span(k, 44, 54))
    T, J = k.D("Spine2"), k.on("Spine2", k.B.J["LeftArm"])
    # from before his belly out to his left, the open hand shows the way
    at = S.keys(k, (0, (-.02, -.30, -.18)), (9, (-.02, -.34, -.12)), (17, (.36, -.30, -.05)), (36, (.38, -.28, -.06)), (54, (.30, -.20, -.25)))
    way = S.keys(k, (0, (.2, -1, .1)), (9, (.35, -1, .1)), (17, (1, -.35, .10)), (36, (1, -.30, .05)), (54, (.8, -.3, -.5)))
    palm = S.keys(k, (0, (-.6, 0, .8)), (9, (-.4, -.1, .9)), (17, (.10, -.45, .90)), (36, (.10, -.45, .90)), (54, (-.2, 0, .9)))
    k.hand("Left", k.seconds((0, BELT), (.25, "flat"), (1.25, "flat"), (1.65, BELT), (1.8, BELT)))
    k.act("Left", J + ap(T, at), Take.aim("Left", ap(T, way), ap(T, palm)), w, clear=("body", "head"), pole=(.6, .5, -.8), bow=(.08, -.10, 0))
    S.to_first(k, S.first("Guard_Idle"), S.span(k, 47, 54))
    return k


def take(name):
    k = S.guard(name, 36)
    f = np.arange(k.n, dtype=float)
    out, w = F.hump(f, 0, 8, 12, 21), F.hump(f, 0, 7, 24, 34)
    S.lean(k, rot("x", 7 * out - 2 * w) @ rot("z", -10 * out), rot("x", 8 * w) @ rot("z", 5 * out))
    S.on_hips(k, np.ones(k.n))
    wand(k, 1 - S.span(k, 28, 36))
    T, J = k.D("Spine2"), k.on("Spine2", k.B.J["LeftArm"])
    at = S.keys(k, (0, (-.02, -.30, -.20)), (8, (-.07, -.52, -.05)), (12, (-.07, -.52, -.05)), (19, (-.02, -.30, -.10)), (36, (-.0, -.25, -.22)))
    way = S.keys(k, (0, (-.1, -1, 0)), (12, (-.1, -1, .05)), (19, (-.45, -.85, .25)), (36, (-.4, -.8, -.2)))
    palm = S.keys(k, (0, (-.6, 0, -.8)), (12, (-.5, 0, -.85)), (19, (-.7, .3, .6)), (36, (-.7, .2, .2)))
    k.hand("Left", k.seconds((0, BELT), (.22, "flat"), (.30, "flat"), (.42, "grip"), (.85, "grip"), (1.1, BELT), (1.2, BELT)))
    k.act("Left", J + ap(T, at), Take.aim("Left", ap(T, way), ap(T, palm)), w, clear=("body", "head"), pole=(.7, .4, -.7), bow=(.05, -.06, 0))
    S.to_first(k, S.first("Guard_Idle"), S.span(k, 30, 36))
    return k


S.CLIPS = {"Guard_Scan": scan, "Guard_Pass": give, "Guard_Take": take}
S.SHOW = {"Guard_Scan": ([0, 12, 24, 36, 48, 60],), "Guard_Pass": ([0, 5, 9, 13, 17, 26], [36, 41, 45, 48, 51, 54]), "Guard_Take": ([0, 4, 8, 12, 15, 18], [21, 24, 27, 30, 33, 36])}

if __name__ == "__main__":
    S.main()
