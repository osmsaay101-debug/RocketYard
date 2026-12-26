"""
G-54: the prisoner Koca (Prisoner_G50_1), rebuilt in the ship traders' style with the traders' helpers.

  blender -b --factory-startup -P Tools/Blender/build_prisoners_g54.py -- koca [fp] [clay] [paint] [tex=1024] [tile=400] [noposes] [noextra]

Writes SourceArt/Art/Characters/G50/SK_Prisoner_G50_1.fbx, Textures/T_Prisoner_G50_1_BC/N/ORM.png, the contact sheet
Saved/G50/char/Prisoner_G50_1.png and the row for the looks table in Saved/G50/prisoners/looks.json.
Tools: character_kit_g50.py (volumes, UVs, paint) and build_traders_g50.py (face, body, hands, cloth ...), both only imported.

Two rules of the game sit in this file:
  * the first-person arm wears this texture on V3's own arm, whose sleeve roll lies at |x| .41 .. .50. forearms() paints a cuff there;
    on the third-person body a real sleeve or strap covers that place.
  * the headlamp's strap has a fixed size (RIN: inner radius by direction). tuck() presses hair and hats in under it.
"""
import json
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
import hand_g55 as H  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403

HERE = os.path.join(ROOT, "Saved", "G50", "prisoners")
CARD_BONE = "Spine1"                        # ACH_Prisoner hangs the number on this bone
OR, OR_LT, OR_DK = hexc("#B9501A"), hexc("#DC8038"), hexc("#64260F")      # prison orange: rich, a little rusty
FADE, THREAD = hexc("#D59A62"), hexc("#EBC38C")
INK = hexc("#243B49")
XC = .505                                   # end of the painted cuff of the first-person arm


