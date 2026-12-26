"""
G-161: one body for everybody. The shared base (Zargana's approved proportions, a calm face), the space warps that make it fat, thin, burly or
big-nosed, and the class every wearable part is built with. Style and names: docs/tasarim/karakter_stili.md. Volumes and paint: character_kit_g50.py.

  from avatar_kit_g161 import *
  av = Avatar("Hat_Cap", tex=1024)                 # "<Slot>_<Name>" -> SK_Av_Hat_Cap.fbx, T_Av_Hat_Cap_BC/N/ORM/M.png
  av.add(Part("cap", cap_sdf, box, cap_paint, tris=2500, bone="Head"))
  av.build()                                       # clay=True: shape only, seconds; reuse=True: paint again
  picture([av.name], out="cap.png", shapes=..., wear=...)

THE RULE: a shape is a warp of space, never of one surface. Skin, shirt, belt and jacket pass through the same warp, so what lies on top stays on top.
Build every part on the base as it stands here (all shapes 0) and it fits all bodies.

paint(c) may return "M": (n, 3) weights 0..1 of TintA, TintB, TintC. A tinted surface is painted in LIGHT GREY tones (cloth about .72, hair about .62 at its
lights) and multiplied by the colour in the game; dirt, thread, metal and leather keep their own colour (weight 0).

THE WAIST, so that every top fits every trousers (heights z in metres, distances over base.under(P)):
  trousers     go up to z .715; their cloth stays at +.002 or less below z .62 and at -.004 or less above z .655. The belt is theirs: middle z .676, half height
               .031, its outside at +.018 or less (buckle +.026).
  tucked top   ends at z .668 behind the belt, at +.003 .. +.012 there.
  loose top    hangs over the belt: at least +.030 between z .64 and .71; hem anywhere between z .50 and .62.
THE NECK: skin of the neck and upper chest is the body's. A closed collar stays outside base.neck(P) - .006. THE WRIST: sleeves end at |x| .66 or before.
THE NEW LOOK (G-167): everything here is still built on the base above; when a part is written, avatar_look_g167.apply() sends it to the new face and build. picture() shows that.
THE HEAD: hats stand on base.hat (inner radius .208 at the band, crown over z 1.752 inside); hair follows base.skull and gets the shape UnderHat by itself.
"""
import json
import math
import os
import sys
import time

HERE_ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE_)
SAVE = os.path.join(os.path.dirname(os.path.dirname(HERE_)), "Saved", "G161")
os.makedirs(SAVE, exist_ok=True)
os.makedirs(os.path.join(os.path.dirname(SAVE), "G50"), exist_ok=True)                                   # the kit keeps its lock file there
os.environ["G50_PREVIEW"] = SAVE
import character_kit_g50 as K  # noqa: E402

AV_OUT = os.path.join(K.ROOT, "SourceArt", "Art", "Characters", "Avatar")
K.OUT, K.TEX = AV_OUT, os.path.join(AV_OUT, "Textures")
from build_prisoners_g54 import *  # noqa: E402,F403
import build_prisoners_g54 as P54  # noqa: E402
import build_traders_g50 as T  # noqa: E402
import hand_g55 as H  # noqa: E402
from character_kit_g50 import gpu, load_png, save_png, studio, use_clip  # noqa: E402,F401

PREFIX = "Av_"
ROWS = os.path.join(AV_OUT, "rows")                                                                 # what the data table needs to know of each part (json)


class turn:
    """with turn(): only two textured builds at a time on this computer (memory)."""
    def __enter__(self):
        while True:
            for i in range(2):
                self.d = os.path.join(SAVE, "turn_%d.lock" % i)
                try:
                    if os.path.isdir(self.d) and time.time() - os.path.getmtime(self.d) > 900:
                        os.rmdir(self.d)                                                            # left behind by a run that was stopped
                    os.mkdir(self.d)
                    return self
                except OSError:
                    continue
            time.sleep(3)

    def __exit__(self, *a):
        os.rmdir(self.d)
SLOTS = ("Body", "Hair", "Brows", "Beard", "Moustache", "Glasses", "Hat", "Top", "Pants", "Shoes", "Extra")
HEAD_SLOTS = ("Body", "Hair", "Brows", "Beard", "Moustache", "Glasses", "Hat", "Extra")
GREY = hexc("#C4C0BA")                                                                              # a tinted cloth's middle tone
SK = hexc("#D2A17F")                                                                                # the skin the body is painted in; SkinTone multiplies it

# ================================================================================================ the base, measured on Zargana (metres, sculpt space, front = -y)
# height, half width, front y, back y. The torso table is the outside of a jumpsuit; bare skin lies 17 mm inside it
TORSO = [(.50, .200, -.020, .160), (.54, .226, -.055, .187), (.58, .235, -.093, .235), (.62, .246, -.120, .254), (.66, .257, -.147, .270), (.70, .264, -.152, .276), (.74, .271, -.151, .285), (.78, .276, -.151, .293),
         (.82, .268, -.143, .289), (.86, .258, -.133, .282), (.90, .251, -.126, .279), (.94, .243, -.118, .275), (.98, .231, -.100, .270), (1.02, .216, -.080, .262), (1.06, .197, -.060, .252), (1.10, .172, -.036, .236),
         (1.14, .140, -.010, .214), (1.18, .108, .010, .190), (1.22, .085, .020, .165)]
HEAD = [(1.17, .060, -.040, .120), (1.20, .112, -.112, .140), (1.23, .152, -.147, .158), (1.26, .182, -.163, .182), (1.30, .208, -.176, .212), (1.34, .224, -.183, .238), (1.38, .233, -.188, .258), (1.42, .237, -.191, .269),
        (1.46, .2375, -.192, .272), (1.50, .235, -.189, .270), (1.54, .226, -.181, .263), (1.58, .211, -.168, .248), (1.62, .190, -.148, .226), (1.66, .162, -.120, .196), (1.70, .124, -.080, .158), (1.73, .078, -.030, .112), (1.747, .030, .015, .060)]
E, ER = (.104, -.1385, 1.440), .0600                                                                # eyeball
NC, NR = (0., -.216, 1.394), (.0590, .0580, .0520)                                                  # the round nose
MW, MZ = .070, lambda x: 1.2930 + .85 * x ** 2                                                       # mouth: half width, height of the line
ES, ER_ = (.2600, .0900, 1.4020), rotm(0, 0, -35) @ rotm(8, 0, 0)                                   # ear: middle and its frame
HAT_C, HAT_TILT = A(0, .037, 1.612), rotm(-1.5, 0, 0)                                               # every hat sits on this plane: inner radius about .208 at the band
SHOE = dict(c=(.169, .018), w=.086, l=.166, shaft=.078, top=.175, toe=1.12)                         # boot_part() / boot() numbers


def oval(rows):
    """loft() through a measured table, smoothed between the rows."""
    z, rx, a, b = curve(rows, 6).T
    return lambda P: loft(P, z, rx, (b - a) / 2, (a + b) / 2)


X = lambda P: np.abs(P[:, 0])
_tl, _hl = oval(TORSO), oval(HEAD)
_J = {}                                                                                             # joints of the long arms, filled by the first Avatar


class base:
    """The naked body as volumes. Garments are made from these: torso (outside of a jumpsuit), legs, skin, arm, sleeve."""
    torso = staticmethod(lambda P: smax(smax(_tl(P), .515 - P[:, 2], .05), P[:, 2] - 1.20, .03))
    neck = staticmethod(lambda P: cone(P, (0, .098, 1.08), (0, .062, 1.32), .078, .076))
    legs = staticmethod(lambda P: chain(mx(P), [(.137, .070, .56), (.142, .064, .42), (.144, .076, .30), (.147, .092, .20), (.150, .102, .14)], (.089, .068, .061, .063, .062), .05))
    skull = staticmethod(lambda P: smax(smax(_hl(P), P[:, 2] - 1.741, .022), 1.183 - P[:, 2], .035))  # the bare egg without a face: hair, brows and beards lie on it

    @staticmethod
    def axes(P):
        """(along the arm from the elbow, forward, up) of points near an arm."""
        x, y, z, e = X(P), np.zeros(len(P), F), np.zeros(len(P), F), np.zeros(len(P), F)
        for s, n in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > 0
            j = [_J[n + k] for k in ("Arm", "ForeArm", "Hand")]
            xs = [q[0] * s for q in j]
            y[m], z[m], e[m] = np.interp(x[m], xs, [q[1] for q in j]), np.interp(x[m], xs, [q[2] for q in j]), xs[1]
        return np.stack([x - e, y - P[:, 1], P[:, 2] - z], 1).astype(F)

    belt_z = .676
    tubes = None                                                                                    # body().arms

    @staticmethod
    def arm(P):
        """The naked arm down to the wrist."""
        q = base.axes(P)
        d = base.tubes(P, (.056, .053, .050, .047, .052, .0500, .0500))
        d = smin(d, ell(q, (.085, .010, .010), (.080, .043, .042)), .025)
        d = smin(d, ell(q, (.002, -.036, -.006), (.026, .024, .024)), .018)
        return d + .0035 * bell(q[:, 0], .006, .014) * step(.010, .044, q[:, 1])

    @staticmethod
    def skin(P):
        """Bare trunk and neck (what an open collar or a tank top shows)."""
        return smin(smax(base.torso(P) + F(.017), P[:, 2] - 1.105, .05), base.neck(P), .045)

    SLV = np.array([(.14, .108, 1.028, .098), (.24, .106, 1.040, .0815), (.33, .103, 1.044, .0730), (.42, .098, 1.050, .0735), (.52, .094, 1.052, .0735)], F)

    @staticmethod
    def sleeve(P, slim=1.0):
        """A loose short sleeve; always clear of the arm. Cut it with s_x(P) (metres from the middle of the body)."""
        d = np.full(len(P), 9, F)
        m = X(P) > .05
        d[m] = chain(mx(P[m]), base.SLV[:, :3], base.SLV[:, 3] * F(slim))
        return smin(d, np.where(X(P) > .10, base.arm(P) - F(.0125), 9).astype(F), .012)

    @staticmethod
    def long_sleeve(P, lift=.0125, cuff=.655):
        """A sleeve down to the wrist: the arm grown by `lift`, the upper part loose."""
        d = smin(np.where(X(P) < .50, base.sleeve(P, .96), 9).astype(F), base.arm(P) - F(lift), .03)
        return smax(d, X(P) - cuff, .006)

    @staticmethod
    def suit(P):
        """Torso, short sleeves and legs in one: the outside of a jumpsuit."""
        return smin(smin(base.torso(P), base.sleeve(P), .040), base.legs(P), .035)

    under = staticmethod(lambda P: smin(base.torso(P), base.legs(P), .035))                         # trousers without folds: belts lie on it

    @staticmethod
    def hat(P):
        """Points in the frame of the hat's band: x left, y back, z up from the band; inner radius .208."""
        return (P - HAT_C) @ HAT_TILT


def on_skull(P, d):
    """Moves points along the bare head by d and keeps their height over it."""
    h = base.skull(P)
    Q = P + d
    for _ in range(2):
        Q = Q - (base.skull(Q) - h)[:, None] * grad(base.skull, Q, .003)
    return Q


# ================================================================================================ space warps
def _amp(z, zs, ks):
    return np.interp(z, zs, ks).astype(F)