# ================================================================================================ hair in locks
class Locks:
    """Tapering, curved locks, each a tube with its own hair direction. items: [(points, radii)]; twist: depth of a corkscrew groove."""
    def __init__(self, items, n=4, centre=(0, .03, 1.52), twist=0., pitch=.03, k=0.):
        self.C, self.ref = [], []
        for p, r in items:
            c = curve(np.concatenate([np.array(p, F), np.array(r, F)[:, None]], 1), n)
            c[:, 3] = np.maximum(c[:, 3], .0010)
            self.C.append(c)
            m = c[len(c) // 2, :3] - A(*centre)
            self.ref.append(m / np.sqrt((m ** 2).sum()))
        self.twist, self.pitch, self.k = twist, pitch, k

    def _one(self, q, i):
        c = self.C[i]
        best, v, ax, off, rad, run = np.full(len(q), 9, F), np.zeros(len(q), F), np.zeros((len(q), 3), F), np.zeros((len(q), 3), F), np.zeros(len(q), F), 0.
        for a, b in zip(c, c[1:]):
            ba, pa = b[:3] - a[:3], q - a[:3]
            L = math.sqrt(float(ba @ ba)) + 1e-9
            h = np.clip(pa @ ba / F(L * L), 0, 1)
            o = pa - h[:, None] * ba
            r = a[3] + h * (b[3] - a[3])
            d = norm(o) - r
            m = d < best
            best[m], v[m], ax[m], off[m], rad[m] = d[m], (run + h * L)[m], ba / L, o[m], r[m]
            run += L
        e1 = self.ref[i] - ax * (ax @ self.ref[i])[:, None]
        e1 = e1 / (norm(e1)[:, None] + F(1e-6))
        w = np.arctan2(np.einsum("ij,ij->i", off, np.cross(ax, e1)), np.einsum("ij,ij->i", off, e1))
        if self.twist:
            best = best + F(self.twist) * (.5 + .5 * np.cos(w - TAU * v / self.pitch + i)) * np.clip(rad / .012, 0, 1)
        return best, w * F(max(float(c[:, 3].max()), .006)), v                              # one radius for the whole lock: the hairs run to the tip

    def near(self, P):
        """distance, metres round the lock, metres along it, which lock."""
        d, w, v, k = np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros(len(P), F), np.full(len(P), -1)
        for i, c in enumerate(self.C):
            m = np.where(((P > c[:, :3].min(0) - .045) & (P < c[:, :3].max(0) + .045)).all(1))[0]
            if len(m):
                a, b, e = self._one(P[m], i)
                o = a < d[m]
                n = m[o]
                if self.k:
                    d[m] = smin(d[m], a, self.k)
                    d[n] = np.minimum(d[n], a[o])
                else:
                    d[n] = a[o]
                w[n], v[n], k[n] = b[o], e[o], i
        return d, w, v, k

    def __call__(self, P):
        return self.near(P)[0]

    def detail(self, base=None, uv0=None, amp=.0018, f=190., stretch=.10):
        """Relief of the hairs: along each lock, and by uv0(P) -> (across, along) on the mass between them."""
        def h(P):
            d, w, v, k = self.near(P)
            s = strands(w + k * F(.31), v, 4, f, stretch)
            if base is not None:
                u, t = uv0(P)
                s = np.where(d < base(P) + .0015, s, strands(u, t, 6, f, stretch))
            return F(amp) * s
        return h

    def paint(self, b, light, seed=0, rough=.6, tip=None, spread=.22, grey=None):
        base = hair_paint(b, light, seed, rough, grey)

        def f(c):
            r = base(c)
            d, w, v, k = self.near(c.P)
            t = np.sin(k * 12.9898 + seed) * 43758.5453 % 1
            col = r["col"] * (1 + spread * (t - .5) * (d < .02))[:, None]
            if tip is not None:
                n = np.array([norm(np.diff(x[:, :3], axis=0)).sum() for x in self.C] + [1.], F)
                col = mix(col, tip, step(.55, 1.0, v / n[k]) * (d < .02) * .6)
            return dict(col=col, rough=r["rough"])
        return f


# ================================================================================================ the headlamp's strap
RIN = ([0, 15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180], [.162, .163, .168, .176, .180, .182, .182, .182, .185, .191, .203, .211, .216])


def strap_in(P, L):
    """> 0 outside the inner face of the strap round L (seen from above)."""
    a = np.degrees(np.arctan2(np.abs(P[:, 0] - L[0]), -(P[:, 1] - L[1])))
    return (np.hypot(P[:, 0] - L[0], P[:, 1] - L[1]) - np.interp(a, *RIN)).astype(F)


def tuck(P, d, L, h=.033, k=.010, gap=.0012):
    """Presses a volume in under the strap: nothing stands out of the ring at its height."""
    return smax(d, -np.maximum(-strap_in(P, L) - F(gap), np.abs(P[:, 2] - L[2]) - F(h)), k)


# ================================================================================================ cloth
def crumple(P, amp, zone, f=(6, 6, 24), seed=0, turn=None, sharp=1.7):
    """Gathered cloth: broken, crossing creases of uneven height instead of ripples. f: folds per metre, high along the squeezed axis."""
    q = P if turn is None else P @ turn
    q = q + F(.030) * (vnoise(P, 11, seed + 3)[:, None] - .5)
    r = (1 - np.abs(2 * vnoise(q, f, seed) - 1)) ** sharp + .45 * (1 - np.abs(2 * vnoise(q, tuple(v * 1.9 for v in f), seed + 1) - 1)) ** sharp
    return F(amp * 1.45) * zone * (r - .35)


def slacks(b, torso, puff=.012, hem=.15, waist=.72, seed=0, ankle=1.0, knee=1.0, bag=0., extra=None):
    """Trousers with gathered cloth at hip, knee and ankle, not mirrored."""
    def f(P):
        z = P[:, 2]
        d = smin(torso(P), b.legs(P), .055) - F(puff) - bag * step(.62, .40, z)
        d = d - crumple(P, .0150 * ankle, step(.36, .20, z), (7, 7, 27), 2 + seed)
        d = d - crumple(P, .0105 * knee, bell(z, .425, .065), (8, 8, 25), 7 + seed)
        d = d - crumple(P, .0080, bell(z, .60, .05) * step(.30, .10, np.abs(P[:, 0])), (9, 9, 16), 11 + seed, rotm(0, 35, 0))
        d = smax(smax(d, hem - z, .006), z - waist, .006)
        return extra(P, d) if extra else d
    return f


def cuff_uv(P):
    """metres round the arm (0 on top), |x|."""
    return (np.arctan2(P[:, 1] - .10, P[:, 2] - 1.058) * .078).astype(F), np.abs(P[:, 0])


def collar(solid, r=(.150, .160), front_=((.060, 1.225), (.128, 1.205), (.205, 1.085), (.170, 1.030), (.112, 1.062), (.093, 1.130)), zc=1.180, hw=.050, by=.06, lift=.0085, half=.0060, tip=0.):
    def f(P):
        q = mx(P)
        s = smin(solid(P), cone(P, (0, .10, 1.10), (0, .060, 1.28), *r), .03)
        z = P[:, 2] - tip * P[:, 0]
        fl = np.maximum(polygon(np.stack([q[:, 0], z], 1), front_), P[:, 1] - by - .03)
        bk = np.maximum(np.abs(z - zc - .02 * bell(P[:, 0], 0, .1)) - hw, by - P[:, 1])
        return smax(np.abs(s - lift) - half, np.minimum(fl, bk), .006)
    return f


class Seams:
    """Sewing lines on a garment. Each entry: P -> (signed distance, length along it); mask: P -> 0..1 where it counts."""
    def __init__(self, *lines):
        self.lines = lines

    def eval(self, P):
        d, a = np.full(len(P), 9, F), np.zeros(len(P), F)
        for f in self.lines:
            e, l = f(P)
            m = np.abs(e) < np.abs(d)
            d[m], a[m] = e[m], np.broadcast_to(l, (len(P),))[m]
        return d, a

    def detail(self, P):
        d, a = self.eval(P)
        pk = .5 + .5 * np.sin(a * 290 + 3 * vnoise(P, 40, 5))                          # the thread pulls the cloth together
        return -.0022 * bell(d, 0, .0016) + .0013 * bell(np.abs(d), .0062, .0045) * (.55 + .45 * pk) + .0008 * stitches(np.abs(d) - .0062, a, .0092, .0011)

    def paint(self, col, c, dark=OR_DK, thread=THREAD):
        d, a = self.eval(c.P)
        wear = step(.35, .7, vnoise(c.P, 45, 9))
        col = mix(col, OR_LT * 1.12 if thread is THREAD else col * 1.25, bell(np.abs(d), .0095, .0045) * .38 * wear)      # rubbed pale on the ridge
        col = mix(col, dark, bell(d, 0, .0017) * .85)
        return mix(col, thread, stitches(np.abs(d) - .0062, a, .0092, .0011) * .85)


def line_x(x0, zone, off=0.):
    return lambda P: (np.where(zone(P), P[:, 0] - x0, 9).astype(F), P[:, 2])


def path_xz(pts, side=-1, mirror=False, closed=False):
    """A line drawn on the front (side -1) or back (+1) of the body in (x, z)."""
    def f(P):
        U = np.stack([np.abs(P[:, 0]) if mirror else P[:, 0], P[:, 2]], 1)
        d, a = polyline(U, pts, closed)
        return np.where((P[:, 1] - .08) * side > 0, d, 9).astype(F), a
    return f


def side_seam(z0, z1):
    """Down the outside and the inside of each trouser leg."""
    def f(P):
        z = P[:, 2]
        on = (z > z0) & (z < z1) & (np.abs(P[:, 0]) < .33)
        return np.where(on, P[:, 1] - .075 - .02 * np.sin(z * 9), 9).astype(F), z
    return f


class Patches:
    """Sewn-on patches on front (side -1) or back (1): [((x, z), points, colour, side, thread)]."""
    def __init__(self, items):
        self.it = items

    def eval(self, P):
        best, al, k = np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros(len(P), int)
        for i, ((cx, cz), pts, _, side, _) in enumerate(self.it):
            U = np.stack([P[:, 0] - cx, P[:, 2] - cz], 1)
            d = np.where((P[:, 1] - .08) * side > 0, polygon(U, pts), 9)
            a = polyline(U, pts, True)[1]
            m = d < best
            best[m], al[m], k[m] = d[m], a[m], i
        return best, al, k

    def lift(self, P, h=.0035):
        return F(h) * step(.0025, -.0025, self.eval(P)[0])

    def detail(self, P):
        d, a, _ = self.eval(P)
        return .0016 * step(.0012, -.0012, d) - .0011 * bell(d, -.007, .0030) + .0013 * stitches(d + .007, a, .0125, .0016, .5)

    def paint(self, col, c, dark=OR_DK):
        P = c.P
        d, a, k = self.eval(P)
        pc = np.stack([p[2] for p in self.it])[k]
        w = .5 + .5 * np.sin(P[:, 0] * 900) * np.sin(P[:, 2] * 900)
        chk = np.maximum(step(.30, .36, np.abs((P[:, 0] / .017) % 1 - .5)), step(.30, .36, np.abs((P[:, 2] / .017 + .2) % 1 - .5)))
        pc = pc * (.80 + .34 * fbm(P, 25, 3, 7) + .10 * w + .22 * chk * (k % 2 == 1))[:, None]
        pc = mix(pc, pc * 1.35 + F(.03), bell(d, -.002, .0025) * .6 * step(.3, .6, vnoise(P, 90, 4)))       # frayed rim
        col = mix(col, dark * .8, bell(d, .0025, .0035) * .8)
        col = mix(col, pc, step(.0012, -.0012, d))
        th = np.stack([p[4] for p in self.it])[k]
        return mix(col, th, stitches(d + .007, a, .0125, .0016, .5) * .95)


SEG = dict(zip("0123456789", ("abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgedc", "abc", "abcdefg", "abcdfg")))


def digits(U, s, h=.02, t=.0040):
    """< 0 on stencilled figures, centred on U = 0 (U: right, up)."""
    w, p, d = h * .52, h * .82, np.full(len(U), 9, F)
    B = lambda x, y, a, b: np.maximum(np.abs(U[:, 0] - x) - a, np.abs(U[:, 1] - y) - b)
    g = t * .30
    for i, ch_ in enumerate(s):
        x = (i - (len(s) - 1) / 2) * p
        S = dict(a=(x, h / 2, w / 2 - g, t / 2), g=(x, 0, w / 2 - g, t / 2), d=(x, -h / 2, w / 2 - g, t / 2), b=(x + w / 2, h / 4, t / 2, h / 4 - g), c=(x + w / 2, -h / 4, t / 2, h / 4 - g),
                 f=(x - w / 2, h / 4, t / 2, h / 4 - g), e=(x - w / 2, -h / 4, t / 2, h / 4 - g))
        for k in SEG[ch_]:
            d = np.minimum(d, B(*S[k]))
    return d


def number_patch(at, text, w=.041, h=.0165, tilt=0.):
    """White cloth strip with the prison number, sewn on the chest: (paint(col, c), detail(P))."""
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

    def uv(P):
        x, z = P[:, 0] - at[0], P[:, 2] - at[1]
        U = np.stack([x * ct + z * st, -x * st + z * ct], 1)
        d = np.maximum(np.abs(U[:, 0]) - w, np.abs(U[:, 1]) - h) - .0012 * (vnoise(P, 160, 3) - .5)
        return U, np.where(P[:, 1] < .06, d, 9).astype(F)

    def paint(col, c):
        U, d = uv(c.P)
        b = hexc("#D8CDB4") * (.86 + .22 * fbm(c.P, 40, 3, 8) + .05 * np.sin(c.P[:, 0] * 1900) * np.sin(c.P[:, 2] * 1900))[:, None]
        g = digits(U, text, h * 1.18, .0042)
        b = mix(b, hexc("#2A2622"), step(.0004, -.0006, g) * (.55 + .4 * step(.28, .5, vnoise(c.P, 240, 6))))
        b = mix(b, hexc("#9A5A2C"), stitches(d + .0035, U[:, 0] + U[:, 1], .0062, .0008) * .8)
        col = mix(col, OR_DK * .8, bell(d, .0018, .0026) * .8)
        return mix(col, b, step(.0008, -.0008, d))
    return paint, lambda P: .0015 * step(.0010, -.0010, uv(P)[1]) - .0006 * bell(uv(P)[1], -.0035, .0016)


def back_number(text, z=.985, h=.066, x=0.):
    """Big stencilled number, half washed out, on the back."""
    def f(col, c):
        P = c.P
        d = digits(np.stack([-(P[:, 0] - x), P[:, 2] - z], 1), text, h, .0125) + .0012 * (vnoise(P, 120, 4) - .5)
        w = step(.32, .55, fbm(P, 24, 3, 13)) * .72 + .10
        return mix(col, hexc("#2B211C"), step(.0010, -.0010, d) * w * (P[:, 1] > .10))
    return f


def orange(c, seed=0, dirt=.10, wet=None, b=OR, lt=OR_LT, dk=OR_DK, fade=1.0):
    """Washed-out work cloth: sun-bleached on top, dark in the folds, twill, scuffs, spots, dust near the ground."""
    P, z = c.P, c.P[:, 2]
    col = cloth(c, b, lt, dk, seed, 1.35)
    col = mix(col, FADE, step(.52, .78, fbm(P, 5.5, 3, seed + 12)) * .30 * fade * (.5 + .5 * np.clip(c.up + .4, 0, 1)))
    col = mix(col, dk, step(.48, .28, fbm(P, 11, 3, seed + 14)) * .28)
    # threads as stretched noise: a plane wave (twill) draws contour rings on curved cloth, like wood grain
    th = vnoise(P, (760, 760, 130), seed + 1) + vnoise(P, (170, 170, 760), seed + 2) - 1
    col = col * (1 + .13 * th)[:, None]
    sc = step(.66, .84, vnoise(P @ rotm(25, 40, 10), (40, 40, 210), seed + 4)) * step(.52, .70, fbm(P, 10, 2, seed + 6))
    col = mix(col, FADE, sc * .55)                                                         # scuffs
    sp = step(.80, .88, vnoise(P, 26, seed + 17)) * step(.45, .6, vnoise(P, 6, seed + 18))
    col = mix(col, dk * .55, sp * .55)                                                     # oil
    g = dirt + .55 * step(.34, .13, z) + .22 * step(.60, .85, vnoise(P, 6, seed + 31))
    return grime(col, c, np.clip(g, 0, 1), hexc("#6A5037"), 22)


def twill(P, k=1.0):
    """Threads and small soft creases (no plane waves and no ridged(): both look like wood grain on cloth)."""
    th = vnoise(P, (760, 760, 130), 1) + vnoise(P, (170, 170, 760), 2) - 1
    return F(k) * (F(.00042) * th + F(.0016) * (fbm(P, (26, 26, 40), 3, 5) - .5))


def zipper(solid, edge, z0, z1):
    """Metal teeth along both open edges."""
    def f(P):
        e = np.abs(P[:, 0]) - edge(P[:, 2])
        r = np.maximum(smax(np.abs(e - .0005) - .0062, np.abs(solid(P) - .0020) - .0048, .003), P[:, 1] + .02)
        return np.maximum(r, np.maximum(P[:, 2] - z1, z0 - P[:, 2]))

    def paint(c):
        e = np.abs(c.P[:, 0]) - edge(c.P[:, 2])
        t = step(.25, .55, np.abs((c.P[:, 2] / .0078 + .5 * (c.P[:, 0] > 0)) % 1 - .5) * 2)
        m = T.metal(c, **STEEL)
        on = step(.0022, .0010, e) * t
        tape = hexc("#4A2413")
        return dict(col=mix(tape, m["col"], on), rough=mix(F(.9), m["rough"], on), metal=.8 * on)
    return f, paint


def pocket(solid, pts, flap=None, lift=.0045, bulge=0., paint=None, seed=0):
    """[(sdf, paint)] of a sewn-on pocket and its flap (outlines in x, z)."""
    paint = paint or (lambda c: orange(c, seed))
    reg = poly_xz(pts, .05, False)
    cx, cz = np.mean(np.array(pts), 0)
    bulged = (lambda P: solid(P) - F(bulge) * bell(np.hypot(P[:, 0] - cx, P[:, 2] - cz + .01), 0, .035)) if bulge else solid

    def st(rg, two=True):
        def p(c):
            col = paint(c)
            d = rg(c.P)
            al = c.P[:, 0] + c.P[:, 2]
            col = mix(col, THREAD, stitches(d + .0055, al, .0092, .0011) * .85)
            if two:
                col = mix(col, THREAD, stitches(d + .0105, al, .0092, .0011) * .6)
            return dict(col=mix(col, OR_LT * 1.15, bell(d, -.001, .002) * .45), rough=.86)
        return p
    o = [(sheet(bulged, reg, lift, .0050, .004), st(reg))]
    if flap:
        rf = poly_xz(flap, .05, False)
        o.append((sheet(bulged, rf, lift + .0060, .0045, .004), st(rf, False)))
        fx, fz = np.mean(np.array(flap), 0)
        p, n = front(bulged, fx, fz - .006)
        o.append((lambda P: button(P, p + n * F(lift + .012), n, .0085, .0034), lambda c: T.metal(c, hexc("#A98A55"), hexc("#4E3A1E"), hexc("#E9D3A0"), 2, .4)))
    return o


class Card:
    """The number card (laminated, in a steel frame with a crocodile clip) lying on a garment at (x, z)."""
    def __init__(self, ch, sdf, x, z, lift=.010, soft=.03, roll=0.):
        self.C = front(sdf, x, z)[0]
        self.N = grad(sdf, self.C[None], soft)[0]
        self.U = A(math.sin(math.radians(roll)), 0, math.cos(math.radians(roll)))
        self.U = self.U - self.N * float(self.N @ self.U)
        self.U /= np.sqrt((self.U ** 2).sum())
        self.R = np.stack([np.cross(self.U, self.N), self.N, self.U], 1)
        self.C = self.C + self.N * F(lift)
        self.face = (self.C + self.N * F(.0042), self.N, self.U)
        ch.add(Part("card", self.sdf, (self.C - .085, self.C + .085), self.paint, 420, None, CARD_BONE, .0024, uv=1.5, shade=.5, brush=.4, cast=False, hide=False))

    def loc(self, P):
        return (P - self.C) @ self.R

    def sdf(self, P):
        q = self.loc(P)
        d = box(q, (0, 0, 0), (.049, .0042, .0315), .003)
        d = np.minimum(d, np.maximum(box(q, (0, .003, 0), (.049, .003, .0315), .002), -box(q, (0, .004, 0), (.0445, .02, .027), .002)))
        d = np.minimum(d, box(q, (0, .002, .040), (.0125, .0050, .0125), .003))
        return np.minimum(d, cone(q, (-.008, .008, .046), (.008, .008, .046), .0032, .0032))

    def paint(self, c):
        q = self.loc(c.P)
        p = ((np.abs(q[:, 0]) < .0440) & (np.abs(q[:, 2]) < .0265) & (q[:, 1] > 0)).astype(F)
        rim = T.metal(c, hexc("#8E8A82"), hexc("#4A443C"), hexc("#D6D2C8"), 3, .4)
        w = hexc("#EFEBDF") * (1 - .05 * vnoise(c.P, 60, 2))[:, None]
        w = mix(w, hexc("#B9AA88"), step(.5, 1.0, np.maximum(np.abs(q[:, 0]) / .0440, np.abs(q[:, 2]) / .0265)) ** 2 * .30)
        return dict(col=mix(rim["col"], w, p), rough=mix(rim["rough"], F(.6), p), metal=.8 * (1 - p))


def follow_card(C):
    """bone_mix: the cloth round the card moves with the card's bone."""
    def f(V, W, ix):
        c = step(.12, .05, norm(V - C))
        K = np.zeros_like(W)
        K[:, ix[CARD_BONE]] = 1
        return W + (K - W) * c[:, None]
    return f


# ================================================================================================ arms, small things
def forearms(ch, b, SK, rad, cuff, extra=None, relief=None, relief_cuff=None, bulge=None, seed=5, tris=3500, puff=0., wrist=(.55, .64), xc=XC, root=.285, x0=-1., **kw):
    """V3's arms (so V3's UVs). |x| < xc wears `cuff(c)`: that is what the first-person arm shows on its sleeve roll. extra(c, r) paints on the skin."""
    T.hands(ch, SK, seed, root=root, puff=puff, tris=tris, extra=extra, **kw)
    a = ch.arms
    straight_arms(ch)
    p0, d0 = a["paint"], a["detail"]

    def paint(c):
        x = np.abs(c.P[:, 0])
        c.ao = np.where(x < xc + .03, np.maximum(c.ao, .88), c.ao)                 # the real sleeve must not darken the first-person one
        r = p0(c)
        s = step(xc + .0010, xc - .0010, x) * step(x0 - .0010, x0 + .0010, x)                 # x0: bare arm above the strap
        k = cuff(c)
        col = mix(r["col"], SK * A(.52, .40, .34), np.maximum(bell(x, xc + .003, .007) * (x > xc), bell(x, x0 - .003, .007) * (x < x0)) * .55)
        c.skin = np.broadcast_to(c.skin, (len(x),)) * (1 - s)
        return dict(col=mix(col, k["col"], s), rough=mix(np.broadcast_to(r["rough"], (len(x),)), k.get("rough", F(.85)), s), metal=np.broadcast_to(r.get("metal", F(0)), (len(x),)) * (1 - s) + k.get("metal", F(0)) * s)

    def detail(P):
        s = step(xc + .0010, xc - .0010, np.abs(P[:, 0])) * step(x0 - .0010, x0 + .0010, np.abs(P[:, 0]))
        h = d0(P) * (1 - s)
        if relief:
            h = h + relief(P) * (1 - s)
        return h + (relief_cuff(P) if relief_cuff else 0) * s
    sdf = (lambda P: b.arms(P, rad) - bulge(P)) if bulge else (lambda P: b.arms(P, rad))
    a.update(paint=paint, detail=detail, sdf=sdf, wrist=wrist)


def hairs(x, v, seed, cell=(.0052, .0021), length=.0088, width=.00023):
    """Single short hairs on the arm, x along it (to the hand), v round it: one curved, tapering stroke per cell, looking at the neighbours too."""
    out = np.zeros(len(x), F)
    i0, j0 = np.floor(x / cell[0]), np.floor(v / cell[1])
    rnd = lambda i, j, k: np.modf(np.abs(np.sin(i * 127.1 + j * 311.7 + k * 74.7 + seed) * 43758.547))[0]
    for di in (-2, -1, 0):
        for dj in (-1, 0, 1):
            i, j = i0 + di, j0 + dj
            a = .16 + .55 * (rnd(i, j, 1) - .5)
            px, pv = x - (i + rnd(i, j, 2)) * cell[0], v - (j + rnd(i, j, 3)) * cell[1]
            t = (px * np.cos(a) + pv * np.sin(a)) / (length * (.55 + .45 * rnd(i, j, 4)))
            d = np.abs(-px * np.sin(a) + pv * np.cos(a) - .0011 * (rnd(i, j, 5) - .3) * t * t)
            w = width * (1.15 - .75 * np.clip(t, 0, 1))
            out = np.maximum(out, step(w + .00013, w - .00010, d) * (t > 0) * (t < 1) * (rnd(i, j, 6) > .30))
    return out.astype(F)


def real_arms(ch, b, SK, rad, cuff, extra, relief, relief_cuff, bulge, xc, x0, tris=4800, vox=.0026, root=.225, hairy=.62, seed=5, shape=None, dx=(0, 0)):
    """G-55: arms with the hands of hand_g55.py, each arm a Part of its own; the finger bones move into them. cuff, extra ...: as in forearms().
    shape(P): the naked arm up to the wrist; dx: how much farther out the left and the right wrist are than on V3's skeleton."""
    for sd in H.sides(ch.J):
        H.set_bones(ch.arm, sd, ch.cx)
        s, n = sd.s, "Left" if sd.s > 0 else "Right"
        o = dx[0] if s > 0 else dx[1]

        def sdf(P, sd=sd, s=s, o=o):
            d = (shape(P) if shape else b.arms(P, rad)) - bulge(P)
            m = P[:, 0] * s > .52 + o
            if m.any():
                d[m] = smin(d[m], H.hand_local(sd.local(P[m]), not shape) * F(H.HK), .016)         # G-167: the shared body has its nails in the paint and the relief
            return smax(d, root - P[:, 0] * s, .003)

        def lines(P, sd=sd, s=s, o=o):
            fold, h, v, palm = (np.zeros(len(P), F) for _ in range(4))
            m = P[:, 0] * s > .545 + o
            if m.any():
                fold[m], h[m], v[m], palm[m] = H.hand_lines(sd.local(P[m]))
            return h * F(H.HK)

        def veins(P, s=s, o=o):
            w, x = cuff_uv(P)
            x = x - o
            w = w + .006 * (vnoise(P, 28, 9) - .5)
            v = [bell(w - a - k * (x - .54), 0, .0022) * step(x1, x1 + .02, x) * step(x2, x2 - .02, x) for a, k, x1, x2 in ((-.012, .10, .505, .60), (.016, -.16, .505, .585), (.004, .55, .53, .575))]
            return np.maximum.reduce(v)

        def paint(c, sd=sd, s=s, o=o):
            P, x = c.P, np.abs(c.P[:, 0])
            col, shine = T.skin(c, SK, seed), np.zeros(len(P), F)
            if shape:                                                                               # G-167: healthy arms: half the blotches
                col = mix(col, (SK * (1 + .05 * (vnoise(P, 95, seed + 31) - .5))[:, None]).astype(F), .5)
            col = mix(col, SK * A(.80, .82, .88), veins(P) * .20)
            m = P[:, 0] * s > .545 + o
            if m.any():
                col[m], shine[m] = H.hand_paint(sd.local(P[m]), col[m])
            q = sd.local(P)
            hr = hairs(q[:, 0], np.arctan2(q[:, 1], q[:, 2]) * .045, seed) * step(-.35, .35, c.S @ sd.B[:, 2].astype(F))
            hr = hr * np.maximum(step(.045, .005, q[:, 0]), .5 * bell(q[:, 0], .128, .012)) * (.45 + .55 * step(.3, .6, vnoise(P, 60, 31)))
            col = mix(col, hexc("#33211A"), hr * hairy)
            r = extra(c, dict(col=T.grime(col, c, np.full(len(P), .035 if shape else .07, F), SK * .5, 30), rough=.50 - .24 * shine + .05 * vnoise(P, 160, 3)))
            on = step(xc + .0010, xc - .0010, x) * step(x0 - .0010, x0 + .0010, x)
            k = cuff(c)
            col = mix(r["col"], SK * A(.52, .40, .34), np.maximum(bell(x, xc + .003, .007) * (x > xc), bell(x, x0 - .003, .007) * (x < x0)) * .55)
            c.skin = np.broadcast_to(c.skin, (len(x),)) * (1 - on)
            return dict(col=mix(col, k["col"], on), rough=mix(np.broadcast_to(r["rough"], (len(x),)), k["rough"], on), metal=k["metal"] * on)

        def detail(P, lines=lines, veins=veins):
            x = np.abs(P[:, 0])
            on = step(xc + .0010, xc - .0010, x) * step(x0 - .0010, x0 + .0010, x)
            return (lines(P) + .0008 * veins(P) + relief(P)) * (1 - on) + relief_cuff(P) * on

        def weights(P, W, ix, sd=sd, n=n):
            q = sd.local(P)
            fore, cols = ix[n + "ForeArm"], [ix[n + k] for k in H.NAMES]
            rest = [i for k, i in ix.items() if "Hand" in k]
            W = W.copy()
            W[:, fore] += W[:, rest].sum(1)
            W[:, rest] = 0
            if ARM_OPT:                                                                            # the owner's arms: nothing may hang on the body far below the camera
                away = [i for k, i in ix.items() if k not in (n + "Arm", n + "ForeArm")]
                W[:, ix[n + "Arm"]] += W[:, away].sum(1)
                W[:, away] = 0
            t = step(-.040, .012, q[:, 0])
            if shape:                                                                               # G-167: a turned hand twists a longer piece of the forearm (there is no twist bone)
                t = .35 * step(-.105, -.02, q[:, 0]) + .65 * step(-.036, .012, q[:, 0])
            low = P[:, 0] * sd.s > (.56 if shape else .50)                                                             # below the strap only the forearm and the hand
            W[low] = 0
            W[low, fore] = 1
            W *= (1 - t)[:, None]
            W[:, cols] += H.hand_weights(q) * t[:, None]
            return W
        ch.add(Part("arm" + n[0], sdf, ((.215, -.13, .92), (.90 + 1.3 * o, .30, 1.20)) if s > 0 else ((-.90 - 1.3 * o, -.13, .92), (-.215, .30, 1.20)), paint, tris, detail, None, vox, smooth=8,
                    carry=False, bone_mix=weights, shade=.55, uv=1.25))


def straight_arms(ch):
    """The kit's arm smoothing lets the vertices slide along the arm: a band that is straight on the body then zigzags on the first-person arm, which
    has the same UVs on V3's own shape. Here the vertices of the bare forearm keep their place along the arm."""
    base = ch._arm_mesh

    def mesh():
        a = ch.arms
        sdf, a["sdf"] = a["sdf"], None
        V, tri, U, W = base()                                                                       # V3's arm, thinned, not reshaped
        a["sdf"] = sdf
        free = 1 - step(a["wrist"][0], a["wrist"][1], np.abs(V[:, 0]))
        hx = step(.512, .532, np.abs(V[:, 0]))
        key = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1)
        E, cnt = np.unique(key, axis=0, return_counts=True)
        deg = np.bincount(E.ravel(), minlength=len(V)).astype(F)
        rim = np.zeros(len(V), bool)
        rim[E[cnt == 1].ravel()] = True
        V0 = V.copy()
        for i in range(60):
            s = np.zeros_like(V)
            np.add.at(s, E[:, 0], V[E[:, 1]])
            np.add.at(s, E[:, 1], V[E[:, 0]])
            s /= np.maximum(deg, 1)[:, None]
            V = V + (s - V) * (free * .6 * np.where(rim, 0, 1))[:, None]
            V[:, 0] += (V0[:, 0] - V[:, 0]) * (.35 + .65 * hx) * free
            if i % 6 == 5 or i > 50:
                V = V + (snap(sdf, V, 3, .05) - V) * free[:, None]
                V[:, 0] += (V0[:, 0] - V[:, 0]) * hx * free
        return V, tri, U, W
    ch._arm_mesh = mesh