def _trunk(P, kx, kf, kb, legs, arm, neck, legz=(.14, .20, .30, .42, .56)):
    """Grows (k > 0) or shrinks the body round its own axes: trunk by height (sides, front, back), legs, arms, neck. Wrists and boots stay."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    low = step(.62, .49, z)                                                                         # legs take over from the trunk
    q = base.axes(P)
    wa = step(.215, .415, ax) * step(.27, .10, np.hypot(q[:, 1], q[:, 2])) * step(.70, .86, z)      # the arm takes over from the trunk: only near its own axis
    wa = np.maximum(wa, step(.42, .50, ax) * step(.70, .86, z))                                     # G-167: past the elbow all is arm: the thumb stands too far from its axis
    w = (1 - wa) * (1 - low) * step(1.34, 1.16, z)
    fr = step(.06, -.06, y - .07)
    ky = _amp(z, ZS, kf) * fr + _amp(z, ZS, kb) * (1 - fr)
    dx, dy, dz = x * _amp(z, ZS, kx) * w, (y - .07) * ky * w, np.zeros(len(P), F)
    kl = _amp(z, legz, legs) * low
    ox = ax - .144
    inner = _amp(ax, [0, .03, .144], [0, .25, 1]) if max(legs) > 0 else 1                           # thighs grow outward: they must not meet in the middle
    dx = dx + np.sign(x) * ox * kl * np.where(ox < 0, .45 * inner, 1.12)
    dy = dy + (y - .078) * kl
    ka = _amp(ax, [.20, .33, .46, .55, .65, .71], arm) * wa
    dy, dz = dy - q[:, 1] * ka, dz + q[:, 2] * ka
    wn = bell(z, 1.17, .075) * step(.20, .12, ax) * neck
    return np.stack([dx + x * wn, dy + (y - .075) * wn, dz], 1).astype(F)


ZS = [.50, .55, .62, .70, .78, .86, .94, 1.02, 1.10, 1.18, 1.26]
_face = lambda P: step(.04, -.06, P[:, 1])


def w_fat(P):
    d = _trunk(P, [.10, .15, .21, .25, .26, .23, .165, .10, .05, .03, 0], [.10, .18, .32, .43, .48, .42, .28, .15, .06, .03, 0], [.14, .18, .20, .15, .10, .09, .08, .07, .05, .03, 0],
               (0, .10, .27, .36, .38), (0, .20, .20, .18, .08, 0), .20)
    z = P[:, 2]
    d[:, 2] -= .020 * bell(z, .73, .085) * step(.03, -.10, P[:, 1])                                 # the belly hangs a little
    j = bell(z, 1.27, .075)                                                                         # heavy jaw and cheeks
    d[:, 0] += P[:, 0] * .115 * j
    d[:, 1] -= .010 * j * _face(P)
    return d


def w_thin(P):
    d = _trunk(P, [-.03, -.06, -.14, -.21, -.25, -.22, -.15, -.09, -.04, -.02, 0], [0, -.06, -.20, -.34, -.40, -.33, -.21, -.10, -.03, 0, 0], [0, -.05, -.16, -.17, -.17, -.15, -.12, -.09, -.05, -.02, 0],
               (0, -.05, -.10, -.15, -.17), (0, -.15, -.13, -.14, -.07, 0), -.12)
    j = bell(P[:, 2], 1.275, .070)
    d[:, 0] -= P[:, 0] * .085 * j                                                                   # hollow cheeks, narrow jaw
    return d


def w_bulk(P):
    d = _trunk(P, [0, 0, .01, .02, .03, .07, .12, .15, .12, .05, 0], [0, 0, 0, .02, .04, .10, .18, .20, .10, .03, 0], [0, .02, .04, .03, .03, .06, .11, .14, .12, .05, 0],
               (0, .03, .08, .10, .12), (.08, .24, .18, .26, .12, 0), .24)
    up = bell(X(P), .215, .075) * step(.98, 1.08, P[:, 2]) * step(1.25, 1.12, P[:, 2])
    d[:, 2] += .014 * up                                                                            # shoulders
    j = bell(P[:, 2], 1.255, .060)
    d[:, 0] += P[:, 0] * .07 * j                                                                    # square jaw
    return d


def w_belly(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    b = bell(z, .775, .125) * (1 - step(.33, .46, X(P)) * (z > .9))
    fr = step(.10, -.08, y)
    return np.stack([x * .07 * b * fr, (y - .07) * .46 * b * fr, -.022 * bell(z, .73, .08) * fr], 1).astype(F)


def _about(P, c, k, w):
    """Scaling round c by 1 + k (scalar or per axis), weighted."""
    return (P - A(*c)) * A(*k) * w[:, None]


def w_headsize(P):
    return _about(P, (0, .062, 1.215), (.12, .12, .12), step(1.17, 1.34, P[:, 2]))


def w_headwide(P):
    return _about(P, (0, .04, 1.45), (.115, .02, -.02), step(1.18, 1.32, P[:, 2]))


def w_jaw(P):
    z = P[:, 2]
    j = bell(z, 1.262, .058) * step(1.13, 1.20, z)
    return np.stack([P[:, 0] * .20 * j, -.020 * j * _face(P), -.007 * j], 1).astype(F)


def _bump(P, c, r, out):
    """Pushes a round region along `out` (both sides of the head)."""
    q = mx(P)
    w = np.exp(-(norm(q - A(*c)) / F(r)) ** 2)
    o = np.asarray(out, F)
    return np.stack([np.sign(P[:, 0]) * o[0] * w * step(0, .03, X(P)), o[1] * w, o[2] * w], 1).astype(F)


def w_cheeks(P):
    return _bump(P, (.135, -.120, 1.342), .060, (.016, -.017, .002))


def _eye(P, r0=.075, r1=.115):
    q = mx(P) - A(*E)
    return q, step(r1, r0, norm(q))


def _side(P, d):
    d[:, 0] *= np.sign(P[:, 0])
    return d.astype(F)


def w_eyesize(P):
    q, w = _eye(P)
    return _side(P, q * A(.20, .10, .20) * w[:, None])


def w_eyegap(P):
    q, w = _eye(P, .070, .125)
    return _side(P, np.stack([.013 * w, .0035 * w, 0 * w], 1))                                       # outward and a little back, along the round head


def _lid(P, turn, reach_=72., lower=0.):
    """Turns the upper lid's edge down by `turn` degrees round the eyeball; the skin above it follows less and less."""
    q = mx(P) - A(*E)
    r = norm(q)
    el = np.degrees(np.arctan2(q[:, 2], np.maximum(-q[:, 1], 1e-4)))
    on = step(.082, .070, r) * (r > ER - .006) * step(.016, .002, q[:, 1])
    up = on * step(6., 16., el) * step(reach_, 30., el)
    dn = on * step(-16., -26., el) * step(-70., -36., el)
    a = np.radians(-turn * up + lower * dn)
    y, z = q[:, 1], q[:, 2]
    ca, sa = np.cos(a), np.sin(a)
    return np.stack([0 * a, (y * ca + z * sa) - y, (z * ca - y * sa) - z], 1).astype(F)


def w_lidtop(P):
    return _lid(P, 24.)


def w_blink(P):
    return _lid(P, 48., 80., 13.)


def w_lidtilt(P):
    """+: angry (inner corner down), -: sad."""
    q = mx(P) - A(*E)
    r = norm(q)
    el = np.degrees(np.arctan2(q[:, 2], np.maximum(-q[:, 1], 1e-4)))
    up = step(.082, .070, r) * (r > ER - .006) * (q[:, 1] < .012) * step(6., 16., el) * step(72., 30., el)
    dz = .30 * np.clip(q[:, 0], -.055, .055) * up
    return np.stack([0 * dz, -dz * .25, dz], 1).astype(F)


def w_browup(P):
    return on_skull(P, np.stack([0 * P[:, 0], 0 * P[:, 0], np.full(len(P), .017, F)], 1)) - P


def w_browtilt(P):
    """+: angry (outer ends up)."""
    return on_skull(P, np.stack([0 * P[:, 0], 0 * P[:, 0], .24 * (X(P) - .095)], 1).astype(F)) - P


def w_browthick(P):
    a = X(P)
    c = np.polyfit(a, P[:, 2], 2)
    return on_skull(P, np.stack([0 * a, 0 * a, .42 * (P[:, 2] - np.polyval(c, a))], 1).astype(F)) + .30 * (np.maximum(base.skull(P), 0))[:, None] * grad(base.skull, P, .003) - P


def _nose(P, r0=.070, r1=.135):
    return step(r1, r0, norm((P - A(*NC)) / A(1.05, 1.15, 1)))


def w_nosesize(P):
    return _about(P, (0, -.172, 1.398), (.34, .34, .34), _nose(P))


def w_nosewide(P):
    return _about(P, (0, -.18, 1.39), (.36, 0, 0), _nose(P, .070, .120))


def w_noselong(P):
    f = step(-.165, -.262, P[:, 1])
    return np.stack([0 * f, -.044 * f * _nose(P, .085, .150), -.004 * f], 1).astype(F)


def w_nosehook(P):
    x = step(.050, .012, X(P))
    b = bell(P[:, 2], 1.470, .026) * x * _face(P)
    t = step(-.17, -.262, P[:, 1]) * _nose(P)
    return np.stack([0 * b, -.022 * b - .004 * t, -.026 * t], 1).astype(F)


def w_noseup(P):
    t = step(-.165, -.262, P[:, 1]) * _nose(P)
    return np.stack([0 * t, -.004 * t, .030 * t], 1).astype(F)


def _mouth(P, h=.050):
    return bell(P[:, 2], 1.292, h) * step(.02, -.08, P[:, 1])


def w_mouthwide(P):
    return np.stack([P[:, 0] * .30 * _mouth(P, .042) * step(.165, .095, X(P)), 0 * P[:, 0], 0 * P[:, 0]], 1).astype(F)


def w_mouthcurve(P):
    """+: smile."""
    a = np.clip(X(P) / .075, 0, 1.45)
    k = (.0150 * a * a - .0050) * _mouth(P, .046) * step(.150, .085, X(P))
    return np.stack([np.sign(P[:, 0]) * .10 * np.maximum(k, 0), 0 * k, k], 1).astype(F)


def w_lipthick(P):
    z = P[:, 2] - 1.2925
    w = np.exp(-(z / .024) ** 2) * step(MW * 1.35, MW * .6, X(P)) * step(-.10, -.15, P[:, 1])
    return np.stack([0 * w, -.0075 * w, .42 * z * w], 1).astype(F)


def _ear(P):
    q = mx(P)
    return q, step(.225, .243, q[:, 0] + .10 * np.clip(q[:, 1] - .09, 0, 1)) * step(.115, .085, norm(q - A(*ES)))