def tape(P, at, w=.014, side=-1, seed=0):
    """< 0 on a strip of tape or string round the arm at |x| = at."""
    x = np.abs(P[:, 0])
    a = np.arctan2(P[:, 1] - .088, P[:, 2] - 1.047)
    return np.where(P[:, 0] * side > 0, np.abs(x - at - .0025 * np.sin(a * 2 + seed)) - w, 9).astype(F), a * F(.047)


def boot_part(ch, paint, seed=1, tris=1500, uv=.85, box_=None, **kw):
    kw = dict(dict(c=(.163, .018), w=.070, l=.165, shaft=.088, top=.150), **kw)
    ch.add(Part("shoes", lambda P: boot(mx(P), 1, **kw)[0], box_ or ((-.28, -.21, -.01), (.28, .24, kw["top"] + .03)), paint, tris,
                lambda P: .0006 * fbm(P, 90, 3, seed) - .0012 * step(.80, .97, ridged(P, (60, 26, 60), 5)) * bell(P[:, 1], -.045, .030) * step(.05, .07, P[:, 2]) * step(-.005, .01, -np.abs(np.abs(P[:, 0]) - .163) + .055),
                None, .0044, smooth=2, carry=False, uv=uv))


def work_boot(b, light, toe=None, seed=4, clean=.2, lace=hexc("#C9B184"), stitch=hexc("#C9A66B"), w=.070, l=.165, shaft=.088, top=.150):
    """Scuffed leather: worn toe cap with a double seam, creases, mud on the sole."""
    def f(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P) - A(.163, .018, 0)
        col = leather(c, b, light, seed)
        cap = -.078 - .3 * np.clip(q[:, 0] ** 2 / .05, 0, 1)
        up = step(.044, .050, z)
        if toe is not None:
            col = mix(col, leather(c, toe, light * 1.1, seed + 1), step(cap + .004, cap - .004, q[:, 1]) * up)
        col = mix(col, light * 1.1, step(-.10, -.16, q[:, 1]) * step(.35, .65, vnoise(P, (50, 50, 90), seed + 3)) * up * .65)     # scraped toe
        col = mix(col, b * .3, bell(q[:, 1], cap, .0022) * up)
        for o in (.006, .011):
            col = mix(col, stitch, stitches(q[:, 1] - cap - o, q[:, 0] * 1.2, .0085, .0011) * up * .8)
        col = mix(col, b * .35, bell(q[:, 1], .070, .0022) * up * step(top, top - .02, z) * .8)
        col = mix(col, stitch, stitches(q[:, 1] - .0755, z, .0085, .0011) * up * .75)
        lc = laces(q, l)
        col = mix(col, lace * (.8 + .3 * np.sin(q[:, 0] * 900))[:, None], step(.0015, -.0010, lc) * .95)
        s = step(.047, .042, z)
        sole = hexc("#211C18")
        col = mix(col, mix(sole, sole * 2.6, c.edge * .8), s)
        col = grime(col, c, np.clip(step(.11, .0, z) * .95 * (1 - clean) + .10, 0, 1), hexc("#6E563B"), 26)
        return dict(col=col, rough=mix(F(.58 - .2 * clean), F(.9), s))
    return f