def w_earsize(P):
    q, w = _ear(P)
    return _side(P, (q - A(.232, .078, 1.405)) * F(.40) * w[:, None])


def w_earout(P):
    """The back edge swings away from the head."""
    q, w = _ear(P)
    d = np.clip(q[:, 1] - .062, 0, .1)
    return _side(P, np.stack([.75 * d * w, -.28 * d * w, 0 * d], 1))


def w_underhat(P):
    """Hair under a hat: everything over the band sinks onto the scalp; below the band only what sticks out far is pressed in."""
    q = base.hat(P)
    h = base.skull(P)
    w = step(-.030, .004, q[:, 2])
    want = np.minimum(h, .0015 + .10 * np.maximum(h, 0))
    low = np.minimum(h, .014 + .5 * np.maximum(h - .014, 0)) * step(-.10, -.03, q[:, 2]) + h * (1 - step(-.10, -.03, q[:, 2]))
    go = want * w + low * (1 - w)
    Q = P.copy()
    for _ in range(6):                                                                              # locks may stand far off: walk in along the gradient of the egg
        Q = Q - np.clip(base.skull(Q) - go, -.05, .05)[:, None] * grad(base.skull, Q, .004)
    return (Q - P) * step(0, .001, h - go)[:, None]


def w_undersleeve(P):
    """The bare arm inside a long sleeve: a fifth thinner up to the cuff, so a turned wrist does not come through a narrow one. The game sets it by the top that is worn."""
    ax = np.abs(P[:, 0])
    y = np.interp(ax, (.34, .46, .54, .58, .62, .66, .70), (.112, .110, .095, .089, .087, .084, .079))
    z = np.interp(ax, (.34, .46, .54, .58, .62, .66, .70), (1.070, 1.068, 1.065, 1.060, 1.055, 1.048, 1.044))
    w = step(.34, .42, ax) * step(.684, .650, ax) * step(.10, .08, np.hypot(P[:, 1] - y, P[:, 2] - z)) * F(-.22)
    return np.stack([0 * ax, (P[:, 1] - y) * w, (P[:, 2] - z) * w], 1).astype(F)


BODYWIDE = SLOTS
WARPS = dict(
    Fat=(w_fat, SLOTS), Thin=(w_thin, SLOTS), Bulk=(w_bulk, SLOTS), Belly=(w_belly, ("Top", "Pants", "Extra")),
    HeadSize=(w_headsize, HEAD_SLOTS), HeadWide=(w_headwide, HEAD_SLOTS), Jaw=(w_jaw, HEAD_SLOTS), Cheeks=(w_cheeks, ("Body", "Beard", "Moustache", "Glasses", "Hair")),
    EyeSize=(w_eyesize, ("Body",)), EyeGap=(w_eyegap, ("Body",)), LidTop=(w_lidtop, ("Body",)), LidTilt=(w_lidtilt, ("Body",)), Blink=(w_blink, ("Body",)),
    BrowUp=(w_browup, ("Brows",)), BrowTilt=(w_browtilt, ("Brows",)), BrowThick=(w_browthick, ("Brows",)),
    NoseSize=(w_nosesize, ("Body", "Moustache", "Glasses", "Beard")), NoseWide=(w_nosewide, ("Body", "Moustache")), NoseLong=(w_noselong, ("Body",)), NoseHook=(w_nosehook, ("Body",)), NoseUp=(w_noseup, ("Body",)),
    MouthWide=(w_mouthwide, ("Body", "Beard", "Moustache")), MouthCurve=(w_mouthcurve, ("Body", "Beard", "Moustache")), LipThick=(w_lipthick, ("Body",)),
    EarSize=(w_earsize, ("Body",)), EarOut=(w_earout, ("Body",)), UnderHat=(w_underhat, ("Hair",)), UnderSleeve=(w_undersleeve, ("Body",)))
# G-167, mimics (avatar_look_g167.py): the mouth opens, a crooked grin, the lower lids come up, one eyebrow, the eyes look aside and up
WARPS.update(MouthOpen=(lambda P: LOOK.m_open(P), ("Body", "Beard", "Moustache")), MouthSide=(lambda P: LOOK.m_side(P), ("Body", "Beard", "Moustache")), LidLow=(lambda P: LOOK.m_lidlow(P), ("Body",)),
             BrowOne=(lambda P: LOOK.m_browone(P), ("Body", "Brows")), LookX=(lambda P: LOOK.m_lookx(P), ("Body",)), LookY=(lambda P: LOOK.m_looky(P), ("Body",)), Blink=(lambda P: LOOK.m_blink(P), ("Body",)))
ONE_WAY = ("Fat", "Thin", "Bulk", "Belly", "Blink", "UnderHat", "UnderSleeve", "MouthOpen")
LIDS = ("LidTop", "LidTilt", "Blink", "LidLow", "BrowOne")                                          # the eyeballs do not turn with the lids
EYES, INNER = ("LookX", "LookY"), ("teethU", "teethL", "tongue")                                    # shapes of the eyeballs alone; parts inside the mouth


def shape_of(n, slot, P):
    """How far shape n moves points of this slot (old base)."""
    return LOOK.m_open(P, slot) if n == "MouthOpen" else LOOK.m_browone(P, slot) if n == "BrowOne" else WARPS[n][0](P)


def warp(P, shapes):
    """Points after a set of shapes {name: weight}; the same straight sum the engine makes."""
    return P + sum(WARPS[n][0](P) * F(w) for n, w in shapes.items() if w)


def check_warps(step_=.016):
    """How far each warp is from folding space over: smallest determinant of its Jacobian over the body (must stay well over 0)."""
    ax = [np.arange(a, b, step_, F) for a, b in ((-.62, .62), (-.32, .36), (.15, 1.78))]
    G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    d = np.minimum.reduce([base.suit(G) - .03, base.skull(G) - .05, base.arm(G) - .02])
    G = G[(d < 0) & (d > -.10)]
    sets = {n: {n: 1.} for n in WARPS if n not in ("BrowUp", "BrowTilt", "BrowThick", "UnderHat", "UnderSleeve") + LIDS}
    sets.update({"-" + n: {n: -1.} for n in ("HeadSize", "HeadWide", "Jaw", "Cheeks", "NoseSize", "NoseWide", "EarSize", "EyeSize")})
    sets.update(FatBelly=dict(Fat=1., Belly=1.), FatBulk=dict(Fat=1., Bulk=1.), All=dict(Fat=1., Bulk=1., Belly=1.), ThinBulk=dict(Thin=1., Bulk=1.))
    e, out = F(.002), {}
    for n, s in sets.items():
        J = np.stack([(warp(G + e * np.eye(3, dtype=F)[i], s) - warp(G - e * np.eye(3, dtype=F)[i], s)) / (2 * e) for i in range(3)], 1)
        det = np.linalg.det(J)
        i = int(det.argmin())
        out[n] = float(det[i])
        print("[G161] %-10s smallest volume %.2f at %s" % (n, det[i], np.round(G[i], 3).tolist()))
    return out