def threads(ring, n, seed, ln=(.012, .030), r=.0011, down=1.0):
    """Loose threads hanging off a torn edge. ring(t) -> (point, outward) for t in 0..1."""
    rnd, o = random.Random(seed), []
    for i in range(n):
        p, d = ring((i + rnd.random() * .8) / n)
        l = rnd.uniform(*ln)
        p, d = A(*p), A(*d)
        e = p + d * F(l * .6) + A(rnd.uniform(-.006, .006), rnd.uniform(-.006, .006), -l * .55 * down)
        o.append(([p - d * F(.004), p + d * F(l * .4), e], [r, r, r * .7]))
    return Locks(o, 3)


def fp_uv():
    """Triangles of V3's first-person arm: (UVs, points)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(RIGGED, "SM_Prisoner_V3_FPArm.fbx"))
    out, pts = [], []
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.type == "MESH":
            me = o.data
            me.calc_loop_triangles()
            U, L = np.empty(len(me.loops) * 2, F), np.empty(len(me.loop_triangles) * 3, np.int32)
            me.uv_layers[0].data.foreach_get("uv", U)
            me.loop_triangles.foreach_get("loops", L)
            co, lv = np.empty(len(me.vertices) * 3, F), np.empty(len(me.loops), np.int32)
            me.vertices.foreach_get("co", co)
            me.loops.foreach_get("vertex_index", lv)
            out.append(U.reshape(-1, 2)[L.reshape(-1, 3)])
            pts.append(co.reshape(-1, 3)[lv[L.reshape(-1, 3)]])
        bpy.data.objects.remove(o, do_unlink=True)
    return np.concatenate(out), np.concatenate(pts)


def fill_fp(ch):
    """A few faces of the first-person arm have small UV islands of their own which the body's arm has not, so nobody paints them and they
    show whatever lies next to them. They get the colour of the nearest painted spot of the same arm, measured on the mesh."""
    from mathutils.kdtree import KDTree
    z = np.load(os.path.join(PREV, "_%s.npz" % ch.name))
    im = {k: load_png(ch.tex[k]) for k in ("BC", "N")}
    o = bpy.data.images.load(ch.tex["ORM"])                                                         # with its alpha: that is where the bare skin is
    o.alpha_mode, o.colorspace_settings.name = "CHANNEL_PACKED", "Non-Color"
    assert o.depth == 32, "the skin mask is gone: paint again before 'fill'"
    im["ORM"] = np.empty(o.size[0] * o.size[1] * 4, np.float32)
    o.pixels.foreach_get(im["ORM"])
    im["ORM"] = im["ORM"].reshape(o.size[1], o.size[0], 4)
    bpy.data.images.remove(o)
    S = im["BC"].shape[0]
    done = Character._raster(z["U"].reshape(-1, 3, 2)[z["pid"] == z["pid"].max()] * S, S, 0)
    uv, pts = fp_uv()
    XY, P = [], []
    for t, p in zip(uv * S, pts):
        m0 = np.maximum(np.floor(t.min(0)).astype(int) - 3, 0)
        m = Character._raster([t - m0], int(np.ptp(t, 0).max()) + 8, -3)
        y, x = np.nonzero(m)
        q = np.stack([x + .5, y + .5], 1) + m0 - t[0]
        M = np.stack([t[1] - t[0], t[2] - t[0]], 1).astype(np.float64)
        if abs(np.linalg.det(M)) < .05:
            continue
        w = np.clip(np.linalg.solve(M, q.T.astype(np.float64)).T, 0, 1)
        XY.append(np.stack([x, y], 1) + m0)
        P.append(p[0] + w[:, :1] * (p[1] - p[0]) + w[:, 1:] * (p[2] - p[0]))
    XY, P = np.concatenate(XY).clip(0, S - 1), np.concatenate(P)
    ok = done[XY[:, 1], XY[:, 0]]
    src = np.where(ok)[0][::3]
    kd = KDTree(len(src))
    for j, i in enumerate(src):
        kd.insert(P[i], j)
    kd.balance()
    todo = np.where(~ok)[0]
    fr = src[[kd.find(P[i])[1] for i in todo]]
    near = (np.abs(XY[todo] - XY[fr]).max(1) < 10)[:, None]
    for k, a in im.items():
        d = S // a.shape[0]
        (x, y), (u, v) = XY[todo].T // d, XY[fr].T // d
        a[y, x] = a[v, u] if k != "N" else np.where(near, a[v, u], A(.5, .5, 1))                   # another island has another tangent: flat there
        save_png(a, ch.tex[k])
    print("[G54] first-person arm: %d texels filled" % len(todo), flush=True)


def flatten_collapsed(ch):
    """Blender's unwrap gives up on some charts and puts nearly all their corners on one point: the whole patch then shows one single texel, in hard
    triangles (a brown nose). Just before the kit packs, such charts are cut by direction and laid out flat."""
    base_uv, base_pack, kept = ch._uv, ch._pack, {}
    DR = np.concatenate([np.eye(3), -np.eye(3)]).astype(F) @ rotm(8, 6, 38)

    def uv(ob, geo, pid, arm_uv, tex):
        me = ob.data
        co, lv = np.empty(len(me.vertices) * 3, F), np.empty(len(me.loops), np.int32)
        me.vertices.foreach_get("co", co)
        me.loops.foreach_get("vertex_index", lv)
        act = bpy.context.view_layer.objects.active
        kept["fp"] = fp_uv()[0]                                                                    # before the kit selects the body
        bpy.context.view_layer.objects.active = act
        kept.update(T=lv.reshape(-1, 3), P=co.reshape(-1, 3)[lv].reshape(-1, 3, 3), uv=np.array([geo[i][3].uv for i in pid], F))
        return base_uv(ob, geo, pid, arm_uv, tex)

    def pieces(T):
        """Connected faces of a list -> piece number."""
        lab = np.arange(len(T))
        while True:
            m = np.full(T.max() + 1, 1 << 30)
            for c in range(3):
                np.minimum.at(m, T[:, c], lab)
            new = m[T].min(1)
            if (new == lab).all():
                return lab
            lab = new

    def layers(q, order):
        """Flat triangles (metres) -> layer of each, so that nothing in a layer lies on anything else."""
        t = (q - q.reshape(-1, 2).min(0)) / .0006
        n = np.ceil(t.reshape(-1, 2).max(0)).astype(int) + 1
        lay, own = np.zeros(len(q), int), []
        for f in order:
            x = t[f]
            lo, hi = np.floor(x.min(0)).astype(int), np.ceil(x.max(0)).astype(int) + 1
            X, Y = np.arange(lo[0], hi[0]) + .5, (np.arange(lo[1], hi[1]) + .5)[:, None]
            sg = np.sign((x[1, 0] - x[0, 0]) * (x[2, 1] - x[0, 1]) - (x[2, 0] - x[0, 0]) * (x[1, 1] - x[0, 1]))
            m = np.ones((hi[1] - lo[1], hi[0] - lo[0]), bool)
            for i in range(3):
                u, v = x[i], x[(i + 1) % 3]
                m &= sg * ((v[0] - u[0]) * (Y - u[1]) - (v[1] - u[1]) * (X - u[0])) / (math.hypot(*(v - u)) + 1e-9) > .5
            l = 0
            while True:
                if l == len(own):
                    own.append(np.zeros((n[1], n[0]), bool))
                w = own[l][lo[1]:hi[1], lo[0]:hi[0]]
                if not (w & m).any():
                    w |= m
                    break
                l += 1
            lay[f] = l
        return lay

    def flat(out, f, T, q, d, depth):
        """Adds the charts of one flat layout: layers apart, every connected piece on its own."""
        lay = layers(q / d, np.argsort(-depth))
        for i in range(lay.max() + 1):
            g = np.where(lay == i)[0]
            l = pieces(T[g])
            out += [(f[g[l == j]], q[g[l == j]]) for j in np.unique(l)]

    def pack(isl, fixed, *a, **k):
        out, n = [], 0
        for f, q in isl:
            P, T, d = kept["P"][f], kept["T"][f], kept["uv"][f[0]]
            nr = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            a3 = norm(nr) / 2 * d * d
            e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
            a2 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2
            # per face: the kit scales a chart by its sum, so one blown-up triangle can stand for a hundred on one point
            r = a2 / np.maximum(a3, 1e-12)
            o = np.argsort(r)
            med = r[o][min(np.searchsorted(np.cumsum(a3[o]), a3.sum() / 2), len(o) - 1)]
            bad = (r < .06 * med) | (r > 16 * med) if med > .001 else np.ones(len(f), bool)
            if bad.any() and not bad.all():                                                        # single slivers may stay, patches may not
                g = np.where(bad)[0]
                l = np.unique(pieces(T[g]), return_inverse=True)[1]
                bad[g] = np.bincount(l, norm(nr[g]) / 2)[l] > 4e-5
            if not bad.any():
                out.append((f, q))
                continue
            n += bad.sum()
            if not bad.all():
                g = ~bad
                flat(out, f[g], T[g], (q[g] * math.sqrt(a3[g].sum() / max(a2[g].sum(), 1e-12))).astype(q.dtype), d, a3[g])
                f, P, T, nr = f[bad], P[bad], T[bad], nr[bad]
            s = nr.copy()
            for _ in range(6):                                                                     # calm normals: few, large pieces
                v = np.zeros((T.max() + 1, 3), F)
                for c in range(3):
                    np.add.at(v, T[:, c], s)
                s = v[T].mean(1)
            side = np.argmax(s @ DR.T, 1)
            un = nr / (norm(nr)[:, None] + F(1e-12))
            wrong = (un * DR[side]).sum(1) < .25
            side[wrong] = np.argmax(un[wrong] @ DR.T, 1)
            for i in np.unique(side):
                g = np.where(side == i)[0]
                x = np.cross(DR[i], DR[(i + 1) % 3 if i < 3 else 3 + (i + 1) % 3])
                x /= norm(x[None])[0]
                ax = np.stack([x, np.cross(DR[i], x)], 1).astype(F)
                flat(out, f[g], T[g], (P[g] @ ax * d).astype(q.dtype), d, P[g].mean(1) @ DR[i])
        print("[G54] %d collapsed faces laid out again, %d charts more" % (n, len(out) - len(isl)), flush=True)
        isl[:] = out                                                                               # the kit reads the same list afterwards
        # no other island may touch what the first-person arm shows: specks of beard and brass on the player's own cuff
        if fixed is None:                                                                          # G-55: the first-person arms have a sheet of their own
            return base_pack(isl, None, *a, **k)
        near = np.concatenate([fixed, kept["fp"]])
        near = np.concatenate([near + A(x, y) * F(.0017) for x in (-1, 0, 1) for y in (-1, 0, 1)])
        return base_pack(isl, near, *a, **k)
    ch._uv, ch._pack = uv, pack


def finish(ch, card, L, who, name, k=1.):
    """k: scales every part's triangles, to stay under 48000."""
    for p in ch.parts:
        p.tris = int(p.tris * k)
    flatten_collapsed(ch)
    return ch, dict(row="Prisoner_%d" % who, **ch.look(card=card.face, lamp=L, name=name)), L


# ================================================================================================ 1 KOCA
UPPER, FORE = .250, .265                                                                            # G-58: shoulder to elbow, elbow to wrist (V3: 18-20 and 20-24 cm, left and right differ)


class LongArms(Character):
    """V3's skeleton with longer, equal arms: only the elbow, wrist and finger bones move outwards. The clips keep their rotations; in Unreal these bones take
    their length from the mesh (Tools/UE5/import_characters_g50.py, step "lengths")."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode="EDIT")
        eb, old = self.arm.data.edit_bones, self.v3_co.copy()
        for s, n in ((1, "Left"), (-1, "Right")):                                                  # along the bones themselves: no bone turns, so the clips stay true
            a, e, w = [np.array(self.J[n + q], np.float64) for q in ("Arm", "ForeArm", "Hand")]
            de = (e - a) * (UPPER / np.linalg.norm(e - a) - 1)
            dw = de + (w - e) * (FORE / np.linalg.norm(w - e) - 1)
            x = old[:, 0] * s
            for i in range(3):                                                                     # the weights of V3's arm go along
                self.v3_co[:, i] += np.where(x > a[0] * s, np.interp(x, [a[0] * s, e[0] * s, w[0] * s], [0, de[i], dw[i]]), 0).astype(F)
            mine = [q for q in eb if n in q.name and ("ForeArm" in q.name or "Hand" in q.name)]
            for q in mine:
                q.use_connect = False
            for q in mine:
                d = Vector(de if "ForeArm" in q.name else dw)
                q.head, q.tail = q.head + d, q.tail + d
        bpy.ops.object.mode_set(mode="OBJECT")
        c = A(self.cx, 0, 0)
        self.J = {q.name[len(PRE):]: np.array(q.head_local, F) - c for q in self.arm.data.bones}
        self.J_tail = {q.name[len(PRE):]: np.array(q.tail_local, F) - c for q in self.arm.data.bones}


def koca():
    ch = LongArms("Prisoner_G50_1")
    J = ch.J
    SK = hexc("#C4845C")
    BL, BL_LT = hexc("#1F1815"), hexc("#5C4A3E")
    L = (0, .000, 1.655)
    b = body(ch, belly=((0, -.012, .805), (.282, .272, .232)), chest=((0, .064, 1.000), (.308, .232, .208)), hips=((0, .085, .660), (.232, .195, .150)),
             sh=(.128, .122), slope=(.135, .108), neck=.132, leg=(.136, .114, .102), seat=.12, k=.10, pec=.05)
    AR = (.108, .114, .106, .084, .096, .081, .056)

    def torso(P):
        q = mx(P)
        d = smin(b.torso(P), ell(q, (.112, -.072, 1.020), (.120, .080, .086)), .045)              # pecs
        return smin(d, ell(q, (.150, .175, 1.020), (.130, .100, .130)), .06)                       # shoulder blades

    skin_ = lambda P: smin(torso(P), b.neck(P), .05)
    neck_z = lambda P: 1.085 - .060 * bell(P[:, 0], 0, .085) - P[:, 2]                             # > 0 below the vest's neckline

    def vest(P):
        d = skin_(P) - F(.006) * step(-.003, .004, neck_z(P))
        d = d - crumple(P, .0055, bell(P[:, 2], .86, .09), (7, 7, 22), 21) * step(.0, .02, neck_z(P))
        return np.maximum(np.maximum(d, np.abs(P[:, 0]) - .33), np.maximum(np.where(P[:, 2] < .88, P[:, 1] - .10, -9), np.maximum(.66 - P[:, 2], P[:, 2] - 1.24)))

    edge = lambda z: np.interp(z, [.64, .70, .78, .90, 1.02, 1.12, 1.20], [-.02, .010, .058, .104, .124, .120, .110]).astype(F)
    PT = Patches([((-.150, .400), [(-.050, -.046), (.046, -.052), (.052, .044), (-.044, .050)], hexc("#5D6A72"), -1, hexc("#E6D9B8")),
                  ((.205, .560), [(-.034, -.036), (.036, -.030), (.030, .040), (-.038, .034)], hexc("#7E3A1C"), -1, hexc("#E9C58A"))])

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(smin(skin_(P), cone(q, (.18, .116, 1.076), (.30, .116, 1.072), .128, .126), .03), b.legs(P), .055) - F(.016)
        d = d - crumple(P, .0130, step(.10, .19, q[:, 0]) * bell(z, .77, .085), (5, 5, 20), 3, rotm(0, 14, 0))       # pushed up by the belt
        d = d - crumple(P, .0100, step(.12, .20, q[:, 0]) * step(.88, .98, z) * step(1.15, 1.05, z), (7, 7, 15), 9, rotm(0, 38, 0))
        return d

    AH = lambda P: np.hypot(mx(P)[:, 1] - .116, (P[:, 2] - 1.066) * 1.02)

    def armhole(P):
        q = mx(P)
        a = np.arctan2(q[:, 1] - .116, q[:, 2] - 1.066)
        jag = .020 * (ridged(np.stack([a * .17, np.sign(P[:, 0]) * .1, 0 * a], 1), 26, 6) - .5) + .012 * (vnoise(P, 75, 4) - .5)
        return np.maximum(.268 + jag - q[:, 0], AH(P) - .175)

    def suit(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(q[:, 0] - edge(z), P[:, 1] - .03), .008)
        d = smax(d, -cone(P, (0, .080, 1.17), (0, .03, 1.44), .150, .195), .008)
        d = smax(smax(d, -armhole(P), .005), .650 - z, .008)
        return np.maximum(d, -(smin(skin_(P), b.legs(P), .05) - F(.0045)))

    pants = slacks(b, torso, .015, .165, .69, 1, extra=lambda P, d: smin(d - PT.lift(P), smax(torus(mx(P), (.163, .092, .192), .100, .021, rotm(3, 0, 0)) - .005 * vnoise(P, 42, 3), -(P[:, 0] + .02), .01), .006))
    BZ = lambda P: .668 + .10 * np.clip((P[:, 1] + .16) / .42, -.25, 1)
    under = lambda P: smin(torso(P), b.legs(P), .055) - F(.018)
    belt = sheet(under, lambda P: np.abs(P[:, 2] - BZ(P)) - .031, .0055, .0065, .006)
    yb = np.linspace(-.40, .0, 400)
    sb = under(np.stack([0 * yb, yb, BZ(np.stack([0 * yb, yb, 0 * yb], 1))], 1).astype(F))
    BK = A(0, yb[np.where(sb < 0)[0][0]], 0)
    BK[2] = BZ(BK[None])[0]
    BN = grad(under, BK[None], .02)[0]
    BB = basis(BN)
    bq = lambda P: (P - BK - BN * F(.012)) @ BB

    def buckle(P):
        q = bq(P)
        d = np.maximum(box(q, (0, 0, 0), (.054, .0075, .044), .010), -box(q, (0, 0, 0), (.036, .05, .027), .006))
        return np.minimum(d, cone(q, (.045, .006, 0), (-.045, .009, 0), .0062, .0050))

    SEAM = Seams(path_xz([(.300, 1.045), (.205, 1.040), (.120, 1.060)], -1, True), path_xz([(0, 1.030), (.29, 1.030)], 1, True), line_x(0, lambda P: (P[:, 1] > .1) & (P[:, 2] < 1.03)),
                 lambda P: (np.where((np.abs(P[:, 0]) > .18) & (P[:, 2] > .64) & (P[:, 2] < .92), P[:, 1] - .075 - .1 * (P[:, 2] - .8), 9).astype(F), P[:, 2]),
                 side_seam(.20, .62), lambda P: (np.where(P[:, 1] < .02, np.abs(P[:, 0]) - edge(P[:, 2]) - .024, 9).astype(F), P[:, 2]))
    NP, ND = number_patch((-.172, 1.066), "0417", tilt=4)
    BN_ = back_number("0417", .930, .080)

    def suit_paint(c):
        P = c.P
        col = SEAM.paint(orange(c, 1), c)
        col = BN_(NP(col, c), c)
        tr = step(.013, .001, armhole(P)) * step(.20, .23, np.abs(P[:, 0]))                          # torn: pale threads
        col = mix(col, mix(FADE, hexc("#F1D9B4"), step(.4, .7, vnoise(P, (300, 60, 60), 3))), tr * .75)
        sw = bell(np.hypot(P[:, 0], P[:, 2] - .93), 0, .10) * (P[:, 1] > .1) * .30 + step(.150, .185, np.abs(P[:, 0])) * bell(P[:, 2], .96, .05) * .35
        return dict(col=mix(col, OR_DK * .9, sw), rough=.87)
    suit_det = lambda P: twill(P) + SEAM.detail(P) + ND(P)

    def pants_paint(c):
        col = SEAM.paint(orange(c, 2, .16), c)
        z = c.P[:, 2]
        col = mix(col, FADE, bell(z, .41, .05) * step(-.01, -.06, c.P[:, 1]) * .35)
        col = mix(col, OR_LT, step(.214, .208, z) * step(.17, .175, z) * .3)
        return dict(col=PT.paint(col, c), rough=.9)
    pants_det = lambda P: twill(P) + SEAM.detail(P) + PT.detail(P)

    def vest_paint(c):
        P = c.P
        on = step(-.002, .002, neck_z(P))
        w = cloth(c, hexc("#CFC5AE"), hexc("#EDE5D2"), hexc("#8E8167"), 4)
        w = w * (.86 + .16 * np.abs(np.sin(P[:, 0] / .0088 * math.pi)))[:, None]
        st = step(.50, .68, vnoise(P, 13, 17)) * bell(P[:, 2], .92, .12) + bell(np.hypot(P[:, 0] - .03, P[:, 2] - .845), 0, .020) * .9
        w = mix(w, hexc("#8A5A2E"), np.clip(st, 0, 1) * .42)
        w = grime(w, c, np.full(len(P), .16, F), hexc("#7A6A4A"))
        w = mix(w, hexc("#8E8167"), stitches(neck_z(P) - .014, P[:, 0], .008, .0012) * .7)
        hr = step(.74, .92, ridged(P + .02 * (vnoise(P, 30, 5)[:, None] - .5), (150, 60, 90), 18)) * bell(P[:, 0], 0, .07) * step(1.20, 1.10, P[:, 2])
        s = mix(skin(c, SK, 3, bell(P[:, 2], 1.12, .05) * .22), hexc("#3A2A20"), hr * .55)
        c.skin = c.skin * (1 - on)
        return dict(col=mix(s, w, on), rough=mix(F(.52), F(.9), on))
    vest_det = lambda P: step(-.002, .002, neck_z(P)) * (.0011 * np.abs(np.sin(P[:, 0] / .0088 * math.pi)) + .0020 * step(.017, .014, neck_z(P)) * step(-.002, .002, neck_z(P)))

    # ---- head
    def nose(P, q):  # broken twice: the bridge jumps to his right and back
        d = chain(P, [(.002, -.170, 1.545), (.013, -.206, 1.505), (-.010, -.226, 1.474), (-.003, -.226, 1.458)], (.021, .025, .029, .030), .012)
        d = smin(d, ell(P, (-.004, -.238, 1.450), (.048, .042, .038)), .018)
        d = smin(d, ell(q, (.043, -.208, 1.441), (.028, .031, .025)), .013)
        d = smin(d, ell(P, (.016, -.216, 1.500), (.013, .012, .011)), .008)
        return smax(d, -ell(q, (.021, -.226, 1.412), (.012, .017, .013)), .007)

    def scar(P):
        d, a = polyline(P[:, [0, 2]], [(-.088, 1.604), (-.082, 1.566), (-.090, 1.538), (-.084, 1.470), (-.092, 1.438)])
        return np.where(P[:, 1] < -.04, d, 9).astype(F), a

    f = face(skull=((0, .024, 1.575), (.190, .204, .198)), jaw=((0, -.010, 1.402), (.186, .166, .142)), chin=((0, -.135, 1.330), (.070, .046, .042)), cheek=((.106, -.122, 1.436), (.060, .052, .044)),
             nape=((0, .120, 1.385), (.150, .090, .100)), lid=(.0120, .30), low=.0180, bag=1.25, ear=1.0, ridge=.039, nose=nose, folds=1.25,
             mouth=NS(z=1.362, w=.060, c=.6, skew=.14, open=.022, up=.0068, lo=.0110),
             extra=lambda P, q, d: d + .0024 * bell(scar(P)[0], 0, .0030) - .0012 * bell(scar(P)[0], .0060, .0030) - .0040 * bell(P[:, 2] + .3 * np.clip(P[:, 1] - .12, 0, 1), 1.395, .012) * step(.08, .13, P[:, 1]))

    def head_extra(c, r):
        P, z = c.P, c.P[:, 2]
        hl = z - 1.590 - .050 * np.cos(np.clip(P[:, 1] * 9, -3, 3)) + .25 * np.clip(-P[:, 1] - .02, 0, 1)
        sh = step(-.09, .02, hl + .05) * step(-.12, .02, P[:, 1]) * .42 * (.4 + .6 * step(.35, .75, vnoise(P, 430, 3)))
        col = mix(r["col"], hexc("#4E423C"), sh)                                                  # shaved
        d, a = scar(P)
        col = mix(col, hexc("#E3AC90"), step(.0044, .0018, d) * .9)
        col = mix(col, hexc("#8E4532"), bell(d, .0062, .0022) * .6)
        col = mix(col, hexc("#8E4532"), step(.0014, .0006, np.abs((a / .014) % 1 - .5) * .014) * step(.012, .009, d) * (a > .02) * .45)     # old stitch marks
        return dict(col=col, rough=r["rough"] - .10 * step(1.66, 1.74, z))

    rnd = random.Random(3)
    IT = []
    for row, (n, z0, r_, dn, r0, am) in enumerate(((13, 1.345, .122, -.205, .026, 1.50), (12, 1.365, .140, -.165, .024, 1.30), (8, 1.352, .152, -.120, .021, .85))):
        for i in range(n):
            t = (i + .5) / n * 2 - 1 + rnd.uniform(-.05, .05)
            a = t * am
            x, y = math.sin(a), -math.cos(a)
            p = A(x * r_ * 1.12, .006 + y * r_ * 1.05, z0 + (.110 if row < 2 else .010) * abs(t) ** 2.2)
            l = dn * (1.06 - .44 * abs(t) ** 1.6) * rnd.uniform(.84, 1.12)
            w = rnd.uniform(-.016, .016)
            q = [p, p + A(x * .046 + w * .5, y * .046, l * .30), p + A(x * .050 + w, y * .058, l * .64), p + A(x * .030 - w * .6, y * .050, l), p + A(x * .036 - w * 1.4, y * .056, l * 1.06)]
            IT.append((q, [r0 * .55, r0 * 1.05, r0 * .92, r0 * .30, .0014]))
    for s in (1, -1):                                                                              # sideburns
        for k in range(4):
            IT.append(([(s * .186, -.004 - .020 * k, 1.500 - .012 * k), (s * (.194 - .008 * k), -.032 - .024 * k, 1.450 - .012 * k), (s * (.186 - .012 * k), -.052 - .026 * k, 1.395 - .016 * k), (s * (.184 - .010 * k), -.056 - .028 * k, 1.345 - .016 * k)],
                       [.008, .021, .024, .004]))
    BL_ = Locks(IT, 4, (0, .02, 1.40), k=.005, twist=.0065, pitch=.30)

    def bmass(P):
        q = mx(P)
        d = chain(q, [(.186, .000, 1.490), (.186, -.040, 1.420), (.150, -.098, 1.345), (.072, -.150, 1.300)], [.008, .024, .042, .048], .05)
        return smin(d, ell(q, (0, -.138, 1.270), (.105, .074, .070)), .05)

    def beard(P):
        u, z_ = buv(P)
        d = bmass(P) - .015 * (locks(u, z_, .024, 5) - .62)
        d = smin(d, BL_(P), .008)
        c = np.maximum(np.abs(P[:, 0]) - .056, np.abs(P[:, 2] - MZc(P[:, 0]) + .003) - .021 + .25 * np.abs(P[:, 0]))
        return smax(d, -np.maximum(c, P[:, 1] + .10), .008)
    MZc = f.MZ
    buv = lambda P: (np.arctan2(P[:, 0], -(P[:, 1] - .02)) * F(.17), P[:, 2])

    ML = Locks([it for s in (1, -1) for it in (
        ([(s * .004, -.228, 1.404), (s * .040, -.232, 1.396), (s * .088, -.210, 1.376), (s * .130, -.172, 1.350)], [.017, .022, .019, .003]),
        ([(s * .010, -.222, 1.416), (s * .052, -.224, 1.408), (s * .102, -.196, 1.392), (s * .150, -.152, 1.374)], [.014, .019, .018, .003]),
        ([(s * .022, -.226, 1.392), (s * .056, -.222, 1.380), (s * .084, -.206, 1.360), (s * .100, -.194, 1.330)], [.010, .015, .013, .002]))], 5, (0, .0, 1.33), k=.006)
    BR = f.brows([(.016, 1.545, .0120), (.054, 1.558, .0175), (.100, 1.572, .0145), (.140, 1.556, .0040)], .014, lift=.006)
    brow = lambda P: smax(BR[0](P), .0065 - scar(P)[0], .003)
    ring = lambda P: torus(P, (.212, -.004, 1.420), .0165, .0034, rotm(78, 0, 30))

    # plaster cross above the strap
    top = lambda P: f.base(P)
    PC = A(.075, -.075, 1.745)
    PC = PC - grad(top, PC[None])[0] * top(PC[None])[0]
    PB = basis(grad(top, PC[None])[0], (.25, -1, .3))
    PR = [rotm(0, a, 0) for a in (28, -52)]
    strip = lambda P, i: (lambda q: np.maximum(np.abs(q[:, 0]) - .034, np.abs(q[:, 2]) - .0105))(((P - PC) @ PB) @ PR[i])
    plaster = [(lambda P, i=i: smax(np.abs(top(P) - .0022 - .0020 * i) - .0022, strip(P, i), .003)) for i in (0, 1)]

    def plaster_paint(i):
        def f_(c):
            q = ((c.P - PC) @ PB) @ PR[i]
            col = mix(hexc("#D9A77C"), hexc("#EBC49C"), fbm(c.P, 60, 2, 3))
            col = mix(col, hexc("#A87850"), step(.0016, .0008, np.hypot(((q[:, 0] / .006) % 1 - .5) * .006, ((q[:, 2] / .006) % 1 - .5) * .006)) * .7)
            return dict(col=mix(col, hexc("#8E6A4A"), step(-.004, .0, strip(c.P, i)) * .5), rough=.7)
        return f_

    # ---- chain with a padlock, spoon, sunk in the chest pocket
    lay = lambda P: np.minimum(vest(P), skin_(P))
    NK = [(.128, 1.180), (.116, 1.120), (.090, 1.060), (.052, 1.012), (.012, .992)]
    path = curve(on_front(lay, NK + [(-x, z) for x, z in NK[::-1]], .010), 10)
    s_ = np.concatenate([[0], np.cumsum(norm(np.diff(path, axis=0)))])
    nL = int(s_[-1] / .0168)
    LK = [np.array([np.interp((i + .5) / nL * s_[-1], s_, path[:, k]) for k in range(3)], F) for i in range(nL)]

    def links(P):
        d = np.full(len(P), 9, F)
        for i, c in enumerate(LK):
            m = np.where(norm(P - c) < .030)[0]
            if len(m):
                t = LK[min(i + 1, nL - 1)] - LK[max(i - 1, 0)]
                n = grad(lay, c[None], .01)[0]
                B = basis(n, t)
                if i % 2:
                    B = np.stack([B[:, 1], -B[:, 0], B[:, 2]], 1)
                q = (P[m] - c) @ B
                q = np.stack([q[:, 0], np.clip(np.abs(q[:, 2]) - .0045, 0, None) * np.sign(q[:, 2]), q[:, 1]], 1)
                a = np.hypot(q[:, 0], q[:, 1]) - F(.0074)
                d[m] = np.minimum(d[m], np.hypot(a, q[:, 2]) - F(.0031))
        return d
    KC, KN = front(lay, 0, .945)
    KB = basis(KN) @ rotm(0, 7, 0)
    kq = lambda P: (P - KC - KN * F(.018)) @ KB

    def padlock(P):
        q = kq(P)
        d = box(q, (0, 0, 0), (.030, .0125, .026), .007)
        return np.minimum(d, np.maximum(torus(np.stack([q[:, 0], np.where(q[:, 2] > .034, q[:, 2] - .034, 0), q[:, 1]], 1), (0, 0, 0), .0185, .0050), .010 - q[:, 2]))

    def lock_paint(c):
        q = kq(c.P)
        m = T.metal(c, hexc("#B58A3E"), hexc("#5A3F18"), hexc("#EBCB82"), 5, .34)
        k = np.minimum(np.hypot(q[:, 0], q[:, 2] - .003) - .0050, np.maximum(np.abs(q[:, 0]) - .0022, np.abs(q[:, 2] + .006) - .0085))
        col = mix(m["col"], hexc("#17110B"), step(.0008, -.0005, k) * (q[:, 1] > 0))
        col = mix(col, hexc("#5A3F18"), bell(np.maximum(np.abs(q[:, 0]) - .024, np.abs(q[:, 2]) - .020), 0, .0014) * .6)
        s = T.metal(c, **STEEL)
        sh = q[:, 2] > .0265
        return dict(col=np.where(sh[:, None], s["col"], col), rough=m["rough"], metal=.85)
    PK = [(-.222, .975), (-.128, .970), (-.126, .905), (-.150, .888), (-.198, .892), (-.220, .912)]
    PF = [(-.226, .984), (-.124, .979), (-.126, .955), (-.175, .940), (-.224, .960)]
    sp0, spn = front(solid, -.158, .985)
    SB = basis(spn, (.10, 0, 1))
    sq = lambda P: (P - sp0 - spn * F(.0085)) @ SB

    def spoon(P):
        q = sq(P)
        d = smax(ell(q, (0, .004, .048), (.0185, .0085, .027)), -ell(q, (0, .012, .048), (.0150, .0085, .022)), .002)
        return smin(d, cone(q, (0, .001, .026), (0, 0, -.045), .0044, .0052), .006)

    # ---- frayed threads on both armholes
    def ring_(s):
        def g(t):
            a = TAU * t
            p = A(s * .272, .116 + .152 * math.sin(a), 1.066 + .148 * math.cos(a))
            i = np.linspace(-.05, .05, 60)
            v = np.stack([np.full(60, p[0]), .116 + (.150 + i) * math.sin(a), 1.066 + (.150 + i) * math.cos(a)], 1).astype(F)
            d = solid(v)
            j = np.where(d > 0)[0]
            return v[j[0] if len(j) else -1], (s, .3 * math.sin(a), .3 * math.cos(a))
        return g
    FR = [threads(ring_(s), 17, 4 + s, (.010, .034), .0014) for s in (1, -1)]
    # ---- things on the belt: keys nobody should have, a rag
    KR, KRn = front(under, -.165, .628)
    kr = KR + KRn * F(.026)

    def keys(P):
        d = torus(P, kr, .0185, .0028, rotm(90, 0, 25))
        for i, (a, l) in enumerate(((-18, .058), (4, .070), (24, .052))):
            q = (P - kr - A(0, 0, -.018)) @ rotm(12 * (i - 1), a, 20 * i)
            k = np.minimum(np.maximum(np.abs(np.hypot(q[:, 0], q[:, 2] + .010) - .0095) - .0032, np.abs(q[:, 1]) - .0022), box(q, (0, 0, -.018 - l / 2), (.0032, .0022, l / 2), .001))
            k = np.minimum(k, box(q, (.0065, 0, -.018 - l + .006), (.0062, .0022, .0036), .001))
            d = np.minimum(d, np.minimum(k, box(q, (.0055, 0, -.018 - l + .017), (.0052, .0022, .0026), .001)))
        return np.minimum(d, box(P, tuple(kr + A(0, .006, .026)), (.009, .004, .020), .003))
    rag0, ragn = front(under, .185, .640)

    def rag(P):
        q = (P - rag0 - ragn * F(.014)) @ basis(ragn)
        y = q[:, 1] - .010 * np.sin(q[:, 0] * 95 + q[:, 2] * 14) - .006 * np.sin(q[:, 0] * 210 + 1)
        w = .030 + .20 * np.clip(.030 - q[:, 2], 0, .2) + .004 * np.sin(q[:, 2] * 90)
        return smax(np.maximum(np.abs(y) - .0042, np.abs(q[:, 0]) - w), np.maximum(-.105 + .018 * np.sin(q[:, 0] * 60) - q[:, 2], q[:, 2] - .030), .004) * .7

    def rag_paint(c):
        g = np.maximum(step(.30, .36, np.abs((c.P[:, 0] / .020) % 1 - .5)), step(.30, .36, np.abs((c.P[:, 2] / .020) % 1 - .5)))
        col = mix(cloth(c, hexc("#8E2F28"), hexc("#C05A48"), hexc("#48140F"), 5), hexc("#D9CDB4"), g * .55)
        return dict(col=mix(col, hexc("#1E1A16"), step(.50, .70, fbm(c.P, 24, 3, 8)) * .6), rough=.9)

    # ---- arms: tattoos, straps
    STX, STW, TPX = .5650, .0385, .7030                                                            # G-58: wide strap and wrist band on the longer arm (|x|: elbow .4645, wrist .7295)
    xb = lambda P: np.abs(np.abs(P[:, 0]) - STX) - STW                                          # wide strap (also what the first-person arm shows)
    xw = lambda P: tape(P, TPX, .0105, -1)[0]

    def arm_uv(P, s):
        n = "Left" if s > 0 else "Right"
        a, e, w = J[n + "Arm"], J[n + "ForeArm"], J[n + "Hand"]
        x = P[:, 0] * s
        xs = [a[0] * s, e[0] * s, w[0] * s]
        return x, np.arctan2(P[:, 1] - np.interp(x, xs, [a[1], e[1], w[1]]), P[:, 2] - np.interp(x, xs, [a[2], e[2], w[2]]))

    def anchor(U):
        x, y = U[:, 0], U[:, 1]
        d = np.abs(np.hypot(x, y - .034) - .0075) - .0024
        d = np.minimum(d, np.maximum(np.abs(x) - .0030, np.abs(y + .003) - .031))
        d = np.minimum(d, np.maximum(np.abs(y - .017) - .0028, np.abs(x) - .0165))
        d = np.minimum(d, np.maximum(np.abs(np.hypot(x, y + .008) - .0265) - .0032, y + .012))
        for s in (1, -1):
            d = np.minimum(d, polygon(np.stack([x * s, y], 1), [(.0165, -.012), (.0355, -.014), (.0290, .004)]))
        return d

    def fish(U):
        x, y = U[:, 0], U[:, 1]                                                                    # swims to +x
        o = np.where(x > -.022, np.abs(y) - .0175 * np.sqrt(np.clip(1 - ((x - .004) / .034) ** 2, 0, 1)), 9)
        o = np.where(np.abs(x - .004) < .034, o, np.hypot(np.abs(x - .004) - .034, y))
        tail = polygon(U, [(-.022, .0), (-.046, .017), (-.040, .0), (-.046, -.017)])
        out = np.minimum(np.abs(np.minimum(o, tail)) - .0013, polygon(U, [(-.006, .016), (.006, .026), (.014, .015)]))
        sc = np.abs(np.hypot(((x / .0095) % 1 - .5) * .0095 + .002, ((y / .0095 + .5 * (np.floor(x / .0095) % 2)) % 1 - .5) * .0095) - .0042) - .0007
        sc = np.where((o < -.002) & (x < .018) & (x > -.020), sc, 9)
        return np.minimum(np.minimum(out, sc), np.minimum(np.hypot(x - .026, y - .004) - .0022, np.maximum(np.abs(np.hypot(x - .010, y) - .010) - .0008, np.maximum(.004 - (x - .010), o))))

    def ink(P):
        i, r = np.zeros(len(P), F), np.zeros(len(P), F)
        for s in (1, -1):
            m = np.where((P[:, 0] * s > .27) & (np.abs(P[:, 0]) < .73))[0]
            if not len(m):
                continue
            x, a = arm_uv(P[m], s)
            v = a * .062
            aa = lambda d, e=.0008: step(e, -e, d)
            if s < 0:                                                                              # right: anchor on the forearm, waves above the elbow
                o = aa(anchor(np.stack([v + .010, -(x - .648)], 1) / 1.02))
                w = np.minimum.reduce([np.maximum(np.abs((x - .335 - .012 * k) - .0040 * np.sin(v * 210 + k)) - .0015, np.abs(v + .014) - .046) for k in range(3)])
                o = np.maximum(o, aa(w))
            else:                                                                                  # left: fish above the elbow, years on the forearm
                o = aa(fish(np.stack([-(v + .018), -(x - .362)], 1) @ np.array([[.35, -.94], [.94, .35]], F) / 1.35) * 1.35)
                x = x - .107
                k = np.floor((x - .515) / .0086)
                bar = np.maximum(np.abs(((x - .515) / .0086 % 1 - .5) * .0086 + .0009 * np.sin(v * 300 + k)) - .0015, np.abs(v + .012) - .017 - .002 * np.sin(k * 5))
                o = np.maximum(o, aa(np.where((k >= 0) & (k <= 4), bar, 9)))
                o = np.maximum(o, aa(np.maximum(np.abs((v + .012) * .70 + (x - .5365) * .70) - .0016, np.abs(x - .5365) - .025)))
            i[m] = o
        return i

    DX = (.133, .078)

    def arm_axes(P):
        """|x| from the elbow, towards the front (where the forearm bends to), up: all from the bones."""
        x, y, z = np.abs(P[:, 0]), np.zeros(len(P), F), np.zeros(len(P), F)
        e = np.zeros(len(P), F)
        for s, n in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > 0
            j = [J[n + k] for k in ("Arm", "ForeArm", "Hand")]
            xs = [q[0] * s for q in j]
            y[m], z[m], e[m] = np.interp(x[m], xs, [q[1] for q in j]), np.interp(x[m], xs, [q[2] for q in j]), xs[1]
        return np.stack([x - e, y - P[:, 1], P[:, 2] - z], 1).astype(F)

    def elbow(P):
        """0..1 on the bony tip at the back; 0..1 in the folds of the crook."""
        q = arm_axes(P)
        fr = step(.012, .052, q[:, 1])
        bow = q[:, 0] - .10 * np.abs(q[:, 2])
        return bell(norm(q - A(-.004, -.078, -.012)), 0, .040), (bell(bow, -.004, .0042) + .55 * bell(bow, .013, .0032) + .35 * bell(bow, -.021, .0030)) * fr

    def arm58(P):
        """Upper arm with biceps and triceps, a narrow bony elbow, a full forearm that tapers to the wrist."""
        q = arm_axes(P)
        if ARM_OPT:                                                                                # his own view: the forearm must not hide the hand
            f = np.interp(q[:, 0], [-.25, -.10, .13, .24, .265], [.86, .82, .80, .90, .95]).astype(F)
            q, P = q * np.stack([np.ones(len(P), F), 1 / f, 1 / f], 1), P + np.stack([np.zeros(len(P), F), -q[:, 1] * (1 / f - 1), q[:, 2] * (1 / f - 1)], 1)
        d = b.arms(P, (.111, .107, .083, .0665, .080, .0665, .0565))
        d = smin(d, ell(q, (-.130, .046, .022), (.088, .062, .064)), .030)                         # biceps
        d = smin(d, ell(q, (-.135, -.044, -.010), (.092, .064, .072)), .030)                       # triceps
        d = smin(d, ell(q, (.082, .030, .026), (.090, .056, .058)), .030)                          # forearm, thumb side
        d = smin(d, ell(q, (.088, -.030, -.004), (.094, .058, .064)), .030)                        # forearm, back
        d = smin(d, ell(q, (-.004, -.061, -.014), (.030, .033, .027)), .018)                       # tip of the elbow
        d = smin(d, ell(q, (-.010, -.004, .046), (.026, .032, .027)), .022)                        # the two knobs beside it
        d = smin(d, ell(q, (-.010, -.004, -.048), (.026, .032, .027)), .022)
        fr = step(.012, .052, q[:, 1])
        d = d + .0075 * bell(q[:, 0], -.002, .017) * fr                                            # crook
        d = d + .0040 * (bell(q[:, 2], .024, .010) + bell(q[:, 2], -.046, .010)) * bell(q[:, 0], .004, .020) * step(-.03, -.06, q[:, 1])
        return d * f if ARM_OPT else d

    def arm58_relief(P):
        tip, crook = elbow(P)
        q = arm_axes(P)
        return -.0022 * crook - .0011 * tip * np.abs(np.sin((q[:, 0] + .10 * q[:, 2] ** 2 / .03 + .0022 * vnoise(P, 60, 4)) / .0068 * math.pi)) ** 6

    def studs(P):
        w, x = cuff_uv(P)
        k = np.round(w / .031)
        return np.hypot(w - k * .031, x - STX)

    def strap_paint(c):
        P = c.P
        w, x = cuff_uv(P)
        lc = leather(c, hexc("#3E281B"), hexc("#94683F"), 7)
        lc = mix(lc, hexc("#D8B67C"), stitches(xb(P) + .0085, w, .0095, .0013) * .85)
        r = studs(P)
        lc = mix(lc, hexc("#120C08"), step(.0098, .0080, r) * .8)
        on = step(.0076, .0064, r)
        lc = mix(lc, mix(GOLD * .8, GOLD_LT, step(.004, .001, r)), on)
        return dict(col=mix(lc, hexc("#1C110A"), bell(xb(P), -.001, .002) * .6), rough=.52 - .2 * on, metal=.8 * on)
    strap_rel = lambda P: .0032 * np.sqrt(np.clip(1 - (studs(P) / .0078) ** 2, 0, 1)) - .0010 * bell(xb(P), -.0085, .0022) + .0006 * fbm(P, 110, 3, 5)

    def skin_extra(c, r):
        P = c.P
        o = ink(P) * (.78 + .22 * vnoise(P, 90, 6)) * (.75 + .25 * vnoise(P, 420, 8))
        col = mix(r["col"], INK, o * .80)
        tip, crook = elbow(P)
        col = mix(col, col * A(1.02, .84, .80), tip * .45)
        col = mix(col, col * A(.72, .56, .52), np.clip(crook, 0, 1) * .55)
        d, u = tape(P, TPX, .0105, -1)
        on = step(.0010, -.0010, d)
        lc = leather(c, hexc("#5A3620"), hexc("#A87A4C"), 3)
        lc = mix(lc, hexc("#24140B"), step(.62, .9, np.abs(np.sin(u / .011 * math.pi + np.sign(np.sin((d + .0105) * 300)) * .8))) * .55)
        col = mix(col, SK * A(.55, .42, .36), bell(d, .003, .003) * .6)
        sc = np.minimum.reduce([polyline(P[:, [0, 1]], p)[0] for p in ([(-.70 - DX[1], .075), (-.725 - DX[1], .045)], [(.716 + DX[0], .062), (.735 + DX[0], .080)])])
        col = mix(col, hexc("#DDA58A"), step(.0016, .0006, sc) * (P[:, 2] > 1.05) * .7)                   # old cuts on the backs of the hands
        c.skin = c.skin * (1 - on)
        return dict(col=mix(col, lc, on), rough=r["rough"])

    # ---- parts
    CARD = Card(ch, solid, .196, .960, .0125, roll=-3)
    ch.carrier(lambda P: smin(b.solid(P), torso(P), .02), ((-.66, -.40, .10), (.66, .40, 1.38)), 12, bone_mix=follow_card(CARD.C))
    f.parts(ch, f.paint(SK, nred=.55, nc=(-.003, -.240, 1.450), blush=.36, shadow=.45, beard_line=1.45, lid_col=hexc("#7A4030"), lid_a=.5, extra=head_extra), hexc("#6A4424"),
            (brow, BR[1]), hair_paint(BL, BL_LT, 3), (.02, -1, .02), veins=.7, teeth_p=f.teeth_paint(hexc("#E6D8B0"), gold=(0,), gone=(-3,)), tris=4300)
    ch.add(Part("beard", beard, ((-.26, -.30, 1.08), (.26, .06, 1.53)), BL_.paint(BL, BL_LT, 1, .58), 4000, BL_.detail(bmass, buv), "Head", .0038, uv=1.1, shade=.7, keep=lambda V: V[:, 1] < -.10))
    ch.add(Part("moustache", ML, ((-.18, -.27, 1.30), (.18, -.10, 1.45)), ML.paint(BL, BL_LT, 2, .56), 1100, ML.detail(), "Head", .0028, uv=1.3, shade=.6))
    many(ch, "headbits", [(ring, metal)] + [(plaster[i], plaster_paint(i)) for i in (0, 1)], ((-.02, -.16, 1.39), (.25, .05, 1.80)), 520, "Head", .0024, cast=False, hide=False, uv=1.5)
    neck_part(ch, b, SK, 500, z=(1.12, 1.34))
    ch.add(Part("vest", vest, ((-.34, -.31, .65), (.34, .35, 1.25)), vest_paint, 1900, vest_det, None, .0055, smooth=4))
    ch.add(Part("suit", suit, ((-.34, -.32, .63), (.34, .36, 1.27)), suit_paint, 4300, suit_det, None, .0050, smooth=4, uv=1.1))
    ch.add(Part("collar", collar(solid, (.168, .182), ((.108, 1.215), (.160, 1.200), (.262, 1.075), (.215, 1.012), (.150, 1.058), (.124, 1.130)), 1.186, .048, tip=.05), ((-.29, -.30, .98), (.29, .32, 1.28)),
                suit_paint, 850, suit_det, None, .0044, smooth=4, uv=1.1))
    zf, zp = zipper(solid, edge, .705, 1.09)
    ch.add(Part("zipper", zf, ((-.16, -.34, .69), (.16, .0, 1.10)), zp, 420, lambda P: .0012 * np.abs(np.sin(P[:, 2] / .0078 * math.pi)), None, .0030, uv=1.0, hide=False, cast=False))
    many(ch, "pocket", pocket(solid, PK, PF, bulge=.006) + [(spoon, lambda c: T.metal(c, **STEEL))], ((-.25, -.30, .86), (-.10, -.02, 1.08)), 850, None, .0030, cast=False, uv=1.3)
    many(ch, "threads", [(FR[0], lambda c: dict(col=mix(FADE, hexc("#F1D9B4"), vnoise(c.P, 60, 3)), rough=.9)), (FR[1], lambda c: dict(col=mix(FADE, OR_LT, vnoise(c.P, 60, 3)), rough=.9))],
         ((-.33, -.08, .86), (.33, .32, 1.26)), 520, None, .0022, cast=False, hide=False)
    many(ch, "chain", [(links, lambda c: T.metal(c, **STEEL)), (padlock, lock_paint)], ((-.15, -.30, .89), (.15, .06, 1.21)), 1900, None, .0024, cast=False, hide=False, uv=1.2)
    many(ch, "belt", [(belt, lambda c: dict(col=mix(mix(leather(c, hexc("#33221A"), hexc("#8A6442"), 3), hexc("#C9A66B"), stitches(np.abs(c.P[:, 2] - BZ(c.P)) - .024, np.arctan2(c.P[:, 0], -c.P[:, 1]) * .25, .0105, .0014) * .8),
                                                  hexc("#0E0906"), step(.0052, .0040, np.hypot((np.abs(c.P[:, 0]) - .085) % .032 - .016, c.P[:, 2] - BZ(c.P))) * (c.P[:, 1] < -.05) * (np.abs(c.P[:, 0]) < .20) * (np.abs(c.P[:, 0]) > .08)), rough=.5)),
                      (buckle, metal)], ((-.32, -.32, .58), (.32, .36, .84)), 1300, None, .0040, smooth=5, uv=1.0)
    many(ch, "beltbits", [(keys, lambda c: T.metal(c, hexc("#A08A5C"), hexc("#4E4230"), hexc("#E2D3A6"), 6, .38)), (rag, rag_paint)], ((-.25, -.30, .49), (.27, .06, .70)), 1100, "Hips", .0028, cast=False, hide=False, uv=1.2)
    ch.add(Part("pants", pants, ((-.31, -.28, .15), (.31, .36, .70)), pants_paint, 2300, pants_det, None, .0056, smooth=4, uv=.95))
    boot_part(ch, work_boot(hexc("#46301F"), hexc("#A8804F"), hexc("#3A2718"), clean=.05), w=.080, l=.180, shaft=.102, top=.180)
    # seen from his own eyes a forearm this thick hides the hand behind it: slimmer there
    real_arms(ch, b, SK, None, strap_paint, skin_extra,
              lambda P: .0020 * step(.0010, -.0010, xw(P)) + .0009 * step(0, -.002, xw(P)) * np.sin(tape(P, TPX, .0105)[1] / .011 * TAU) + arm58_relief(P), strap_rel,
              lambda P: .0065 * step(.0035, -.0025, xb(P)) + .0035 * step(.003, -.002, xw(P)), xc=STX + STW, x0=STX - STW, shape=arm58, dx=DX, **ARM_OPT)
    return finish(ch, CARD, L, 1, "Koca", .905)


ARM_OPT = {}                                                                                        # 'fp' asks for denser arms
WHO = dict(koca=koca)
ARMS_ = (((-.35, -.5, 1), (-.45, .06, 1.02), .62), ((.15, -1, .1), (0, 0, .95), .85), ((.3, -1, .25), (0, 0, .28), .72), ((-.3, 1, .5), (0, .05, 1.45), .80))
HANDS_ = (((-.1, -.5, 1), (-.73, .05, 1.03), .40), ((-.2, -.6, -1), (-.73, .05, 1.03), .40), ((.1, -.5, 1), (.73, .05, 1.03), .40), ((-.1, -1, .15), (-.70, .05, 1.03), .40))
EXTRA = dict(koca=HANDS_ + (((.35, -.5, 1), (.45, .06, 1.02), .62),))


def main():
    opt = {a.split("=")[0]: a.split("=")[1] for a in ARGS if "=" in a}
    os.makedirs(HERE, exist_ok=True)
    for who in [a for a in ARGS if a in WHO]:
        clay = "clay" in ARGS
        fp = "fp" in ARGS                                                                          # SK_Koca_FPArms: both arms alone, for the owner's camera
        if fp:
            ARM_OPT.update(tris=6600, vox=.0019, root=.285)
        ch, info, lamp = WHO[who]()
        if fp:
            ch.name, ch.parts, ch._car = "Koca_FPArms", [p for p in ch.parts if p.name.startswith("arm")], None
        ch.build(tex=int(opt.get("tex", 4096)), clay=clay, reuse="paint" in ARGS, only=opt["only"].split(",") if "only" in opt else None)
        info["tris"] = ch.tris
        if fp and "nosheet" in ARGS:
            continue
        if "only" not in opt and not fp:
            pth = os.path.join(HERE, "looks.json")
            looks = json.load(open(pth, encoding="utf8")) if os.path.exists(pth) else {}
            looks[info.pop("row")] = info
            json.dump(dict(sorted(looks.items())), open(pth, "w", encoding="utf8"), indent=1)
        print("[G54]", who, json.dumps(info), flush=True)
        if "nosheet" not in ARGS:
            o = (0, lamp[1], lamp[2] - 1.655)
            ch.preview(face=(0, -.05 + o[1], 1.47 + o[2]), lamp=lamp, poses="noposes" not in ARGS, extra=() if "noextra" in ARGS else EXTRA.get(who, ARMS_), clay=clay, compare=False, fp=False,
                       tile=int(opt.get("tile", 620)))


if __name__ == "__main__":
    main()