# ================================================================================================ parts
class Avatar(LongArms):
    """One wearable part (or the body). name: "<Slot>_<Name>", "Body" for the body itself."""
    def __init__(self, name, tex=1024):
        super().__init__(PREFIX + name)
        self.slot, self.short, self.size = name.split("_")[0], name, tex
        assert self.slot in SLOTS, name
        self.masks = ("M",)
        _J.update(self.J)
        b = body(self)
        base.tubes = staticmethod(b.arms)
        self.card = None
        self.title, self.colours, self.npc, self.hide_hair, self.notes = name, (), False, False, {}  # Turkish name in the editor; suggested TintA.. as "#RRGGBB"; only for guards and traders; a hat that swallows the hair
        if self.slot != "Body":                                                                     # shade of the body on the part, without being part of it
            self.ghosts = [Part("body", lambda P: np.minimum(np.minimum(base.skin(P), base.arm(P)), np.minimum(base.legs(P) + F(.010), base.skull(P))), ((-.70, -.25, .10), (.70, .32, 1.74)), None)]
        self.carrier(lambda P: smin(smin(base.torso(P), base.neck(P), .05), smin(base.legs(P), b.arms(P, (.070, .070, .064, .056, .056, .050, .042)), .05), .04), ((-.80, -.40, .10), (.80, .40, 1.38)), 12)

    def put_card(self, sdf, x=.128, z=.930, lift=.0125, roll=2):
        """The number card on a prisoner's top; its place and how each shape moves it go into the part's row."""
        self.card = Card(self, sdf, x, z, lift, roll=roll)
        self.card_bone = follow_card(self.card.C)
        return self.card

    def _shapes(self, V, pid, parts):
        """{shape: moved points} of the shapes this slot follows; ones that move nothing are left out."""
        out = {}
        of = np.array([p.name for p in parts])[pid]
        eyes, inner = of == "eyes", np.isin(of, INNER)
        for n, (f, slots) in WARPS.items():
            if self.slot not in slots:
                continue
            if self.slot == "Beard" and n in ("Fat", "Thin", "Bulk"):
                d = self._with_chin(V, n)
            else:
                d = np.concatenate([shape_of(n, self.slot, V[i:i + 40000]) for i in range(0, len(V), 40000)]) if n != "BrowThick" else f(V)
            if n in LIDS:
                d[eyes] = 0
            if n in EYES:
                d[~eyes] = 0
            if n.startswith("Mouth") or n in ("LipThick", "Cheeks", "NoseSize", "NoseWide", "NoseUp", "NoseLong", "NoseHook"):
                d[inner] = d[inner] * F(.5) * A(1, 0, 0) if n == "MouthWide" else 0
            if n == "MouthOpen":
                d[eyes] = 0
                for part, k in (("teethL", .74), ("tongue", .42)):                                  # the lower teeth go down with the chin, the tongue half as far
                    low = of == part
                    d[low, 2] = LOOK._jaw(V[low] * A(1, 0, 1) - A(0, .15, 0)) * F(k)
            if np.abs(d).max() > 2e-4:
                out[n] = d
                bad = {w: self._folded(V, d * F(w)) for w in ((1, -1) if n not in ONE_WAY else (1,))}
                if max(bad.values()) > 6:
                    print("[G161]   %s folds %s triangles over" % (n, bad))
        return out

    def _folded(self, V, d):
        """Triangles that turn their back after a shape."""
        n = lambda Q: np.cross(Q[self.T[:, 1]] - Q[self.T[:, 0]], Q[self.T[:, 2]] - Q[self.T[:, 0]])
        return int(((n(V) * n(V + d)).sum(1) < 0).sum())

    arms_only = False
    skin_only = False                                                                               # weights and shapes again, on the last build's mesh and sheets

    def build(self, clay=False, reuse=False, only=None, tex=None):
        if clay:
            return self._build(clay, reuse, only, tex)
        with turn():
            return self._build(clay, reuse, only, tex)

    def _build(self, clay, reuse, only, tex):
        tex = tex or self.size
        if self.arms_only or self.skin_only:                                                        # the last build's mesh, cut or weighted again: no paint
            reuse, clay, only = True, False, None
            self._paint = lambda *a, **k: None
        flatten_collapsed(self)
        ob = super().build(tex=tex, clay=clay, reuse=reuse, only=only, export=False)
        me = ob.data
        V = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3) - A(self.cx, 0, 0)
        if reuse and not (clay or only):
            z = np.load(os.path.join(K.PREV, "_%s.npz" % self.name))
            T_, pf = z["T"], z["pid"]
        else:
            T_ = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", T_)
            T_ = T_.reshape(-1, 3)
            pf = np.concatenate([np.full(len(g[1]), i) for i, g in enumerate(self.geo)])
        if self.slot == "Body":                                                                     # edges where the mouth opens
            me.attributes.new("pid", "INT", "FACE").data.foreach_set("value", pf.astype(np.int32))
            LOOK.split_mouth(ob, self.cx)
            V, T_, pf = np.empty(len(me.vertices) * 3, F), np.empty(len(me.loops), np.int32), np.empty(len(me.polygons), np.int32)
            me.vertices.foreach_get("co", V)
            me.loops.foreach_get("vertex_index", T_)
            me.attributes["pid"].data.foreach_get("value", pf)
            V, T_ = V.reshape(-1, 3) - A(self.cx, 0, 0), T_.reshape(-1, 3)
            me.attributes.remove(me.attributes["pid"])
            me.polygons.foreach_set("use_smooth", np.ones(len(T_), bool))
            print("[G167] mouth: %d tris more" % (len(T_) - self.tris))
            self.tris = len(T_)
        pid = np.zeros(len(V), np.int32)
        pid[T_.ravel()] = np.repeat(pf, 3)
        ob.shape_key_add(name="Basis", from_mix=False)
        self.T = T_
        moved_ = self._shapes(V, pid, [g[3] for g in self.geo])
        if self.slot in ("Top", "Pants", "Body"):                                                   # the skin under a shirt must go with the shirt: a thigh in it pulled it out through the back
            self._waist(ob, V)
        fixed = np.isin(np.array([g[3].name for g in self.geo])[pid], ("eyes",) + INNER) if self.slot == "Body" else None
        V, moved_ = LOOK.apply(V, self.slot, self.short, moved_, fixed)                             # G-167: from the base it was built on to the new look
        me.vertices.foreach_set("co", (V + A(self.cx, 0, 0)).astype(F).ravel())
        ob.data.shape_keys.key_blocks[0].data.foreach_set("co", (V + A(self.cx, 0, 0)).astype(F).ravel())
        for n, d in moved_.items():
            k = ob.shape_key_add(name=n, from_mix=False)
            k.slider_min = -1
            k.data.foreach_set("co", (V + d + A(self.cx, 0, 0)).astype(F).ravel())
        self.V, self.T, self.pid = V, T_, pid
        if self.arms_only:
            self.export_arms("Av_FPArms" if self.slot == "Body" else "Av_FP_" + self.short)
            return ob
        os.makedirs(AV_OUT, exist_ok=True)
        self.fbx = os.path.join(SAVE if clay else AV_OUT, "SK_%s.fbx" % self.name)
        self._export(ob, self.fbx)
        row = dict(self.notes, slot=self.slot, name=self.short, title=self.title, colours=list(self.colours), npc=self.npc, hide_hair=self.hide_hair, tris=self.tris, shapes=sorted(moved_), box=[np.round(V.min(0), 3).tolist(), np.round(V.max(0), 3).tolist()])
        if self.card:
            row.update(self.look(card=LOOK.card(self.card.face)))
            row["card_moves"] = {s: [self.ue_dir(p) for p in m] for s, m in LOOK.card_moves(self.card.face, ("Fat", "Thin", "Bulk", "Belly")).items()}
        d = SAVE if clay or only else ROWS
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "%s.json" % self.short), "w", encoding="utf8", newline="\n") as f:
            json.dump(row, f, indent=1, ensure_ascii=False)
        print("[G161] %s: %d tris, shapes %s" % (self.name, self.tris, ", ".join(moved_)))
        if self.slot == "Top" and not self.npc and not clay and not only and (X(V)[T_] > .285).all(1).sum() > 60:
            self.export_arms("Av_FP_" + self.short)
        return ob

    @staticmethod
    def _waist(ob, V):
        """What is over the hip joint (z .636) goes with the pelvis, not with the thighs: V3's skin has thigh in it up to the chest, and a running
        fat man's belt swung out with his legs. Higher up the spine takes its share."""
        g = {v.name.split(":")[-1]: v for v in ob.vertex_groups}
        legs = {g[n].index: g[n] for n in ("LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg") if n in g}
        keep, up = step(.70, .55, V[:, 2]), step(.72, .88, V[:, 2]) * F(.75)
        for v in ob.data.vertices:
            i = v.index
            if keep[i] > .999:
                continue
            old = [(q.group, q.weight) for q in v.groups if q.group in legs and q.weight > 0]
            lost = sum(w for _, w in old) * float(1 - keep[i])
            if lost <= 0:
                continue
            for j, w in old:
                if keep[i] < .01:
                    legs[j].remove([i])
                else:
                    legs[j].add([i], w * float(keep[i]), "REPLACE")
            g["Hips"].add([i], lost * float(1 - up[i]), "ADD")
            if up[i] > 0:
                g["Spine"].add([i], lost * float(up[i]), "ADD")
        # the flank has arm in it: a swinging arm pulled a spike out of a wide shirt. The arms lie at z 1.07 in the rest pose, so nothing down here is sleeve
        arms = {v.index: v for v in ob.vertex_groups if any(w in v.name for w in ("Shoulder", "Arm", "Hand"))}
        keep = step(.80, .95, V[:, 2])
        for v in ob.data.vertices:
            if keep[v.index] > .999 or abs(V[v.index, 0]) > .30:                                    # (a thumb may hang as low)
                continue
            old = [(q.group, q.weight) for q in v.groups if q.group in arms and q.weight > 0]
            lost = sum(w for _, w in old) * float(1 - keep[v.index])
            for j, w in old:
                arms[j].add([v.index], w * float(keep[v.index]), "REPLACE")
            if lost > 0:
                g["Spine1"].add([v.index], lost, "ADD")

    @staticmethod
    def _with_chin(V, n):
        """Fat, Thin and Bulk of a beard: it goes with the skin of the jaw it grows on, however far down it hangs (the trunk's swelling tore it off), and a little ahead of the chest."""
        from mathutils.kdtree import KDTree
        B = np.load(os.path.join(SAVE, "_Av_Body.npz"))["V"]
        B = B[(B[:, 2] > 1.215) & (B[:, 2] < 1.50) & (B[:, 1] < .06)]
        D = WARPS[n][0](B)
        t = KDTree(len(B))
        for i, b in enumerate(B):
            t.insert(b.tolist(), i)
        t.balance()
        out = np.empty_like(V)
        for i, q in enumerate(V):
            hit = t.find_n(q.tolist(), 24)
            w = np.array([1 / (h[2] ** 2 + 4e-4) for h in hit], F)
            out[i] = (D[[h[1] for h in hit]] * w[:, None]).sum(0) / w.sum()
        ahead = dict(Fat=.026, Bulk=.036).get(n, 0)
        out[:, 1] -= F(ahead) * step(1.20, 1.06, V[:, 2])
        return out

    @staticmethod
    def ue_dir(d):
        return [round(float(v) * 100, 3) for v in (d[0], -d[1], d[2])]

    def _export(self, ob, path):
        if "_FP" in os.path.basename(path):
            clean_cut(ob, self.cx, "_FPArms" in path)
        bpy.ops.object.select_all(action="DESELECT")
        self.arm.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False,
                                 axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")

    def export_arms(self, name, root=.285):
        """The same mesh cut to what the owner sees of himself: both arms from the middle of the upper arm on, carried by the arm bones alone.
        Same UVs, so it wears the same sheets; it keeps the shapes. Every Top writes its sleeves by itself (SK_Av_FP_<name>)."""
        o2 = self.ob.copy()
        o2.data = self.ob.data.copy()
        o2.name = o2.data.name = "SK_" + name
        bpy.context.scene.collection.objects.link(o2)
        o2.parent = self.arm
        me = o2.data
        keep = (X(self.V)[self.T] > min(root, CUT - .070)).all(1)                                    # long triangles must not leave gaps in the cut
        # of that only what goes round an arm: no ears, no flank, no edge of a waistcoat
        at = [A(*(self.arm.matrix_world @ self.arm.data.bones[K.PRE + b].head_local)) - A(self.cx, 0, 0) for b in ("LeftArm", "LeftForeArm", "LeftHand")]
        lab = np.arange(len(self.V))
        F_ = self.T[keep]
        for _ in range(400):
            new = lab.copy()
            np.minimum.at(new, F_.ravel(), np.repeat(lab[F_].min(1), 3))
            if (new == lab).all():
                break
            lab = new
        for c in np.unique(lab[F_]):
            f = keep & (lab[self.T[:, 0]] == c)
            P = np.abs(self.V[self.T[f]].mean(1) * A(1, 0, 0)) + self.V[self.T[f]].mean(1) * A(0, 1, 1)
            t = np.clip((P[:, 0] - at[0][0]) / (at[2][0] - at[0][0]), 0, 1)[:, None]
            off = np.hypot(*(P - (at[0] * (1 - t) + at[2] * t))[:, 1:].T)
            good = P[:, 0].max() > .36 and np.median(off) < .13
            if f.sum() > 40:
                print("[G161]   %s piece of %d tris, x %.2f..%.2f, %.3f from the arm: %s" % (name, f.sum(), P[:, 0].min(), P[:, 0].max(), np.median(off), "kept" if good else "cut"))
            if not good:
                keep &= ~f
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.where(~keep)[0]], context="FACES")
        bm.to_mesh(me)
        bm.free()
        for k in list(me.shape_keys.key_blocks[1:]) if me.shape_keys else []:                       # the face's shapes do nothing here
            p, q = np.empty(len(me.vertices) * 3, F), np.empty(len(me.vertices) * 3, F)
            k.data.foreach_get("co", p)
            me.shape_keys.key_blocks[0].data.foreach_get("co", q)
            if np.abs(p - q).max() < 2e-4:
                o2.shape_key_remove(k)
        g = {v.name: v.index for v in o2.vertex_groups}
        body_ = [i for k, i in g.items() if not any(q in k for q in ("LeftArm", "LeftForeArm", "LeftHand", "RightArm", "RightForeArm", "RightHand"))]
        for v in me.vertices:
            lost = [(q.group, q.weight) for q in v.groups if q.group in body_ and q.weight > 0]
            if lost:
                o2.vertex_groups[g[K.PRE + ("LeftArm" if v.co.x - self.cx > 0 else "RightArm")]].add([v.index], sum(w for _, w in lost), "ADD")
                for i, _ in lost:
                    o2.vertex_groups[i].remove([v.index])
        self._export(o2, os.path.join(AV_OUT, "SK_%s.fbx" % name))
        print("[G161] SK_%s: %d tris, %d shapes" % (name, len(me.polygons), len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0))


CUT = .285                                                                                          # where the owner's own arms end


def drop_scraps(bm, s, cx, least=.36):
    """After the cut: what no longer hangs on the arm (the hem of a wide shirt) floated in his view."""
    seen, gone = set(), []
    for v0 in bm.verts:
        if v0 in seen or (v0.co.x - cx) * s <= 0:
            continue
        piece, todo = [], [v0]
        seen.add(v0)
        while todo:
            v = todo.pop()
            piece.append(v)
            for e in v.link_edges:
                o = e.other_vert(v)
                if o not in seen:
                    seen.add(o)
                    todo.append(o)
        if max((v.co.x - cx) * s for v in piece) < least:
            gone += piece
    if gone:
        print("[G167] scraps dropped: %d verts" % len(gone))
        bmesh.ops.delete(bm, geom=gone, context="VERTS")


def clean_cut(ob, cx, cap, rim=.0085, deep=.050):
    """G-167: his arms end in a straight cut at |x| = CUT (teeth of triangles stood there). A sleeve's edge turns in by the cloth's thickness and has an inside for the
    first centimetres; the bare arm gets a lid (cap)."""
    me, bm = ob.data, bmesh.new()
    co = np.empty(len(me.vertices) * 3, F)
    me.vertices.foreach_get("co", co)
    if np.abs(co[::3] - cx).min() > CUT - 5e-4:
        bm.free()
        return                                                                                      # cut already
    bm.from_mesh(me)
    layers = [bm.verts.layers.shape[k] for k in bm.verts.layers.shape.keys()]

    def shift(v, d):
        v.co += d
        for l in layers:
            v[l] = v[l] + d
    for s in (1, -1):
        side = [f for f in bm.faces if (f.calc_center_median().x - cx) * s > 0]
        r = bmesh.ops.bisect_plane(bm, geom=list({v for f in side for v in f.verts}) + list({e for f in side for e in f.edges}) + side, dist=1e-5,
                                   plane_co=(cx + s * CUT, 0, 0), plane_no=(s, 0, 0), clear_inner=True)
        drop_scraps(bm, s, cx)
        edge = [e for e in r["geom_cut"] if e.is_valid and isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) == 1]
        vs = list({v for e in edge for v in e.verts})
        if len(vs) < 6:
            continue
        c = sum((v.co for v in vs), Vector()) / len(vs)
        for lap in ((0,) if cap else (0, 1)):
            r = bmesh.ops.extrude_edge_only(bm, edges=edge)["geom"]
            new = {v for v in r if isinstance(v, bmesh.types.BMVert)}
            for v in new:
                q = Vector((0, c.y - v.co.y, c.z - v.co.z))
                shift(v, q * .999 if cap else q.normalized() * min(rim, q.length * .5) if lap == 0 else Vector((s * deep, 0, 0)))
            for f in (q for q in r if isinstance(q, bmesh.types.BMFace)):
                f.smooth = lap == 1
                f.normal_update()
                m = f.calc_center_median()
                if f.normal.dot(Vector((-s, 0, 0)) if lap == 0 else Vector((0, c.y - m.y, c.z - m.z))) < 0:
                    f.normal_flip()
            edge = [e for e in r if isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) == 1 and all(v in new for v in e.verts)]
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    print("[G167] clean cut: %d tris" % len(bm.faces))
    bm.to_mesh(me)
    bm.free()


# ================================================================================================ paint helpers for tinted surfaces
def tinted(col, a=None, b=None, c3=None, rough=.8, metal=0., like=None):
    """paint() result with tint weights. a, b, c3: (n,) or scalars."""
    n = len(col)
    w = [np.broadcast_to(np.asarray(0. if v is None else v, F), (n,)) for v in (a, b, c3)]
    return dict(col=col, rough=rough, metal=metal, M=np.stack(w, 1))


def wool(c, seed=0, dirt=.10, tone=1.0):
    """Tintable cloth: the jumpsuit's worn look without its colour. Returns (colour, d): give 1 - d as the tint weight (d is 0: dirt darkens under the tint)."""
    base_c, lt, dk = GREY * F(tone), hexc("#EFECE6") * F(min(tone, 1.05)), hexc("#77726B") * F(tone)
    col = orange(c, seed, 0., None, base_c, lt, dk)
    d = np.clip(step(.55, .80, fbm(c.P, 9, 3, seed + 40)) * dirt * 4 + dirt * .5, 0, .8)
    return col * mix(A(1, 1, 1), A(.66, .57, .45), d), np.zeros(len(col), F)


THREAD_, SEAM_ = hexc("#F4EFE4"), hexc("#5A554F")                                                   # sewing thread and the dark of a seam on tinted cloth


def tinted_pocket(solid, pts, flap=None, lift=.0045, bulge=0., seed=0, ch=0, knob=(hexc("#A98A55"), hexc("#4E3A1E"), hexc("#E9D3A0"))):
    """[(sdf, paint)] of a sewn-on pocket and its flap (outlines in x, z) in tint channel ch. For T.many()."""
    items = pocket(solid, pts, flap, lift, bulge, lambda c: GREY[None].repeat(len(c.P), 0))
    rg = [poly_xz_(o) for o in ([pts, flap] if flap else [pts])]

    def st(reg, two):
        def p(c):
            col, dirt = wool(c, seed)
            d, al = reg(c.P), c.P[:, 0] + c.P[:, 2]
            for o in (.0055, .0105)[:1 + two]:
                col = mix(col, THREAD_, stitches(d + F(o), al, .0092, .0011) * .8)
            M = np.zeros((len(c.P), 3), F)
            M[:, ch] = 1 - dirt
            return dict(col=mix(col, hexc("#EFECE6"), bell(d, -.001, .002) * .45), rough=.86, M=M)
        return p
    out = [(items[0][0], st(rg[0], True))]
    if flap:
        out += [(items[1][0], st(rg[1], False)), (items[2][0], lambda c: T.metal(c, *knob, 2, .4))]
    return out


def poly_xz_(pts):
    return T.poly_xz(pts, .05, False)


def tinted_hair(seed=0, rough=.60, tone=1.0):
    """Tintable hair: light grey locks, tint weight 1."""
    f = hair_paint(hexc("#8F8B87") * F(tone), hexc("#E2DED8") * F(tone), seed, rough)

    def g(c):
        r = f(c)
        return dict(r, M=A(1, 0, 0))
    return g


# ================================================================================================ pictures
SKIN_DEMO, CLIPS = (.98, .93, .90), dict(idle=("Idle", .1), run=("Run", .3), walk=("Walk", .25), sit=("Sit_Boat", .5), crouch=("Crouch_Walk", .4), swim=("Swim", .3), carry=("Carry", .5), reach=("Reach", .5), dig=("Dig", .5))
WEAR = dict(Top=("Top_Jumpsuit", ("#C2601F", "#C2601F")), Pants=("Pants_Jumpsuit", ("#C2601F", "#C2601F")), Shoes=("Shoes_WorkBoot", ("#3A3231", "#3A3231")), Brows=("Brows_Straight", ("#3A2519", "#3A2519")))


def _mat(name, tex, tints):
    m = bpy.data.materials.new(name)
    K.textured(m, {k: tex[k] for k in ("BC", "N", "ORM")} if tex else None)
    if not tex:
        return m
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    src = bs.inputs["Base Color"].links[0].from_socket
    orm = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image.filepath.endswith("_ORM.png"))
    mk = nt.nodes.new("ShaderNodeTexImage")
    mk.image = bpy.data.images.load(tex["M"])
    mk.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mk.outputs[0], sep.inputs[0])
    lin = lambda h: tuple((float(v) / 12.92 if v < .04045 else ((float(v) + .055) / 1.055) ** 2.4) for v in (hexc(h) if isinstance(h, str) else h)) + (1,)
    for w, t in [(sep.outputs[i], t) for i, t in enumerate(tints[:3])] + [(orm.outputs["Alpha"], SKIN_DEMO if len(tints) < 4 else tints[3])]:
        mx_ = nt.nodes.new("ShaderNodeMix")
        mx_.data_type, mx_.blend_type = "RGBA", "MULTIPLY"
        i = [s for s in mx_.inputs if s.type == "RGBA"]
        nt.links.new(w, mx_.inputs[0])
        nt.links.new(src, i[0])
        i[1].default_value = lin(t)
        src = next(s for s in mx_.outputs if s.type == "RGBA")
    nt.links.new(src, bs.inputs["Base Color"])
    return m


def tex_of(name):
    t = {k: os.path.join(K.TEX, "T_%s%s_%s.png" % (PREFIX, name, k)) for k in ("BC", "N", "ORM", "M")}
    return t if all(os.path.exists(p) for p in t.values()) else None


def picture(parts, out, views=("front", "back", "face", "side"), looks=({},), tile=520, cols=None, samples=24, clay=False, wear=None):
    """Contact sheet, one row per look. parts: [(name, tints) or name]; missing slots are filled from `wear` (default WEAR) when they exist.
    looks: [dict(shapes={..}, clip="run", tints={slot: (..)})]. views: front, back, face, side, faceside, top, feet, or (direction, target, height)."""
    wear = dict(WEAR if wear is None else wear)
    items = {}
    for p in parts:
        n, t = (p, ("#C2601F", "#D8C7A0")) if isinstance(p, str) else p
        n = n[len(PREFIX):] if n.startswith(PREFIX) else n
        items[n.split("_")[0]] = (n, t)
    for s, v in wear.items():
        items.setdefault(s, v)
    items.setdefault("Body", ("Body", ("#FFFFFF", "#FFFFFF", "#6B4423")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    arms, obs = [], []
    for s, (n, t) in items.items():
        f = next((q for q in ((os.path.join(SAVE, "SK_%s%s.fbx" % (PREFIX, n)),) if clay else ()) + (os.path.join(AV_OUT, "SK_%s%s.fbx" % (PREFIX, n)),) if os.path.exists(q)), None)
        if not f:
            print("[G161] picture: no", n)
            continue
        old = set(sc.objects)
        bpy.ops.import_scene.fbx(filepath=f)
        new = [o for o in sc.objects if o not in old]
        arms += [o for o in new if o.type == "ARMATURE"]
        o = next(o for o in new if o.type == "MESH")
        o.data.materials.clear()
        o.data.materials.append(_mat("M_" + n, None if clay else tex_of(n), t))
        o["slot"] = s
        obs.append(o)
    studio(sc)
    sc.cycles.samples = samples
    sc.render.resolution_x = sc.render.resolution_y = tile
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens = cam, 70
    V = dict(front=((.40, -1, .10), (0, 0, .90), 1.95), back=((-.6, 1, .20), (0, 0, .90), 1.95), face=((.38, -1, .02), (0, -.05, 1.47), .66), side=((-1, -.12, .04), (0, 0, .90), 1.95),
             faceside=((-1, -.22, .04), (0, .02, 1.47), .70), top=((.2, -1, 1.3), (0, .02, 1.50), .75), feet=((.5, -1, .35), (0, 0, .20), .70), chest=((.30, -1, .10), (0, 0, .95), .90), straight=((0, -1, .05), (0, 0, .90), 1.95))
    shots = []
    cx = K.RIGS["prisoner"]["cx"]
    with K.heavy():
        for lk in looks:
            sh = dict(lk.get("shapes", {}))
            if "Hat" in items and "UnderHat" not in sh:
                sh["UnderHat"] = 1.
            for o in obs:
                if o.data.shape_keys:
                    for kb in o.data.shape_keys.key_blocks[1:]:
                        kb.slider_min, kb.slider_max = -2, 2
                        kb.value = sh.get(kb.name, 0.)
            hp = None
            for a in arms:
                if lk.get("clip"):
                    c, at = CLIPS[lk["clip"]] if lk["clip"] in CLIPS else lk["clip"]
                    use_clip(a, os.path.join(K.RIGGED, "Anim_Prisoner_V3_%s.fbx" % c), at)
                    hp = a.pose.bones[K.PRE + "Hips"].head.copy()
                else:
                    for pb in a.pose.bones:
                        pb.matrix_basis.identity()
            for v in views:
                d, tg, h = V[v] if isinstance(v, str) else v
                if hp is not None and h > 1:
                    tg = (hp.x - cx, hp.y, max(hp.z + .10, .55))
                d = Vector(d).normalized()
                cam.location = Vector(tg) + Vector((cx, 0, 0)) + d * h * 70 / 36
                cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
                sc.render.filepath = os.path.join(SAVE, "_shot_%d.png" % os.getpid())
                bpy.ops.render.render(write_still=True)
                shots.append(load_png(sc.render.filepath))
    os.remove(os.path.join(SAVE, "_shot_%d.png" % os.getpid()))
    cols = cols or len(views)
    while len(shots) % cols:
        shots.append(np.full((tile, tile, 3), .3, F))
    rows = [np.concatenate(shots[i:i + cols], 1) for i in range(0, len(shots), cols)]
    out = out if os.path.isabs(out) else os.path.join(SAVE, out)
    save_png(np.concatenate(rows[::-1], 0), out)
    print("[G161] picture", out)
    return out


HEADS = ({}, dict(shapes=dict(HeadSize=1., HeadWide=1., Jaw=1., Cheeks=1., NoseSize=1., MouthWide=1.)), dict(shapes=dict(HeadSize=-1., HeadWide=-1., Jaw=-1., NoseSize=-1., MouthCurve=1., MouthWide=-1.)), dict(shapes=dict(Fat=1., MouthCurve=-1.)))
BODIES = ({}, dict(shapes=dict(Thin=1.)), dict(shapes=dict(Fat=1.)), dict(shapes=dict(Bulk=1.)), dict(shapes=dict(Fat=1., Belly=1., Bulk=.6)))


def run(items):
    """Command line of a part script. items: {name: fn() -> Avatar}. -- <names or all> [clay] [paint] [pic] [tex=512]"""
    a = T.ARGS
    opt = {k.split("=")[0]: k.split("=")[1] for k in a if "=" in k}
    names = [n for n in items if n in a or "all" in a or any(n.startswith(q) for q in a if q.endswith("_"))]
    for n in names:
        av = items[n]()
        av.arms_only, av.skin_only = "arms" in a, "skin" in a
        if av.arms_only and (av.npc or av.slot != "Top"):
            continue
        av.build(clay="clay" in a, reuse="paint" in a, tex=int(opt["tex"]) if "tex" in opt else None, only=opt["only"].split(",") if "only" in opt else None)


import avatar_look_g167 as LOOK  # noqa: E402  (at the end: it needs what stands above)
