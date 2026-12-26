"""
G-167: prisoners' clothes made of what a prison has: coarse cloth, pieces of the old striped suits, sacks, blankets, rope, twine and wood. They take the place of the
clothes of G-161 that looked bought. Helpers: avatar_prison_g161.py; kit and rules: avatar_kit_g161.py (read its head first).
  blender -b --factory-startup -P Tools/Blender/avatar_prisonwear_g167.py -- <names or all> [clay] [paint] [tex=512]
What says "prison" from afar is the same on all of them: stencilled figures (never words), patches cut out of the striped suits, thread as thick as twine, nothing new.
Patches, ink and thread keep their own colour (tint weight 0), so a part stays prison wear in every colour a player gives it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_kit_g161 import *  # noqa: E402,F403
from avatar_prison_g161 import *  # noqa: E402,F403

INK_ = hexc("#25272C")                                                                              # stencil paint
ECRU, COAL = hexc("#D8CEB6"), hexc("#33343A")                                                       # the old striped suits
TWINE = "#EADFC6"                                                                                   # thick thread


class Avatar(Avatar):
    """The kit's Avatar; only the first-person sleeves end in a clean cut. Their owner looks at that end when he bends his arms: teeth of triangles stood there."""
    CUT = .285

    def export_arms(self, name, root=.285):
        super().export_arms(name, root - .070)                                                     # long triangles must not leave gaps in the cut

    def _export(self, ob, path):
        if "_FP_" in os.path.basename(path):
            self._clean_cut(ob)
        super()._export(ob, path)

    def _clean_cut(self, ob, rim=.0085, deep=.050):
        """Cut straight at |x| = CUT, turn the edge in by the cloth's thickness and give the sleeve an inside for the first centimetres."""
        me, bm = ob.data, bmesh.new()
        bm.from_mesh(me)
        n0, layers = len(bm.faces), [bm.verts.layers.shape[k] for k in bm.verts.layers.shape.keys()]

        def shift(v, d):
            v.co += d
            for l in layers:
                v[l] = v[l] + d
        for s in (1, -1):
            side = [f for f in bm.faces if (f.calc_center_median().x - self.cx) * s > 0]
            r = bmesh.ops.bisect_plane(bm, geom=list({v for f in side for v in f.verts}) + list({e for f in side for e in f.edges}) + side, dist=1e-5,
                                       plane_co=(self.cx + s * self.CUT, 0, 0), plane_no=(s, 0, 0), clear_inner=True)
            drop_scraps(bm, s, self.cx)
            edge = [e for e in r["geom_cut"] if e.is_valid and isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) == 1]
            vs = list({v for e in edge for v in e.verts})
            if len(vs) < 6:
                continue
            n_ = {}
            for e in edge:
                for v in e.verts: n_[v] = n_.get(v, 0) + 1
            if any(k != 2 for k in n_.values()): print("[G167] cut not closed: %d ends" % sum(k != 2 for k in n_.values()))
            c = sum((v.co for v in vs), Vector()) / len(vs)
            for step_ in (0, 1):
                r = bmesh.ops.extrude_edge_only(bm, edges=edge)["geom"]
                new = [v for v in r if isinstance(v, bmesh.types.BMVert)]
                for v in new:
                    q = Vector((0, c.y - v.co.y, c.z - v.co.z))
                    shift(v, q.normalized() * min(rim, q.length * .5) if step_ == 0 else Vector((s * deep, 0, 0)))
                for f in (q for q in r if isinstance(q, bmesh.types.BMFace)):
                    f.smooth = step_ == 1
                    f.normal_update()
                    m = f.calc_center_median()
                    want = Vector((-s, 0, 0)) if step_ == 0 else Vector((0, c.y - m.y, c.z - m.z))
                    if f.normal.dot(want) < 0:
                        f.normal_flip()
                edge = [e for e in r if isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) == 1 and all(v in set(new) for v in e.verts)]
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        print("[G167] clean cut: %d -> %d tris" % (n0, len(bm.faces)))
        bm.to_mesh(me)
        bm.free()


# ================================================================================================ cloth
def slubs(P, seed=0):
    """Thick uneven threads of coarse cloth, across and along: 0..1 each."""
    a, b = vnoise(P, (34, 34, 430), seed + 31), vnoise(P, (400, 400, 32), seed + 33)
    return step(.68, .90, a) * step(.35, .65, vnoise(P, (9, 9, 60), seed + 32)), step(.70, .92, b) * step(.4, .7, vnoise(P, (50, 50, 9), seed + 34)), a, b


def coarse(c, seed=0, dirt=.05, tone=1.0, slub=1.0, **kw):
    """Tintable prison cloth: boiled pale on top, grey in the folds, thick threads showing."""
    col = fabric(c, seed, dirt, tone, **kw)
    s, t, a, b = slubs(c.P, seed)
    col = mix(col, LT, np.maximum(s, t) * F(.46 * slub))
    return mix(col, DK, np.maximum(step(.30, .10, a), step(.28, .08, b)) * F(.22 * slub))


def coarse_h(P, k=1.0, seed=0):
    s, t, _, _ = slubs(P, seed)
    return twill(P, k) + F(.0007 * k) * np.maximum(s, t)


def swatch(P, kind, u, v, seed=0):
    """Cloth with a colour of its own, cut from something else. u, v: metres on the piece."""
    n = fbm(P, 26, 3, seed + 7)
    wv = np.sin(u * F(TAU / .0084)) * np.sin(v * F(TAU / .0084))
    if kind == "stripe":                                                                            # an old striped suit
        col = mix(ECRU, COAL, step(-.16, .16, np.sin((v + .0035 * (vnoise(P, 30, seed) - .5)) * F(TAU / .0300) + .6)))
    elif kind == "tick":                                                                            # a mattress
        w = np.abs(((u + .002 * (vnoise(P, 25, seed) - .5)) / F(.0250)) % 1 - .5) * F(.0250)
        col = mix(hexc("#D9D1BD"), hexc("#4C6076"), np.maximum(step(.0030, .0018, w), step(.0016, .0007, np.abs(w - .0068))) * .92)
    elif kind == "sack":
        col = mix(hexc("#94764C"), hexc("#CBAE7E"), np.clip(.5 + .5 * wv + .5 * (vnoise(P, 160, seed) - .5), 0, 1))
        col = mix(col, hexc("#7A5F3A"), step(.62, .8, vnoise(P, 60, seed + 3)) * .35)
    elif kind == "felt":                                                                            # a grey blanket with its red band
        col = mix(hexc("#5F605F"), hexc("#8B8A84"), step(.25, .75, fbm(P, 70, 3, seed)))
        col = mix(col, hexc("#7C3B33"), step(.0085, .0070, np.abs(v - .012)) * .9)
    elif kind == "hide":                                                                            # a piece of an old belt
        col = mix(hexc("#6A4327"), hexc("#A9784B"), step(.3, .7, n)) * (1 - .25 * step(.80, .95, ridged(P, 34, seed)))[:, None]
    elif kind == "suit":                                                                            # work suit
        col = mix(hexc("#A5521F"), hexc("#CF7E42"), step(.3, .7, n))
    elif kind == "blue":
        col = mix(hexc("#3F5064"), hexc("#73869A"), step(.25, .75, n))
    else:                                                                                           # plain: unbleached cotton
        col = mix(hexc("#A89B80"), hexc("#CFC4AA"), step(.25, .75, n))
    return np.clip(col * (.80 + .34 * n + .07 * wv)[:, None], 0, 1)


class Mend:
    """Pieces of other cloth sewn on by hand, each a dict: at (x, z), pts (outline round it), kind (swatch), on ("F" front, "B" back or P -> (U, mask)), turn (degrees the
    cloth is turned), sew ("whip" over the edge, "run" inside it), thread."""
    def __init__(self, *items, seed=0):
        self.it, self.seed = items, seed
        self.r = [max(math.hypot(*p) for p in i["pts"]) + .022 for i in items]

    def eval(self, P):
        """(signed distance, metres along the edge, which one, u, v) of the nearest piece."""
        n = len(P)
        d, al, k, u, v = np.full(n, 9, F), np.zeros(n, F), np.zeros(n, int), np.zeros(n, F), np.zeros(n, F)
        for i, (it, r) in enumerate(zip(self.it, self.r)):
            o = it.get("on", "F")
            U, m = (P[:, [0, 2]], P[:, 1] < .075) if o == "F" else (P[:, [0, 2]], P[:, 1] > .085) if o == "B" else o(P)
            V = U - A(*it["at"])
            m = np.where(m & (np.abs(V).max(1) < r))[0]
            if len(m):
                V = V[m]
                e = polygon(V, it["pts"]) + F(.0030) * (vnoise(P[m], 70, self.seed + i) - .5)
                j = e < d[m]
                m, V, e = m[j], V[j], e[j]
                d[m], al[m], k[m], u[m], v[m] = e, polyline(V, it["pts"], True)[1], i, V[:, 0], V[:, 1]
        return d, al, k, u, v

    def lift(self, P, h=.0042):
        return F(h) * step(.0030, -.0025, self.eval(P)[0])

    def _sewn(self, d, al, k):
        w = np.array([i.get("sew", "whip") == "whip" for i in self.it])[k]
        whip = step(.0082, .0066, np.abs(d + .0010)) * step(.27, .17, np.abs((al / F(.0150) + d * 18) % 1 - .5))
        return np.where(d < 1, np.where(w, whip, stitches(d + .0085, al, .0160, .0020, .52)), 0).astype(F)

    def detail(self, P):
        d, al, k, _, _ = self.eval(P)
        return .0016 * step(.0012, -.0012, d) - .0012 * bell(d, -.0080, .0032) - .0010 * bell(d, .0040, .0030) + .0015 * self._sewn(d, al, k)

    def paint(self, col, c, dark=None):
        """(colour, 0..1 where the tint does not reach)."""
        P = c.P
        d, al, k, u, v = self.eval(P)
        on, pc = step(.0012, -.0012, d), np.array(np.broadcast_to(col, (len(P), 3)))
        for i, it in enumerate(self.it):
            m = np.where((k == i) & (d < .004))[0]
            if len(m):
                t = math.radians(it.get("turn", 0))
                pc[m] = swatch(P[m], it["kind"], u[m] * F(math.cos(t)) + v[m] * F(math.sin(t)), v[m] * F(math.cos(t)) - u[m] * F(math.sin(t)), self.seed + 5 * i)
        pc = mix(pc, pc * 1.22 + F(.06), np.clip(bell(d, -.0015, .0024) * step(.3, .6, vnoise(P, 90, 4)) + np.clip(c.edge, 0, 1) * .5, 0, 1) * .7)      # frayed rim
        pc = mix(pc, pc * .62, np.clip(1.15 - c.ao * 1.15, 0, 1))
        col = mix(col, SEAM_ * .8 if dark is None else dark, bell(d, .0030, .0036) * .8)
        col = mix(col, pc, on)
        t = self._sewn(d, al, k)
        th = np.stack([hexc(i.get("thread", TWINE)) for i in self.it])[k]
        return mix(col, th * (.86 + .2 * vnoise(P, 260, 3))[:, None], t * .96), np.maximum(on, t)


def arm_frame(s, a0, x0, R=.080):
    """U on a sleeve: metres round the arm from angle a0 (0 on top, + to the front), metres along it from |x| = x0. s: side."""
    def f(P):
        a, _, x = arm_uv(P)
        return np.stack([((a - F(a0) + math.pi) % F(TAU) - F(math.pi)) * F(R), x - F(x0)], 1).astype(F), (P[:, 0] * s > .28) & (P[:, 2] > .90)
    return f


def leg_frame(s, a0, z0, R=.088):
    """The same on a trouser leg: metres round it from angle a0 (0 in front, + outside), metres up from z0."""
    def f(P):
        a, _ = leg_uv(P)
        return np.stack([((a - F(a0) + math.pi) % F(TAU) - F(math.pi)) * F(R) * F(s), P[:, 2] - F(z0)], 1).astype(F), (P[:, 0] * s > .0) & (P[:, 2] < .60)
    return f


def darn(P, U, rx, rz, seed=0, p=.0072):
    """A hole filled with wool: (0..1 where threads lie, their relief 0..1)."""
    u, v = U[:, 0], U[:, 1]
    i, j = np.floor(u / F(p)), np.floor(v / F(p))
    rnd = lambda q, k: vnoise(np.stack([q * 3.7, 0 * q, 0 * q], 1).astype(F), 1.0, seed + k)
    ln = lambda a, b, ra, rb, q, k: step(.0010, -.0010, np.abs(b) - F(rb) * np.sqrt(np.clip(1.08 - (a / F(ra)) ** 2 * F(.7), 0, 1)) * (.60 + .80 * rnd(q, k))) * (np.abs(a) < ra * 1.02)
    up, ac = ln(u, v, rx, rz, i, 1), ln(v, u, rz, rx, j, 2)
    su, sv = np.abs(np.sin(u * F(math.pi / p))), np.abs(np.sin(v * F(math.pi / p)))
    h = np.where((up > .5) & (ac > .5), np.where((i + j) % 2 == 0, su, sv), np.where(up > .5, su, sv))
    return np.maximum(up * step(.10, .45, su), ac * step(.10, .45, sv)).astype(F) * (np.abs(U).max(1) < 1), h.astype(F)


def scar(P, pts, side=-1, gap=.0135, reach=.0090):
    """A tear pulled together with thick thread: (its dark line 0..1, the thread 0..1, relief)."""
    d, al = path_xz(pts, side)(P)
    on = step(reach, reach - .0016, d) * step(.18, .10, np.abs((al / F(gap)) % 1 - .5))
    return bell(d, 0, .0024), on, .0016 * on - .0022 * bell(d, 0, .0026) + .0020 * bell(d, .0090, .0060) * (.55 + .45 * np.cos(al * F(TAU / gap) + 3.1))


# ================================================================================================ stencilled figures
def _arc(cx, cz, rx, rz, a, b, n=10):
    return [(cx + rx * math.sin(math.radians(t)), cz + rz * math.cos(math.radians(t))) for t in np.linspace(a, b, n)]      # degrees from the top, clockwise


_gx = lambda x, lo=-1, hi=1, w=.036: (lambda V: np.where((V[:, 1] > lo) & (V[:, 1] < hi), np.abs(V[:, 0] - x) - w, 9).astype(F))      # the bridges that hold a stencil together
_gz = lambda z, lo=-1, hi=1, w=.036: (lambda V: np.where((V[:, 0] > lo) & (V[:, 0] < hi), np.abs(V[:, 1] - z) - w, 9).astype(F))
_SIX = ([[(.165, .385), (.03, .345), (-.115, .215), (-.200, .01), (-.215, -.165)], _arc(0, -.165, .215, .25, 0, 360, 20)], [_gx(0, -1, -.25), _gz(-.05, -1, -.1)])
GLYPH = {"0": ([_arc(0, 0, .215, .415, 0, 360, 24)], [_gx(0)]),
         "1": ([[(.05, -.415), (.05, .415), (-.14, .26)]], []),
         "2": ([_arc(0, .195, .205, .22, -78, 118, 10) + [(-.205, -.415), (.225, -.415)]], [_gx(-.055, -1, -.33)]),
         "3": ([_arc(0, .205, .195, .21, -72, 180, 12), _arc(0, -.205, .215, .21, 0, 252, 13)], [_gz(0, .06)]),
         "4": ([[(.09, .415), (-.215, -.13), (.235, -.13)], [(.09, .415), (.09, -.415)]], [_gx(-.02, -.24, -.02)]),
         "5": ([[(.195, .415), (-.165, .415), (-.190, .04)] + _arc(0, -.145, .215, .27, -46, 236, 13)], [_gz(.27, -1, -.05), _gx(0, -1, -.25)]),
         "6": _SIX, "7": ([[(-.205, .415), (.215, .415), (-.07, -.415)]], [_gx(.075, .33)]),
         "8": ([_arc(0, .215, .175, .20, 0, 360, 18), _arc(0, -.195, .215, .22, 0, 360, 20)], [_gx(0)]),
         "9": ([[(-x, -z) for x, z in q] for q in _SIX[0]], [lambda V, g=g: g(-V) for g in _SIX[1]])}


def stencil(U, s, h, t=.170, gap=.74):
    """< 0 on the figures s, h metres high, centred on U = 0 (U: right, up)."""
    d = np.full(len(U), 9, F)
    for i, ch_ in enumerate(s):
        V = (U - A((i - (len(s) - 1) / 2) * gap * h, 0)) / F(h)
        m = np.where((np.abs(V[:, 0]) < .55) & (np.abs(V[:, 1]) < .75))[0]
        if len(m):
            V, (lines, cuts) = V[m], GLYPH[ch_]
            e = np.minimum.reduce([polyline(V, q)[0] for q in lines]) - F(t / 2)
            for g in cuts:
                e = np.maximum(e, -g(V))
            d[m] = np.minimum(d[m], e * F(h))
    return d


def printed(P, d, seed=0, worn=1.0):
    """0..1 where stencil paint still sits: a soft edge, cracked and washed out, a little of it blown past the edge."""
    on = step(.0013, -.0013, d + F(.0022) * (vnoise(P, 110, seed) - .5))
    left = step(.24, .52, fbm(P, 24, 3, seed + 3)) * (1 - .55 * step(.70, .84, vnoise(P @ rotm(20, 40, 10), (60, 60, 260), seed + 4)))
    dust = step(.011, .001, d) * step(.66, .82, vnoise(P, 380, seed + 5)) * F(.45)
    return np.maximum(on * mix(F(1), .22 + .74 * left, F(worn)), dust * (1 - on)).astype(F)


def number(P, text, x, z, h, back=False, seed=0, worn=1.0, roll=0.):
    """0..1 of the ink of a number on the front or back of the trunk."""
    a = math.radians(roll)
    U = np.stack([(P[:, 0] - F(x)) * (-1 if back else 1), P[:, 2] - F(z)], 1).astype(F) @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]], F)
    m = np.where(((P[:, 1] > .10) if back else (P[:, 1] < .04)) & (np.abs(U[:, 1]) < h) & (np.abs(U[:, 0]) < h * len(text)))[0]
    o = np.zeros(len(P), F)
    if len(m):
        o[m] = printed(P[m], stencil(U[m], text, h), seed, worn)
    return o


def loose(ring, n, seed, ln=(.010, .034), r=.0014, down=1.0):
    """(sdf, paint) of threads hanging off a torn edge."""
    L = threads(ring, n, seed, ln, r, down)
    return L, lambda c: tinted(hexc("#E8DEC8") * (.80 + .3 * vnoise(c.P, 60, 3))[:, None], .35, rough=.92)


ang = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07))                                               # round the trunk: 0 in front, + his left


def neckline(zf, zs, zb, yc=.078, r0=.140):
    """Edge of a round neck, given by its height in front, over the shoulders and at the nape and run through smoothly (a round hole would only graze the nape). < 0 above it."""
    m = (zf + zb) / 2
    a0, a1, a2 = F((m + zs) / 2), F((zf - zb) / 2), F((m - zs) / 2)

    def f(P):
        y = P[:, 1] - F(yc)
        a = np.arctan2(P[:, 0], -y)
        return ((a0 + a1 * np.cos(a) + a2 * np.cos(2 * a) - P[:, 2]) * F(1.12) + F(1.2) * np.clip(np.hypot(P[:, 0], y) - F(r0), 0, 1)).astype(F)
    return f


# ================================================================================================ T-shirt
def top_prisontee():
    """Coarse T-shirt, boiled a hundred times: the collar stretched and coming off, a darned hole, a piece of a striped suit, the number on the back. A: cloth. B: the ribbed collar."""
    av = Avatar("Top_PrisonTee", 2048)
    av.title, av.colours = "Numaralı Tişört", ("#A9AAA0", "#6C7072")
    END = .420
    nick = lambda P: np.clip(.046 - 4.4 * np.abs(P[:, 0] + .172 - .14 * (P[:, 2] - .56)), 0, 1) * (P[:, 1] < .05)              # torn up from the hem
    hz = lambda P: hem_line(P, .560, .013, 2) + nick(P) + .0045 * (vnoise(P, 60, 9) - .5)
    off = lambda P: bell(ang(P), .85, .36)                                                          # here the collar has come away from the cloth

    ring_ = neckline(1.096, 1.146, 1.166)

    def hole(P):
        return ring_(P) + F(.0030) * np.sin(ang(P) * 5 + 5 * vnoise(P, 8, 3))

    def solid(P):
        x = X(P)
        d = at_neck(P, hang(P), hole(P), .10)
        s = base.sleeve(P, 1.06) - F(.0060) * step(.30, .42, x)
        d = smin(d, s, .042) - crumple(P, .0075, step(.24, .29, x) * step(.43, .36, x) * (P[:, 2] > .85), (16, 8, 8), 15)
        return over_body(P, d - trunk_folds(P, 1.25, 1.1, 5, -1, .0065) - room(P))
    raw = lambda P: P[:, 0] < 0                                                                      # his right sleeve has lost its hem
    cf = lambda P: END + .10 * (P[:, 2] - 1.05) - X(P) + np.where(raw(P), .012 - .016 * vnoise(P, 70, 5) - .012 * step(.55, .8, vnoise(P, 28, 6)), 0).astype(F)
    MD = Mend(dict(at=(.140, .672), pts=[(-.056, -.050), (.050, -.058), (.060, .046), (-.050, .055)], kind="stripe", turn=8),
              dict(at=(-.155, .770), on="B", pts=[(-.046, -.038), (.050, -.046), (.044, .042), (-.050, .036)], kind="sack", turn=20, sew="run"), seed=3)
    SC = [(-.120, .842), (-.150, .828), (-.176, .800)]

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = solid(P) - MD.lift(P)
        d = smax(smax(d, hz(P) - z, .004), -cf(P), .004)
        d = smax(d, -(hole(P) - F(.0135) * off(P)), .003)
        d = hollow(P, d, END - .050 - x, .0065)
        return hollow(P, d, z - hz(P) - .060, .0065)
    SEAM = top_seams(yoke=0, extra=((lambda P: (np.where(P[:, 2] < .66, P[:, 2] - hz(P) - .018, 9).astype(F), P[:, 0] + P[:, 1])),))
    DU = lambda P: np.stack([P[:, 0] + .062, P[:, 2] - .722], 1)
    dn = lambda P: darn(P, DU(P), .027, .024, 4)
    front_ = lambda P: P[:, 1] < .06

    def paint(c):
        P = c.P
        col = coarse(c, 11, .05, 1.03, 1.1)
        col = mix(col, SEAM.paint(col, c, DK, THR), .75)
        col = mix(col, THR, stitches(cf(P) - .015, arm_uv(P)[0] * .08, .0095, .0012) * (P[:, 2] > .9) * ~raw(P) * .8)
        fr = step(.012, .001, cf(P)) * raw(P) * (P[:, 2] > .9) + step(.010, .001, P[:, 2] - hz(P)) * np.clip(nick(P) * 200, .25, 1)
        col = mix(col, LT, np.clip(fr, 0, 1) * step(.25, .6, vnoise(P, (90, 90, 90), 3)) * .8)         # frayed: pale threads
        col = stained(col, P, 3, .8, "#77623C") * (1 - .42 * sweat(P))[:, None]
        ln, th, _ = scar(P, SC)
        col = mix(col, DK * .7, ln * .8)
        w, h = dn(P)
        w = w * front_(P)
        col = mix(col, DK * .55, step(1.25, .95, np.hypot(DU(P)[:, 0] / .027, DU(P)[:, 1] / .024)) * front_(P) * .7)
        col = mix(col, hexc("#A47B3A") * (.50 + .80 * h)[:, None], w)
        col, on = MD.paint(col, c)
        col = mix(col, hexc(TWINE), th * .95)
        ink = np.maximum(number(P, "317", 0, .972, .118, True, 5), number(P, "317", -.125, .955, .036, False, 8, .7, 2))
        col = mix(col, INK_, ink * .92)
        col = T.grime(col, c, .05 + .16 * step(.75, .56, P[:, 2]), hexc("#6A5037"), 18)
        return tinted(col, 1 - np.maximum.reduce([on, w, th, ink * .9]), rough=.93)

    def det(P):
        w, h = dn(P)
        return coarse_h(P, 1.1) + SEAM.detail(P) + MD.detail(P) + scar(P, SC)[2] + .0020 * w * h * front_(P)
    av.add(Part("tee", shirt, ((-.47, -.25, .49), (.47, .36, 1.22)), paint, 4300, det, None, .0050, smooth=4, uv=1.1))
    wave = lambda P: F(.0040) * (.5 + .5 * np.sin(ang(P) * 11 + 6 * vnoise(P, 10, 7)))
    reg = lambda P: hole(P) - .0095 + .0110 * off(P)
    band = sheet(lambda P: base.skin(P) - F(.0015) - wave(P), lambda P: np.maximum(np.abs(reg(P)) - .0140, .93 - P[:, 2]), .0090, .0058, .005)

    def band_paint(c):
        P = c.P
        a = ang(P) * F(.12)
        col = coarse(c, 8, .06)
        col = mix(col * .74, col * 1.06, rib(P, a, .0070))
        col = mix(col, DK, bell(reg(P), .0130, .0022) * .6)
        col = mix(col, THR, stitches(reg(P) - .0098, a, .0095, .0012) * .6)
        return tinted(T.grime(col, c, .10, hexc("#6A5037"), 26), 0, 1, rough=.93)
    av.add(Part("neckband", band, ((-.20, -.15, .96), (.20, .27, 1.24)), band_paint, 720, lambda P: .0014 * rib(P, ang(P) * .12, .0070), None, .0036, smooth=4, uv=1.2, hide=False))
    at = lambda s, x0: (lambda t: (lambda a: ((s * x0, .099 + .076 * math.sin(a), 1.049 + .076 * math.cos(a)), (s, .3 * math.sin(a), .3 * math.cos(a))))(TAU * t))
    torn = lambda t: (front(solid, -.172 + .010 * (t - .5), .604 - .03 * abs(t - .5) * 2, hi=.0)[0], (.2, -1, .1))
    T.many(av, "threads", [loose(at(-1, END + .003), 6, 5, (.004, .009)), loose(torn, 4, 6, (.010, .026))], ((-.50, -.27, .54), (-.12, .22, 1.16)), 260, None, .0024, cast=False, hide=False)
    av.put_card(solid)
    return av


# ================================================================================================ sweatshirt
def top_sweatshirt():
    """Thick sweatshirt of the prison store: ribbed collar with the V under it, other cloth on the elbows, cuffs coming undone, the number across chest and back. A: cloth. B: ribs."""
    av = Avatar("Top_Sweatshirt", 2048)
    av.title, av.colours = "Mahkûm Kazağı", ("#B0AEA5", "#6E7176")
    END, HEM, CW, HB = .652, .556, .048, .622

    def trunk_(P):
        return smin(blouson(P) - F(.004) * step(.66, .74, P[:, 2]), sleeve_long(P, .0065, END, 1.2, 5, .0215, CW), .050)
    hole = neckline(1.112, 1.160, 1.178)

    def solid(P):
        z = P[:, 2]
        d = at_neck(P, trunk_(P), hole(P), .075) - trunk_folds(P, 1.25, 1.2, 8, -1) * step(.622, .66, z) - room(P, .7)
        d = d - F(.013) * bell(z, .642, .020) * step(.13, .06, X(P)) * (P[:, 1] < .02)             # room for a belt's buckle
        return over_body(P, d - crumple(P, .0095, bell(z, .672, .032), (13, 13, 9), 19), .0125)
    MD = Mend(dict(at=(0, 0), on=arm_frame(1, -1.62, .468), pts=_arc(0, 0, .046, .054, 0, 324, 10), kind="stripe", turn=6),
              dict(at=(0, 0), on=arm_frame(-1, -1.62, .468), pts=[(-.044, -.050), (.040, -.054), (.046, .046), (-.040, .052)], kind="felt", turn=0),
              dict(at=(.205, 1.000), on="B", pts=[(-.046, -.040), (.048, -.044), (.044, .044), (-.050, .038)], kind="tick", turn=70, sew="run"), seed=11)
    gone = lambda P: F(.016) * step(.50, .82, vnoise(P, (42, 42, 42), 6)) * step(.45, .53, X(P)) + F(.0045) * vnoise(P, 120, 7)      # the cuffs come undone

    def body_(P):
        x, z = X(P), P[:, 2]
        d = solid(P) - MD.lift(P)
        d = smax(smax(d, HEM - z, .006), -hole(P), .004)
        d = smax(d, x - END + gone(P), .003)
        return hollow(P, hollow(P, d, z - HEM - .050, .012), END - .045 - x, .0095)
    on_rib = lambda P: np.where(P[:, 2] < .70, HB - P[:, 2], X(P) - (END - CW)).astype(F)          # > 0 on hem and cuffs
    au = lambda P: ang(P) * F(.262)
    VEE = lambda P: np.maximum(np.maximum(X(P) * .80 - (P[:, 2] - 1.040) * .60, 1.02 - P[:, 2]), P[:, 1] - .02)               # the knitted wedge under the collar, < 0 inside
    SEAM = top_seams(yoke=0, extra=(lambda P: (np.where((P[:, 2] < .70) | (X(P) > .5), on_rib(P), 9).astype(F), au(P) + arm_uv(P)[0] * .06), lambda P: (np.where(P[:, 1] < .0, VEE(P), 9).astype(F), P[:, 2])))
    SC = [(-.232, .768), (-.196, .752), (-.170, .716), (-.132, .702)]

    def ribs(P):
        return rib(P, np.where(P[:, 2] < .70, au(P), arm_uv(P)[0] * F(.060)), .0096)

    def paint(c):
        P = c.P
        col = coarse(c, 31, .04, 1.0, .7)
        pill = step(.78, .92, vnoise(P, 190, 7)) * step(.42, .7, fbm(P, 9, 2, 8))                    # pilling
        col = mix(col, LT, pill * .40)
        col = mix(col, SEAM.paint(col, c, DK, THR), .85)
        r = np.maximum(step(-.001, .001, on_rib(P)), step(.001, -.001, VEE(P)))
        rb = np.where(P[:, 1] < .0, np.where(P[:, 2] > .98, rib(P, P[:, 0], .0096), ribs(P)), ribs(P))
        rb = np.where((X(P) > .5) | (P[:, 2] < .70), ribs(P), rb)
        col = mix(col, col * (.70 + .38 * rb)[:, None], r)
        e = END - gone(P) - X(P)
        col = mix(col, LT, step(.014, .002, e) * (X(P) > .5) * step(.3, .6, vnoise(P, (110, 110, 110), 4)) * .75)
        col = stained(col, P, 21, .6, "#77623C") * (1 - .30 * sweat(P))[:, None]
        ln, th, _ = scar(P, SC)
        col = mix(col, DK * .7, ln * .8)
        col, on = MD.paint(col, c)
        col = mix(col, hexc(TWINE), th * .95)
        ink = np.maximum(number(P, "048", -.012, .842, .088, False, 15), number(P, "048", 0, .952, .120, True, 16))
        col = mix(col, INK_, ink * .92)
        k = 1 - np.maximum.reduce([on, th, ink * .9])
        return tinted(T.grime(col, c, .05, hexc("#6A5037"), 18), (1 - r) * k, r * k, rough=.95)

    def det(P):
        r = np.maximum(step(-.001, .001, on_rib(P)), step(.001, -.001, VEE(P)))
        rb = np.where((X(P) > .5) | (P[:, 2] < .70), ribs(P), rib(P, P[:, 0], .0096))
        return .0011 * (fbm(P, (90, 90, 90), 3, 5) - .5) + .0024 * (fbm(P, (26, 26, 40), 3, 5) - .5) + SEAM.detail(P) + .0024 * rb * r + MD.detail(P) + scar(P, SC)[2]
    av.add(Part("body", body_, ((-.69, -.28, .53), (.69, .36, 1.22)), paint, 5600, det, None, .0054, smooth=4, uv=1.1))
    band = sheet(lambda P: base.skin(P) - F(.0040), lambda P: np.maximum(np.abs(hole(P) - .0060) - .0165, .97 - P[:, 2]), .0105, .0078, .008)

    def band_paint(c):
        P = c.P
        col = coarse(c, 33, .06)
        col = mix(col * .70, col * 1.06, rib(P, ang(P) * .118, .0080))
        col = mix(col, DK, bell(hole(P), .0215, .0022) * .6)
        return tinted(T.grime(col, c, .10, hexc("#6A5037"), 26), 0, 1, rough=.95)
    av.add(Part("neckband", band, ((-.20, -.14, 1.00), (.20, .27, 1.25)), band_paint, 760, lambda P: .0020 * rib(P, ang(P) * .118, .0080), None, .0038, smooth=4, uv=1.2, hide=False))

    def cuff(s):
        def g(t):
            a = TAU * t
            q = A(s * (END - .012), 0, 0)[None]
            y, z = P0y(q), P0z(q)
            return (s * (END - .006), y + .062 * math.sin(a), z + .062 * math.cos(a)), (s, .25 * math.sin(a), .25 * math.cos(a))
        return g
    j = lambda q, k: float(np.interp(X(q)[0], [abs(av.J["Left" + n][0]) for n in ("Arm", "ForeArm", "Hand")], [av.J["Left" + n][k] for n in ("Arm", "ForeArm", "Hand")]))
    P0y, P0z = (lambda q: j(q, 1)), (lambda q: j(q, 2))
    T.many(av, "threads", [loose(cuff(1), 5, 7, (.004, .009)), loose(cuff(-1), 6, 9, (.004, .009))], ((-.72, -.02, .96), (.72, .18, 1.14)), 320, None, .0024, cast=False, hide=False)
    av.put_card(solid, lift=.0125)
    return av


# ================================================================================================ small things
def nearby(f, c, r):
    """A small volume that is only worked out within r of c (many of them make one Part cheaply)."""
    c = A(*c)

    def g(P):
        e = norm(P - c)
        d = (e - F(r) + F(.004)).astype(F)
        d = np.maximum(d, F(.004))
        m = np.where(e < r)[0]
        if len(m):
            d[m] = np.minimum(f(P[m]), np.maximum(d[m], F(.004)))
        return d
    return g


def rope_paint(col="#B79C6C", seed=0, pitch=.012, C=None, n=2):
    """Hemp: strands wound round each other, hairy, dirty in the hollows."""
    b = hexc(col)

    def f(c):
        P = c.P
        if C is not None:
            _, al, u, v = T.tube3(P, C)
            s = np.abs(np.sin(np.arctan2(v, u) * n / 2 + al * F(TAU / pitch)))
        else:
            s = np.abs(np.sin((P[:, 0] + P[:, 2]) * F(math.pi / pitch * 2)))
        k = mix(b * .52, b * 1.18, step(.10, .85, s)) * (.84 + .32 * vnoise(P, 420, seed))[:, None]
        return dict(col=T.grime(k, c, .06, hexc("#6B5436"), 40), rough=.92, M=np.zeros((len(P), 3), F))
    return f


def cord_of(pts, r, twisted=True, pitch=.013):
    """A cord through 3D points."""
    C = curve(np.array(pts, F), 3)
    mid = (C.min(0) + C.max(0)) / 2
    return nearby((lambda P: T.cord(P, C, r, pitch)) if twisted else (lambda P: T.tube3(P, C)[0] - F(r)), mid, float(norm(C - mid).max()) + r * 3)


def cord_items(sdf, pts, r=.0036, lift=.0040, col="#CBB88F", pitch=.010, k=5, seed=0):
    """[(sdf, paint)] of a twisted cord lying on a surface along (x, z) points of its front."""
    C = curve(on_front(sdf, pts, lift), k)
    mid, rad = (C.min(0) + C.max(0)) / 2, float(norm(C - (C.min(0) + C.max(0)) / 2).max()) + r * 3
    return [(nearby(lambda P: T.cord(P, C, r, pitch), mid, rad), rope_paint(col, seed, pitch, C))]


def fluff(p, n, r, seed=0):
    """Cotton coming out of a tear: (sdf, paint)."""
    rnd, B = random.Random(seed), basis(n)
    bl = [(p + (B @ A(rnd.uniform(-1, 1) * r * .75, rnd.uniform(-.1, .55) * r, rnd.uniform(-1, 1) * r * .55)).astype(F), r * rnd.uniform(.30, .52)) for _ in range(9)]

    def f(P):
        d = None
        for q, w in bl:
            e = sphere(P, q, w)
            d = e if d is None else smin(d, e, r * .22)
        return d - F(r * .30) * (fbm(P, 2.6 / r, 3, seed) - .5)

    def g(c):
        P = c.P
        col = mix(hexc("#A79F8E"), hexc("#EFEADD"), step(.25, .75, fbm(P, 3.4 / r, 3, seed + 1) * .6 + .5 * np.clip(c.ao, 0, 1)))
        return dict(col=mix(col, hexc("#8D8068"), step(.62, .85, vnoise(P, 60, seed + 2)) * .35), rough=.97, M=np.zeros((len(P), 3), F))
    return nearby(f, p, r * 2.4), g


def strip(solid, at, text, w=.050, h=.019, roll=0., seed=0, lift=.0030):
    """The number on a strip of white cloth, sewn on with four big stitches a side: (sdf, paint)."""
    a = math.radians(roll)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]], F)
    uv = lambda P: (P[:, [0, 2]] - A(*at)) @ R
    rg = lambda P: np.maximum(np.maximum(np.maximum(np.abs(uv(P)[:, 0]) - w, np.abs(uv(P)[:, 1]) - h) - .0022 * (vnoise(P, 110, seed) - .5), P[:, 1] - .05), np.abs(P[:, 2] - at[1]) - w)

    def g(c):
        P = c.P
        U, d = uv(P), rg(P)
        col = hexc("#DAD2BF") * (.84 + .26 * fbm(P, 40, 3, seed + 8) + .07 * np.sin(U[:, 0] * F(TAU / .006)) * np.sin(U[:, 1] * F(TAU / .006)))[:, None]
        col = mix(col, hexc("#A88F62"), step(.55, .8, fbm(P, 22, 3, seed + 9)) * .35)
        ink = step(.0008, -.0008, stencil(U, text, h * 1.24) + F(.0012) * (vnoise(P, 200, seed) - .5)) * (.70 + .30 * step(.25, .5, vnoise(P, 120, seed + 1)))
        col = mix(col, INK_, ink * .94)
        s = stitches(d + .0042, U[:, 0] + U[:, 1] * 1.3, .0105, .0013, .5)
        col = mix(mix(col, DK, bell(d, -.0042, .0030) * .30), hexc("#7A3A34"), s * .95)
        return dict(col=T.grime(col, c, .08, hexc("#6A5037"), 26), rough=.9, M=np.zeros((len(P), 3), F))
    return sheet(solid, rg, lift, .0032, .0025), g


# ================================================================================================ work shirt
def top_chambray():
    """Blue-grey work shirt, sleeves rolled to the elbow, the number on a strip of cloth, the pocket torn off at a corner, a mended tear, one button of wood and one gone. A: shirt. B: stripes of the undershirt."""
    av = Avatar("Top_Chambray", 2048)
    av.title, av.colours = "Mahkûm Gömleği", ("#8197A8", "#34353B")
    edge = lambda z: np.interp(z, [.60, .945, .985, 1.03, 1.10, 1.20], [0, 0, .016, .040, .064, .092]).astype(F)

    def solid(P):
        z, x = P[:, 2], X(P)
        d = smin(smin(base.torso(P), base.sleeve(P, 1.04), .040), base.legs(P), .035)
        d = d - crumple(P, .0110, bell(z, .772, .050) * step(.02, .08, x), (6, 6, 20), 43, rotm(0, 14, 0))
        d = d - crumple(P, .0070, step(.24, .29, x) * step(.43, .38, x) * (z > .85), (18, 8, 8), 45)
        return over_body(P, d - trunk_folds(P, .60, 1.15, 14, -1) - room(P))
    plk = lambda P: np.maximum(np.abs(P[:, 0] + .004) - .021, np.maximum(P[:, 1] - .02, P[:, 2] - .980))
    roll2 = lambda P: smin(rolled(P, .462, .0790), rolled(P, .438, .0765) + F(.0015), .003)
    MD = Mend(dict(at=(.186, .962), on="B", pts=[(-.040, -.046), (.044, -.052), (.050, .040), (-.036, .050)], kind="stripe", turn=84),
              dict(at=(-.130, .760), on="B", pts=[(-.040, -.036), (.044, -.040), (.038, .038), (-.044, .034)], kind="tick", turn=12, sew="run"), seed=21)
    SC = [(.098, .846), (.132, .836), (.150, .806), (.152, .772)]
    PK = [(-.186, .950), (-.082, .946), (-.080, .868), (-.098, .850), (-.168, .854), (-.184, .872)]     # where the pocket was sewn on; its upper outer corner hangs down
    PT_ = [(-.140, .9485)] + PK[1:] + [(-.185, .914)]
    FL = [(-.140, .9485), (-.185, .914), (-.170, .902), (-.150, .899)]
    old, flap, bare = poly_xz_(PK), poly_xz_(FL), lambda P: np.maximum(poly_xz_(PK)(P), -poly_xz_(PT_)(P))

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = solid(P) - .0030 * step(.0015, -.0015, plk(P)) - MD.lift(P)
        d = smax(d, -np.maximum(x - edge(z), P[:, 1] - .03), .005)
        d = smax(d, -cone(P, (0, .090, 1.14), (0, .03, 1.44), .098, .170), .008)
        d = smax(smax(d, x - .462, .006), .668 - z, .008)
        inside = np.minimum(np.maximum(base.skin(P), np.maximum(x - .17, .90 - z)), np.maximum(base.arm(P), .40 - x)) - F(.0045)
        return smin(np.maximum(d, -inside), roll2(P), .004)
    SEAM = top_seams(yoke=1.018)

    def cloth_(c, seed, slub=1.0):
        """Coloured warp, white weft: pale threads all over."""
        P = c.P
        col = coarse(c, seed, .05, 1.0, slub)
        w = vnoise(P, (520, 520, 120), seed + 21) - vnoise(P, (130, 130, 520), seed + 22)
        return col * (1 + .24 * w)[:, None]

    def paint(c):
        P = c.P
        r, a, y, z = s_ax(P)
        x = X(P)
        on = (roll2(P) < .004) * (P[:, 2] > .93)
        col = cloth_(c, 41)
        col = mix(col, SEAM.paint(col, c, DK, THR), .85)
        col = mix(col, DK, bell(plk(P), .001, .0020) * .6)
        col = mix(col, THR, stitches(plk(P) + .0070, P[:, 2], .0105, .0013) * .8)
        for i, z0 in enumerate((.915, .840, .762)):                                                 # buttonholes; the middle button is gone, its thread is left
            q = np.maximum(np.abs(P[:, 0] + .004) - .0012, np.abs(P[:, 2] - z0) - .0095)
            col = mix(col, DK * .6, step(.0014, -.0004, q) * (P[:, 1] < .02) * (i == 1))
        col = mix(col, LT, on * (.42 + .30 * vnoise(P, (300, 300, 80), 3)))                         # the pale wrong side of the cloth
        col = mix(col, THR, stitches(np.abs(x - .462) - .021, a * .08, .0105, .0013) * on * .8)
        col = stained(col, P, 33, .7, "#77623C") * (1 - .36 * sweat(P))[:, None]
        b = step(.0008, -.0008, bare(P)) * (P[:, 1] < .05)                                          # never saw the sun
        col = mix(col, col * .62, b)
        col = mix(col, DK * .5, step(.0016, .0008, np.hypot(np.abs(old(P) + .0055), ((P[:, 0] + P[:, 2]) / .0100 % 1 - .5) * .0100)) * step(.004, -.004, bare(P)) * (P[:, 1] < .05) * .9)
        ln, th, _ = scar(P, SC)
        col = mix(col, DK * .7, ln * .8)
        col, m = MD.paint(col, c)
        col = mix(col, hexc(TWINE), th * .95)
        ink = number(P, "2417", -.030, .922, .092, True, 26, .55)
        col = mix(col, INK_, ink * .9)
        return tinted(T.grime(col, c, .05, hexc("#6A5037"), 18), 1 - np.maximum.reduce([m, th, ink * .9]), rough=.93)
    av.add(Part("shirt", shirt, ((-.53, -.24, .65), (.53, .34, 1.22)), paint, 5100, lambda P: coarse_h(P) + SEAM.detail(P) + MD.detail(P) + scar(P, SC)[2], None, .0050, smooth=4, uv=1.1))
    neck_z = lambda P: 1.108 - .026 * bell(P[:, 0], 0, .08) - P[:, 2]

    def under(P):
        d = base.skin(P) - F(.0065) - .003 * bell(neck_z(P), .010, .008) - crumple(P, .0040, bell(P[:, 2], 1.0, .07), (8, 8, 20), 21) * step(.0, .02, neck_z(P))
        return np.maximum(np.maximum(smax(d, -neck_z(P), .004), X(P) - .15), np.maximum(P[:, 1] - .16, .86 - P[:, 2]))

    def under_paint(c):
        P = c.P
        s = step(-.12, .12, np.sin((P[:, 2] - 1.047 + .003 * vnoise(P, 18, 2)) * TAU / .046))
        a = coarse(c, 4, .08)
        w = mix(a * hexc("#DCD2BA") * 1.18, a, 1 - s)
        return tinted(mix(w, hexc("#8E8167"), stitches(neck_z(P) - .017, P[:, 0], .009, .0012) * .7), 0, 1 - s, rough=.93)
    av.add(Part("under", under, ((-.17, -.20, .85), (.17, .18, 1.17)), under_paint, 900, lambda P: coarse_h(P, .8), None, .0045, smooth=4))
    clb = lambda P: smin(base.torso(P), base.sleeve(P), .04)
    CL = ((.074, 1.206), (.128, 1.196), (.166, 1.122), (.134, 1.026), (.060, 1.090), (.066, 1.156))
    col0 = collar(clb, (.112, .122), CL, 1.176, .028, by=.05, lift=.0100, half=.0062)
    coll = lambda P: smax(col0(P), np.where(P[:, 1] > .05, X(P) - .165, -1).astype(F), .012)
    c_out = lambda P: np.where(P[:, 1] < .05, polygon(mx(P)[:, [0, 2]], CL), np.maximum(np.abs(P[:, 2] - 1.176) - .028, X(P) - .165)).astype(F)

    def coll_paint(c):
        P = c.P
        d = c_out(P)
        col = mix(cloth_(c, 44), LT, bell(d, 0, .006) * step(.25, .6, vnoise(P, 70, 5)) * .75)      # worn white along its edge
        col = mix(col, THR, stitches(d + .0085, P[:, 0] + P[:, 2], .0105, .0013) * .8)
        return tinted(T.grime(col, c, .10 + .3 * step(1.16, 1.20, P[:, 2]), hexc("#6A5037"), 26), 1, rough=.93)
    av.add(Part("collar", coll, ((-.24, -.20, .98), (.24, .30, 1.26)), coll_paint, 860, lambda P: coarse_h(P), None, .0042, smooth=4, uv=1.1))
    front_ = lambda P: solid(P) - F(.0030)
    ppk, pfl = poly_xz_(PT_), flap
    gape = lambda P: solid(P) - F(.0085) * bell(np.hypot(P[:, 0] + .128, P[:, 2] - .925), 0, .034)

    def pk_paint(c):
        P = c.P
        d, o = ppk(P), old(P)
        col = cloth_(c, 46)
        for q in (.0060, .0115):
            col = mix(col, THR, stitches(np.where(o > -.02, o + F(q), 9), P[:, 0] + P[:, 2], .0100, .0012) * .85)
        return tinted(mix(col, DK, bell(d, .001, .0018) * .5), 1, rough=.93)

    def fl_paint(c):
        P = c.P
        col = mix(cloth_(c, 47), LT, .45 + .4 * bell(pfl(P), 0, .005))
        return tinted(mix(col, DK, bell(pfl(P), .001, .0016) * .5), 1, rough=.93)
    WOOD = lambda c: dict(col=T.wood(c, hexc("#9A7444"), 0, 4), rough=.6, M=np.zeros((len(c.P), 3), F))
    bt = buttons(front_, (.915,), -.004, .0100, col="#CFC4AC", light="#F0E8D6") + [(lambda P, q=front(front_, -.003, .762): T.sewn_button(P, q[0] + q[1] * F(.0045), q[1], .0135), WOOD)]
    hang_ = [loose(lambda t: (front(front_, -.004 + .004 * t, .840)[0], (.1, -1, 0)), 3, 3, (.012, .022), .0012), loose(lambda t: (front(solid, -.186 + .020 * t, .945 - .020 * t)[0], (-.3, -1, .1)), 4, 8, (.010, .020), .0012)]
    T.many(av, "bits", [(sheet(gape, ppk, .0045, .0040, .003), pk_paint), (sheet(gape, pfl, .0135, .0034, .003), fl_paint), strip(solid, (-.130, .990), "2417", roll=-3, seed=5)] + bt + hang_,
           ((-.22, -.26, .73), (.03, .0, 1.03)), 1150, None, .0030, cast=False, uv=1.5, hide=False)
    av.put_card(solid)
    return av


# ================================================================================================ padded jacket
def top_quilted():
    """Padded camp jacket: upright quilting, stand-up collar, wooden pegs in loops of rope, one of them lost and tied with string, cotton coming out of the tears. A: jacket. B: collar, cuffs, pocket."""
    av = Avatar("Top_Quilted", 2048)
    av.title, av.colours = "Pamuklu Ceket", ("#7F7B66", "#4D4B46")
    END, HEM, N, CW = .648, .560, 34, .040
    lay = lambda P: np.minimum(hang(P) + .004, base.torso(P) - .006)
    cuffy = lambda P: step(END - CW - .003, END - CW + .003, X(P)) * (P[:, 2] > .9)
    neck_ = lambda P: cone(P, (0, .094, 1.06), (0, .068, 1.30), .112, .121)

    def plain(P):
        d = smin(lay(P), sleeve_long(P, .0110, END, .75, 13, .0245, CW), .050)
        return over_body(P, d, .018) - F(.004)

    def tube(P):
        """0 in a seam, 1 on top of a pad: upright on the trunk, lengthwise on the sleeves."""
        a, _, x = arm_uv(P)
        on, w = armhole(P), .010 * (vnoise(P, 9, 6) - .5)
        t = np.where(on > 0, np.abs(np.sin(a * F(4.5) + w * 20)), np.abs(np.sin((ang(P) + w * 1.6) * F(N / 2))))
        return (t * step(.0, .014, np.abs(on)) * (1 - cuffy(P)) * step(HEM + .016, HEM + .034, np.where(x > .30, 9, P[:, 2]))).astype(F)
    lap = lambda P: np.where(P[:, 1] < .02, step(-.0025, .0025, P[:, 0] + .017) * step(.085, .02, P[:, 0]), 0).astype(F)            # his left side lies over the right

    def solid(P):
        t = tube(P)
        puck = .0034 * (vnoise(P, (30, 30, 46), 9) - .5) * (1 - t) - .0050 * (vnoise(P, (13, 13, 17), 5) - .5) * t               # the thread gathers the cloth
        return plain(P) - F(.0125) * np.where(armhole(P) > 0, .62, 1.0) * t ** .60 + puck - .55 * trunk_folds(P, 1.0, .8, 22) - F(.0065) * lap(P)

    def coll(P):
        """Standing collar of two pads."""
        z = P[:, 2] - .10 * np.clip(P[:, 1] - .08, -.08, .2)
        t = np.abs(np.sin((z - 1.186) * F(math.pi / .046)))
        d = smax(np.abs(neck_(P) - .003) - .0085 - .0070 * t ** .6, z - 1.186, .012)
        return np.maximum(np.maximum(d, 1.075 - z), -np.maximum(np.abs(P[:, 0] + .006) - .014 - .16 * np.clip(z - 1.10, 0, 1), P[:, 1] - .03))
    MD = Mend(dict(at=(.190, 1.070), on=lambda P: (np.stack([P[:, 0], P[:, 1] * .8 + 1.0], 1), P[:, 2] > 1.02), pts=[(-.052, -.062), (.054, -.056), (.050, .066), (-.056, .060)], kind="stripe", turn=0),
              dict(at=(-.120, .720), on="B", pts=[(-.062, -.052), (.056, -.058), (.062, .050), (-.056, .056)], kind="sack", turn=10),
              dict(at=(0, 0), on=arm_frame(-1, -1.62, .468), pts=[(-.046, -.052), (.044, -.056), (.050, .048), (-.042, .054)], kind="felt"), seed=31)
    TEAR = [(-.205, .752), (-.180, .744), (-.162, .716), (-.166, .690)]
    tear = lambda P: np.where(P[:, 1] < .06, polyline(P[:, [0, 2]], TEAR)[0] - F(.0095) * np.clip(1.2 - np.hypot(P[:, 0] + .176, P[:, 2] - .722) / .042, 0, 1), 9).astype(F)

    def jacket(P):
        x, z = X(P), P[:, 2]
        d = solid(P) - MD.lift(P, .0050)
        d = d + F(.0110) * step(.004, -.004, tear(P)) - F(.0030) * bell(tear(P), .007, .005)
        d = smax(d, -(neck_(P) - .006), .010)
        d = smax(d, HEM - z, .008)
        d = smax(d, x - END, .006)
        return hollow(P, hollow(P, d, z - HEM - .055, .014), END - .045 - x, .0110)
    SD = lambda P: np.where((X(P) > .16) & (P[:, 2] < .95) & (armhole(P) < 0), P[:, 1] - .070, 9).astype(F)

    def paint(c):
        P = c.P
        a, _, x = arm_uv(P)
        on = armhole(P) > 0
        t = tube(P)
        cu = cuffy(P)
        col = coarse(c, 51, .05, 1.0, .8, wear=.9)
        sm = np.where(on, np.arcsin(np.clip(t, 0, 1)) * F(.080 / 4.5), np.arcsin(np.clip(t, 0, 1)) * F(.27 * 2 / N)).astype(F)
        sm = np.where(cu > .5, 9, sm)
        col = mix(col, DK, bell(sm, 0, .0036) * .72)
        col = mix(col, THR, stitches(sm, np.where(on, x, P[:, 2]), .0125, .0014, .5) * .85)
        col = mix(col, LT, step(.80, 1.0, t) * .34 * step(.35, .7, vnoise(P, 26, 8)))
        l_ = np.where(P[:, 1] < .02, P[:, 0] + .017, 9).astype(F)
        col = mix(col, DK * .6, bell(l_, -.0025, .0030) * .85)
        col = mix(col, THR, stitches(l_ - .0085, P[:, 2], .0125, .0014, .5) * .85)
        col = mix(col, LT, bell(l_, .0015, .0022) * .5)
        hm = np.where(P[:, 2] < .70, P[:, 2] - HEM - .020, 9).astype(F)
        col = mix(col, THR, stitches(hm, ang(P) * .27, .0125, .0014, .5) * .85)
        col = mix(col, LT, step(.010, .0, P[:, 2] - HEM) * step(.3, .6, vnoise(P, 60, 3)) * .6)
        col = mix(col, DK, bell(np.abs(armhole(P)) * (P[:, 2] > .9), 0, .0026) * (P[:, 2] > .92) * step(.40, .34, x) * .7)
        col = mix(col, DK, bell(SD(P), 0, .0020) * .6)
        cc = coarse(c, 53, .10, .96)
        cc = mix(cc, THR, stitches(np.abs(x - END + CW * .5) - .013, a * .06, .0110, .0013, .5) * .85)
        cc = mix(cc, LT, step(.010, .0, END - x) * step(.25, .6, vnoise(P, 90, 6)) * .8)
        col = mix(col, cc, cu)
        col = stained(col, P, 23, .8, "#6B5A3A")
        e = tear(P)
        col = mix(col, LT, bell(e, .003, .004) * .7)
        ho = step(.0012, -.0012, e)
        col = mix(col, hexc("#CFC7B4") * (.70 + .4 * fbm(P, 90, 3, 5))[:, None], ho)
        col, m = MD.paint(col, c)
        ink = number(P, "173", .01, .935, .112, True, 36)
        col = mix(col, hexc("#E3DBC8"), ink * .9)
        k = 1 - np.maximum.reduce([m, ho, ink * .9])
        col = T.grime(col, c, .06 + .10 * step(.70, .56, P[:, 2]), hexc("#5F4A33"), 18)
        return tinted(col, (1 - cu) * k, cu * k, rough=.92)

    def rel(P):
        t = tube(P)
        a = ang(P) * F(.27)
        cr = ridged(np.stack([a, 0 * a, P[:, 2]], 1), (30, 1, 88), 7) ** 3 * (1 - t) ** .5 * (armhole(P) < 0) * (P[:, 2] > HEM + .02)       # small puckers running into each seam
        return coarse_h(P, 1.0) + .0018 * cr + MD.detail(P) + .0014 * (fbm(P, 34, 3, 5) - .5)
    av.add(Part("jacket", jacket, ((-.70, -.28, .53), (.70, .37, 1.22)), paint, 5300, rel, None, .0052, smooth=4, uv=1.1))

    def coll_paint(c):
        P = c.P
        z = P[:, 2] - .10 * np.clip(P[:, 1] - .08, -.08, .2)
        t = np.abs(np.sin((z - 1.186) * F(math.pi / .046)))
        col = coarse(c, 55, .12, .98)
        sm = np.arcsin(np.clip(t, 0, 1)) * F(.046 / math.pi)
        col = mix(mix(col, DK, bell(sm, 0, .0030) * .7), THR, stitches(sm, ang(P) * .12, .0110, .0013, .5) * .85)
        col = mix(col, LT, bell(z, 1.186, .006) * step(.3, .6, vnoise(P, 60, 4)) * .6)
        return tinted(T.grime(col, c, .14, hexc("#5F4A33"), 26), 0, 1, rough=.92)
    av.add(Part("collar", coll, ((-.17, -.09, 1.05), (.17, .25, 1.23)), coll_paint, 720, lambda P: coarse_h(P), None, .0044, smooth=4, uv=1.1, hide=False))
    srf = lambda P: jacket(P)
    it, WD = [], (hexc("#8F6A3E"), hexc("#C9A36C"))
    for i, z0 in enumerate((1.040, .946, .852, .758, .664)):
        p, n = front(plain, -.004, z0)
        p = p + n * F(.0150)
        B = basis(n, (.02 * math.sin(i * 5), 0, 1))
        w = lambda P, B=B, p=p: (P - p) @ B
        if i != 3:
            def peg(P, w=w):
                q = w(P)
                return np.minimum(cone(q, (-.0245, .0085, 0), (0, .0095, 0), .0058, .0088), cone(q, (0, .0095, 0), (.0245, .0085, 0), .0088, .0058))

            def peg_paint(c, i=i):
                col = T.wood(c, WD[0], 0, 6 + i)
                col = mix(col, WD[1], np.clip(c.edge, 0, 1) * .4 + .25 * vnoise(c.P, 90, i))
                return dict(col=T.grime(col, c, .10, hexc("#3E2C1C"), 40), rough=.62, M=np.zeros((len(c.P), 3), F))
            it.append((nearby(peg, p, .045), peg_paint))
            loop_ = [(-.064, .004), (-.036, .0085), (-.008, .0115), (.0055, .001), (-.006, -.0100), (-.036, -.0075), (-.064, -.004)]
            it += cord_items(srf, [(x_ - .004, z0 + dz) for x_, dz in loop_], .0033, .0042, "#C7B283", .0100, 3, i)
            it += cord_items(srf, [(x_ - .004, z0 + dz) for x_, dz in ((.066, .002), (.034, .003), (.004, .000))], .0036, .0046, "#C7B283", .0100, 4, i + 9)
        else:                                                                                       # tied with string
            for q in ([(-.060, 0), (-.030, .004), (.0, .0)], [(.060, .002), (.030, -.003), (.0, .0)], [(0, 0), (.022, .017), (.040, .008), (.026, -.006), (0, 0)], [(0, 0), (-.020, .015), (-.036, .004), (-.022, -.008), (0, 0)], [(0, 0), (.010, -.024), (.020, -.046)], [(0, 0), (-.012, -.020), (-.014, -.050)]):
                it += cord_items(srf, [(x_ - .004, z0 + dz) for x_, dz in q], .0028, .0055, "#DCD3BC", .0080, 4, i)
            k0, kn = front(srf, -.004, z0)
            it.append((nearby(lambda P, k0=k0, kn=kn: sphere(P, k0 + kn * F(.0065), .0068), k0, .03), rope_paint("#DCD3BC", 3, .008)))
        for s in (1, -1):                                                                           # the ends are sewn down under a scrap of leather
            at = (s * .069 - .004, z0 + .001)
            tri = [(at[0] - .013, at[1] - .013), (at[0] + .013, at[1] - .012), (at[0] + .012, at[1] + .013), (at[0] - .012, at[1] + .012)]
            rg = poly_xz_(tri)
            c0 = front(srf, *at)[0]

            def lp(c, rg=rg):
                col = T.leather(c, hexc("#4E3826"), hexc("#94714A"), 3)
                return dict(col=mix(col, hexc(TWINE), stitches(rg(c.P) + .0040, c.P[:, 0] + c.P[:, 2], .0080, .0012, .5) * .9), rough=.65, M=np.zeros((len(c.P), 3), F))
            it.append((nearby(sheet(srf, rg, .0040, .0030, .002), c0, .04), lp))
    T.many(av, "pegs", it, ((-.10, -.29, .59), (.10, .0, 1.08)), 1450, None, .0030, cast=False, hide=False, uv=1.35)
    PKT = [(.098, .716), (.216, .708), (.214, .622), (.196, .606), (.112, .610), (.098, .630)]
    rg = poly_xz_(PKT)
    puffy = lambda P: plain(P) - F(.0100) - F(.007) * bell(np.hypot(P[:, 0] - .156, P[:, 2] - .662), 0, .045)

    def pk_paint(c):
        P = c.P
        d = rg(P)
        col = coarse(c, 57, .08)
        for o in (.0065, .0125):
            col = mix(col, THR, stitches(d + F(o), P[:, 0] + P[:, 2], .0115, .0013, .5) * .85)
        return tinted(T.grime(mix(col, DK, bell(d, .001, .002) * .6), c, .10, hexc("#5F4A33"), 22), 0, 1, rough=.92)
    fl = [fluff(*front(solid, x_, z_), r_, s_) for x_, z_, r_, s_ in ((-.182, .738, .021, 3), (-.165, .706, .017, 5))]
    T.many(av, "bits", [(sheet(puffy, rg, .0045, .0060, .004), pk_paint), strip(lambda P: plain(P) - F(.0095), (-.135, .960), "173", .046, .021, 2, 15, .0040)] + fl, ((-.23, -.29, .59), (.24, .0, .99)), 700, None, .0034, cast=False, hide=False, uv=1.35)
    av.put_card(lambda P: plain(P) - F(.0095), lift=.0145)
    return av


# ================================================================================================ bib overalls
def top_workbib():
    """Patched bib overalls over the striped undershirt: one strap tied in a knot, the other hangs down his back and that corner of the bib has folded over; a loop for tools with a rag in it. A: overalls. B: dark stripes."""
    av = Avatar("Top_WorkBib", 2048)
    av.title, av.colours = "Yamalı Salopet", ("#6F7F86", "#34353B")
    HEM, END, PER = .574, .556, .052
    hole = neckline(1.108, 1.156, 1.174)

    # the undershirt: long sleeves pushed up over the elbow
    def shirt_solid(P):
        x = X(P)
        d = at_neck(P, smin(base.torso(P), base.legs(P), .035), hole(P), .09)
        s = sleeve_long(P, .0010, END + .02, 1.0, 17)
        for i, (x0, t, ph) in enumerate(((.500, .016, .4), (.522, -.012, 2.0), (.541, .010, 3.6))):  # cloth pushed together under the elbow
            a = arm_uv(P)[0]
            s = np.where(x > .44, s - F(.0062) * T.fold(x - x0 - F(t) * np.cos(a - ph + (P[:, 0] > 0)) - .010 * (vnoise(P, 14, 30 + i) - .5), .0085), s).astype(F)
        d = smin(d, s, .042) - crumple(P, .0080, bell(P[:, 2], .775, .055) * step(.03, .10, x), (6, 6, 20), 7, rotm(0, 14, 0))
        return over_body(P, d - trunk_folds(P, .5, 1.0, 9, -1) - room(P))

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = smax(smax(shirt_solid(P), .668 - z, .004), x - END - .10 * (z - 1.05) - .006 * (vnoise(P, 40, 5) - .5), .004)
        return hollow(P, smax(d, -hole(P), .003), END - .030 - x, .0110)

    def striped(c, seed, u, v):
        P = c.P
        s = step(-.12, .12, np.sin((v + .0045 * (vnoise(P, 14, 2) - .5)) * F(TAU / PER) + .5))       # 1: light
        a = coarse(c, seed, .08)
        a = a * (.93 + .14 * fbm(P, (60, 60, 14), 3, seed + 3))[:, None]
        return mix(a, a * hexc("#DDD3BB") * 1.16, s), s

    def shirt_paint(c):
        P = c.P
        u, v, _ = cut(P)
        col, s = striped(c, 71, u, v)
        col = mix(col, SM.paint(col, c, DK, THR), .6)
        col = stained(col, P, 73, .7, "#77623C") * (1 - .36 * sweat(P))[:, None]
        e = END + .10 * (P[:, 2] - 1.05) - X(P)
        col = mix(col, THR, stitches(np.where(X(P) > .4, e - .013, 9), arm_uv(P)[0] * .07, .0095, .0012) * .7)
        return tinted(T.grime(col, c, .05, hexc("#6A5037"), 20), 0, 1 - s, rough=.93)
    SM = top_seams(yoke=0)
    av.add(Part("shirt", shirt, ((-.62, -.25, .65), (.62, .36, 1.22)), shirt_paint, 3200, lambda P: coarse_h(P) + SM.detail(P), None, .0050, smooth=4, uv=1.05))
    band = sheet(lambda P: base.skin(P) - F(.0015), lambda P: np.maximum(np.abs(hole(P) - .010) - .0135, .95 - P[:, 2]), .0090, .0060, .005)

    def band_paint(c):
        P = c.P
        col = coarse(c, 72, .08)
        col = mix(col * .74, col * 1.05, rib(P, ang(P) * .11, .0070)) * hexc("#DDD3BB") * 1.14
        return dict(col=mix(col, DK, bell(hole(P), .0235, .0022) * .6), rough=.93, M=np.zeros((len(P), 3), F))
    av.add(Part("neckband", band, ((-.19, -.12, .98), (.19, .27, 1.24)), band_paint, 560, lambda P: .0013 * rib(P, ang(P) * .11, .0070), None, .0038, smooth=4, uv=1.1, hide=False))

    # the bib; his right corner (x < 0) has folded over along the line from C0 to C1
    C0, C1 = (-.022, 1.002), (-.117, .918)
    FL = [C1, C0, (.106, 1.002), (.114, .958), (.124, .895), (.152, .830), (.200, .790), (.260, .775), (.42, .770), (.42, .3), (-.42, .3), (-.42, .770), (-.260, .775), (-.200, .790), (-.152, .830), (-.124, .895)]
    BK = [(-.3, .872), (.050, .868), (.110, .830), (.180, .790), (.260, .775), (.42, .770), (.42, .3), (-.3, .3)]
    lay = lambda P: np.minimum(hang(P) + .002, base.torso(P) - F(.0125)) - F(.0030) * bell(P[:, 2], .60, .02)

    def reg(P):
        return np.where(P[:, 1] < .07, polygon(P[:, [0, 2]], FL), polygon(np.stack([X(P), P[:, 2]], 1), BK)).astype(F)
    MD = Mend(dict(at=(.128, .690), pts=[(-.062, -.058), (.056, -.064), (.064, .052), (-.056, .060)], kind="stripe", turn=88),
              dict(at=(-.168, .652), pts=[(-.046, -.040), (.044, -.046), (.050, .042), (-.042, .046)], kind="sack", turn=15, sew="run"),
              dict(at=(-.125, .688), on="B", pts=[(-.070, -.060), (.064, -.066), (.072, .056), (-.066, .062)], kind="tick", turn=5),
              dict(at=(.150, .735), on="B", pts=[(-.040, -.034), (.042, -.040), (.038, .038), (-.044, .034)], kind="suit", sew="run"), seed=41)

    def solid(P):
        d = lay(P) - .85 * trunk_folds(P, 1.15, .5, 17, 1, .0052) - room(P)
        return np.minimum(d, shirt_solid(P) - .0045 * step(.95, .85, P[:, 2]) - .0065)

    def bib(P):
        d = smax(solid(P) - MD.lift(P), reg(P), .006)
        d = smax(d, HEM + .0045 * (vnoise(P, 60, 8) - .5) - P[:, 2], .005)
        return hollow(P, d, P[:, 2] - HEM - .032, .0125)
    both = lambda P: np.minimum(shirt_solid(P), np.maximum(solid(P), reg(P)))
    seam = Seams(lambda P: (np.where(X(P) > .2, P[:, 1] - .070, 9).astype(F), P[:, 2]), line_x(0, lambda P: (P[:, 1] > .1)),
                 lambda P: (np.where((P[:, 1] < .07) & (P[:, 2] < .85) & (P[:, 2] > .70), P[:, 2] - .775, 9).astype(F), P[:, 0]), line_x(0, lambda P: (P[:, 1] < .0) & (P[:, 2] < .775)))
    RT = hexc("#C9A56C")                                                                            # its sewing thread

    def paint(c):
        P = c.P
        d = np.maximum(reg(P), HEM - P[:, 2])
        col = denim(c, 61, worn=.70 * bell(d, 0, .007) + .30 * bell(P[:, 2], .80, .07) * (P[:, 1] < 0))
        s, t_, _, _ = slubs(P, 61)
        col = mix(col, LT, np.maximum(s, t_) * .35)
        col = seam.paint(col, c, DK, RT)
        t = 0
        for o in (.0070, .0135):
            t = np.maximum(t, stitches(d + F(o), P[:, 0] + P[:, 2], .0110, .0013))
        col = stained(col, P, 63, .8, "#6B5A3A")
        col = mix(col, hexc("#3A3632"), step(.74, .84, vnoise(P, 15, 66)) * step(.4, .6, vnoise(P, 40, 67)) * .45)       # grease
        col, m = MD.paint(mix(col, RT, t * .85), c)
        return tinted(T.grime(col, c, .06 + .12 * step(.72, .57, P[:, 2]), hexc("#5F4A33"), 18), (1 - t * .85) * (1 - m), rough=.90)
    av.add(Part("bib", bib, ((-.36, -.27, .54), (.36, .36, 1.03)), paint, 2800, lambda P: coarse_h(P) + seam.detail(P) + MD.detail(P), None, .0050, smooth=4, uv=1.05))

    # straps: his left one goes over the shoulder and is tied in a knot; the right one hangs from where it is sewn on at the back
    PTH = [(.086, 14), (.092, 32), (.097, 60), (.095, 92), (.080, 120), (.046, 146), (.010, 168), (-.036, 190), (-.056, 200)]
    S0 = curve(np.array([T.ray(both, A(x, .085, .945), A(0, -math.cos(math.radians(a)), math.sin(math.radians(a))), 0, .42) for x, a in PTH], F), 5)
    bk = lambda x, z, l: (lambda p: p + grad(both, p[None], .02)[0] * F(l))(T.ray(both, A(x, .10, z), A(0, 1, 0), 0, .42))
    S1 = curve(np.array([bk(.072, .862, .002), bk(.072, .892, .010), bk(.073, .904, .019), bk(.074, .892, .027), bk(.077, .850, .020), bk(.084, .780, .014), bk(.092, .710, .012), bk(.094, .645, .013)], F), 5)

    def strap(C):
        mid, rad = (C.min(0) + C.max(0)) / 2, float(norm(C - (C.min(0) + C.max(0)) / 2).max()) + .05

        def f(P):
            return smax(np.abs(both(P) - F(.0060)) - F(.0045), T.tube3(P, C)[0] - F(.0190), .004)

        def g(c):
            d, al, _, _ = T.tube3(c.P, C)
            col = denim(c, 64, worn=.6 * bell(d, .019, .005))
            t = stitches(d - .0130, al, .0105, .0012)
            return tinted(T.grime(mix(col, RT, t * .85), c, .08, hexc("#5F4A33"), 22), 1 - t * .85, rough=.90)
        return nearby(f, mid, rad), g

    def loose_strap():
        """The hanging strap: a flat band along S1, its flat side to the back."""
        mid, rad = (S1.min(0) + S1.max(0)) / 2, float(norm(S1 - (S1.min(0) + S1.max(0)) / 2).max()) + .05

        def loc(P):
            best, al, sd, ou = np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros(len(P), F), np.zeros(len(P), F)
            run = 0.
            for p, e in zip(S1[:-1], S1[1:]):
                ba = e - p
                L = float(np.sqrt((ba ** 2).sum()))
                t = ba / F(L)
                h = np.clip((P - p) @ t, 0, L)
                off = P - p - h[:, None] * t
                r = A(1, 0, 0) - t * t[0]
                r = r / np.sqrt((r ** 2).sum())
                q = np.cross(t, r)
                a_, b_ = off @ r, off @ q
                d = np.maximum(np.abs(a_) - F(.0185), np.abs(b_) - F(.0040)) + np.abs(off @ t)
                m = d < best
                best[m], al[m], sd[m], ou[m] = d[m], (run + h)[m], a_[m], b_[m]
                run += L
            return best, al, sd, ou

        def g(c):
            _, al, sd, _ = loc(c.P)
            col = denim(c, 65, worn=.6 * bell(np.abs(sd), .0185, .005))
            t = stitches(np.abs(sd) - .0128, al, .0105, .0012)
            return tinted(T.grime(mix(col, RT, t * .85), c, .10, hexc("#5F4A33"), 22), 1 - t * .85, rough=.90)
        return nearby(lambda P: loc(P)[0], mid, rad), g

    def knotty(p, n, up, r, tail, seed):
        """A strap tied in a knot on itself, a short end under it."""
        B = basis(n, up)
        q0 = p + n * F(r * .62)

        def f(P):
            q = (P - q0) @ B
            d = ell(q, (0, 0, 0), (r * 1.10, r * .80, r * .92))
            w = np.abs(np.sin(np.arctan2(q[:, 2] + .35 * q[:, 0], q[:, 1] + r * .4) * 2.0 + q[:, 0] / F(r) * 1.1))
            d = d - F(r * .20) * (w ** .7 - .5)
            e = cone(q, (0, -r * .1, -r * .5), (r * .35, -r * .15, -r * .8 - tail), r * .42, r * .80)
            e = np.maximum(e, np.abs(q[:, 1] + r * .22) - F(.0052))
            return smin(d, smax(e, -(q[:, 2] + r * .8 + tail), .002), .004)

        def g(c):
            q = (c.P - q0) @ B
            col = denim(c, seed, worn=.5 * np.clip(c.edge, 0, 1))
            w = np.abs(np.sin(np.arctan2(q[:, 2] + .35 * q[:, 0], q[:, 1] + r * .4) * 2.0 + q[:, 0] / F(r) * 1.1))
            col = mix(col, DK * .7, step(.35, .05, w) * (q[:, 2] > -r * .8) * .7)
            return tinted(T.grime(col, c, .10, hexc("#5F4A33"), 30), 1, rough=.90)
        return nearby(f, q0 - B[:, 2] * F(tail * .5), r * 2 + tail), g
    p, n = front(both, .087, .966)
    kn = knotty(p, n, (.05, 0, 1), .0215, .040, 66)
    # the corner that folded over shows the pale wrong side, with its empty buttonhole
    d0 = A(C1[0] - C0[0], C1[1] - C0[1])
    d0 = d0 / np.sqrt((d0 ** 2).sum())
    cor = A(-.106, 1.002)
    w0 = cor - A(*C0)
    mir = A(*C0) + 2 * d0 * F(w0 @ d0) - w0
    TRI = [C0, C1, (float(mir[0]) - .006, float(mir[1]) - .004), (float(mir[0]) + .010, float(mir[1]) - .002)]
    tri = poly_xz_(TRI)
    droop = lambda P: solid(P) - F(.0050) * bell(np.hypot(P[:, 0] - mir[0], P[:, 2] - mir[1]), 0, .040)

    def tri_paint(c):
        P = c.P
        d = tri(P)
        col = mix(denim(c, 68, worn=.8 * bell(d, 0, .006)), LT, .38)
        for o in (.0070, .0135):
            col = mix(col, RT, stitches(d + F(o), P[:, 0] + P[:, 2], .0110, .0013) * .8)
        q = np.hypot((P[:, 0] - mir[0] - .010) * 1.0, (P[:, 2] - mir[1] - .020) * 2.4)
        col = mix(col, DK * .5, step(.0024, .0012, np.abs(q - .0065)) * .7)
        return tinted(T.grime(col, c, .08, hexc("#5F4A33"), 22), 1, rough=.90)
    PK = [(-.050, .872), (.074, .872), (.076, .796), (.060, .780), (-.036, .780), (-.052, .796)]
    rg = poly_xz_(PK)
    puffy = lambda P: solid(P) - F(.007) * bell(np.hypot(P[:, 0] - .012, P[:, 2] - .822), 0, .045)

    def pk_paint(c):
        P = c.P
        d = rg(P)
        col = swatch(P, "sack", P[:, 0] * .97 + .24 * P[:, 2], P[:, 2] * .97 - .24 * P[:, 0], 9)
        al = polyline(P[:, [0, 2]], PK, True)[1]
        col = mix(col, hexc("#5A3A2A"), stitches(np.where(P[:, 2] < .868, d + .0065, 9), al, .0145, .0018, .55) * .95)
        col = mix(col, col * 1.25, step(.860, .864, P[:, 2]) * .5)
        col = mix(col, SEAM_ * .7, bell(P[:, 2], .8585, .0018) * .6 + bell(d, .001, .0018) * .6)
        return dict(col=T.grime(col, c, .10, hexc("#4E3C28"), 24), rough=.95, M=np.zeros((len(P), 3), F))
    # a loop for tools on his left hip, a rag stuck in it
    HP = lambda z: T.ray(both, A(0, .055, z), A(1, 0, 0), .1, .5)
    LPp = [HP(.735) + A(.002, -.012, 0), HP(.700) + A(.016, -.014, 0), HP(.655) + A(.022, -.010, 0), HP(.640) + A(.018, .012, 0), HP(.665) + A(.020, .030, 0), HP(.705) + A(.014, .030, 0), HP(.738) + A(.002, .026, 0)]
    LC = curve(np.array(LPp, F), 5)

    def loop_(P):
        d, _, u, v = T.tube3(P, LC)
        return smax(d - F(.0085), np.abs(both(P) - np.interp(P[:, 2], [.63, .66, .70, .74], [.021, .023, .014, .004]).astype(F)) - F(.0042), .003)

    def loop_paint(c):
        d, al, _, _ = T.tube3(c.P, LC)
        col = denim(c, 69, worn=.5 * bell(d, .008, .003))
        return tinted(mix(col, RT, stitches(d - .0045, al, .0100, .0012) * .8), 1, rough=.9)
    q0, q1 = HP(.712) + A(.010, .004, .012), HP(.600) + A(.017, .010, .0)

    def rag(P):
        """A piece of striped cloth pulled through it."""
        q = (P - q0) @ basis((1, 0, 0))
        t = np.clip((q0[2] - P[:, 2]) / F(q0[2] - q1[2]), 0, 1)
        c0 = q0[None] + (q1 - q0)[None] * t[:, None]
        w = np.interp(t, [0, .12, .30, .42, .62, 1.0], [.018, .026, .015, .013, .024, .034]).astype(F)
        u = P[:, 1] - c0[:, 1]
        f_ = .0065 * np.sin(u * F(TAU / .021) + 3 * t + 1.0) * step(.0, .012, np.abs(t - .38) * .11)
        d = np.maximum(np.abs(u) - w, np.abs(P[:, 0] - c0[:, 0] - f_) - np.interp(t, [0, .3, .45, 1.0], [.0075, .0095, .0095, .0062]).astype(F))
        e = np.maximum(P[:, 2] - q0[2] - .008 * np.sin(u * 160), q1[2] + .010 * np.sin(u * 95 + 1) - P[:, 2])
        return smax(d, e, .004) * F(.8)

    def rag_paint(c):
        P = c.P
        col = swatch(P, "stripe", P[:, 1], P[:, 2] + .4 * P[:, 1], 12)
        col = mix(col, hexc("#3A332C"), step(.55, .8, fbm(P, 30, 3, 5)) * .55)
        return dict(col=T.grime(col, c, .12, hexc("#4E3C28"), 24), rough=.95, M=np.zeros((len(P), 3), F))
    T.many(av, "straps", [strap(S0), loose_strap(), kn, (sheet(droop, tri, .0060, .0040, .004), tri_paint), (sheet(puffy, rg, .0045, .0050, .004), pk_paint), (nearby(loop_, LC.mean(0), .09), loop_paint), (nearby(rag, (q0 + q1) / 2, .10), rag_paint)],
           ((-.14, -.26, .56), (.40, .37, 1.18)), 1650, None, .0033, cast=False, hide=False, uv=1.15)
    av.put_card(both, .018, .935, lift=.0140)
    return av


# ================================================================================================ trousers
RT_ = hexc("#C9A56C")                                                                               # the thread work clothes are sewn with
BZ_ = base.belt_z


def on_waist(P, lift):
    """(out of the belt's surface, up from its middle, metres round it)."""
    return base.under(P) + F(lift), P[:, 2] - F(BZ_), ang(P) * F(.262)


def rope_belt(av, col="#B2976A", seed=0, x0=.012, tris=1600, cloth_=None, r=.0074):
    """A rope for a belt, on a waistband of the trousers' own cloth with loops for it; tied in front, both ends hang. Keeps the kit's rule for belts: nothing over +.027."""
    band = sheet(base.under, lambda P: np.abs(P[:, 2] - BZ_) - .031, .0066, .0066, .005)
    z0 = lambda P: .0015 + .0040 * np.sin(ang(P) * 2 + 1.1 + seed)
    LIFT = .0150

    def rope_(P):
        o, z, al = on_waist(P, -LIFT)
        o, z = -o, z - z0(P)
        return np.hypot(o, z) - F(r) * (.86 + .17 * np.abs(np.sin(np.arctan2(z, o) + al * F(TAU / .021))))
    XS = (.108, .222)
    loops = sheet(lambda Q: base.under(Q) - F(.0075) * bell(Q[:, 2] - BZ_, 0, .017), lambda Q: np.maximum(np.minimum.reduce([np.abs(X(Q) - v) for v in XS] + [np.where(Q[:, 1] > .1, X(Q), 9)]) - .0085, np.abs(Q[:, 2] - BZ_) - .034), .0150, .0032, .003)

    def band_paint(c):
        P = c.P
        col = cloth_(c) if cloth_ else coarse(c, 71 + seed, .07)
        z = P[:, 2] - BZ_
        col = mix(col, RT_, stitches(np.abs(z) - .0245, ang(P) * .262, .0110, .0013) * .85)
        col = mix(col, DK, bell(rope_(P), 0, .006) * .55)
        return tinted(T.grime(col, c, .08, hexc("#5F4A33"), 22), 1, rough=.9)

    def loop_paint(c):
        P = c.P
        col = cloth_(c) if cloth_ else coarse(c, 72 + seed, .07)
        return tinted(mix(col, RT_, stitches(np.abs(np.abs(P[:, 2] - BZ_) - .0285), P[:, 0], .0060, .0012, .55) * .8), 1, rough=.9)

    def paint(c):
        P = c.P
        o, z, al = on_waist(P, -LIFT)
        s = np.abs(np.sin(np.arctan2(z - z0(P), -o) + al * F(TAU / .021)))
        k = mix(hexc(col) * .50, hexc(col) * 1.20, step(.10, .85, s)) * (.84 + .32 * vnoise(P, 420, seed))[:, None]
        return dict(col=T.grime(k, c, .10, hexc("#5A452E"), 40), rough=.93, M=np.zeros((len(P), 3), F))
    KC = "#D9C08F"                                                                                 # knot and ends lie in each other's shade: painted lighter
    p, n = front(base.under, x0, BZ_ + .003)
    B = basis(n)
    g = lambda q: (p + n * F(LIFT) + (B @ np.array(q, F).T).T).astype(F)
    it = [(band, band_paint), (loops, loop_paint), (rope_, paint)]
    KN = curve(g([(-.030, .000, -.001), (-.013, .0015, .004), (.004, .0045, .0095), (.0125, .0035, .001), (.004, .0010, -.0095), (-.0085, .0040, -.0060), (-.0095, .0058, .0040), (.002, .0062, .0010), (.014, .0020, -.0030), (.030, .000, .001)]), 5)
    kc = g([(0, .005, 0)])[0]
    it.append((nearby(lambda P: T.cord(P, KN, .0070, .021), kc, .045), rope_paint(KC, seed, .021, KN)))
    for i, (dx, L) in enumerate(((-.012, .078), (.013, .104))):                                       # the ends, coming apart into strands
        q = [g([(dx * .5, .006, -.006)])[0]] + [front(base.under, x0 + dx * (1 + .5 * t) + .004 * math.sin(5 * t + i), BZ_ - .010 - L * t)[0] + A(0, -.0145, 0) for t in (.25, .5, .75, 1.)]
        C = curve(np.array(q, F), 5)
        e, dn = C[-1], C[-1] - C[-3]
        dn = dn / np.sqrt((dn ** 2).sum())
        brush = lambda P, e=e, dn=dn: cone(P, e, e + dn * F(.020), .0058, .0105) + .0032 * np.abs(np.sin(np.arctan2(P[:, 1] - e[1], P[:, 0] - e[0]) * 4)) + .004 * (vnoise(P, (300, 300, 60), 4) - .5)
        tie = lambda P, e=e, dn=dn: cone(P, e - dn * F(.003), e + dn * F(.002), .0078, .0078)
        it.append((nearby(lambda P, C=C: T.cord(P, C, .0066, .021), C.mean(0), L * .5 + .03), rope_paint(KC, seed, .021, C)))
        it.append((nearby(lambda P, b_=brush, t_=tie: np.maximum(b_(P), (P - (e + dn * F(.019))) @ dn), e + dn * F(.01), .04), lambda c: dict(col=mix(hexc(KC) * .62, hexc(KC) * 1.20, step(.2, .8, vnoise(c.P, (420, 420, 60), 5))), rough=.95, M=np.zeros((len(c.P), 3), F))))
        it.append((nearby(tie, e, .02), lambda c: dict(col=hexc("#E4DAC2") * (.7 + .4 * np.abs(np.sin(c.P[:, 2] * 1500)))[:, None], rough=.9, M=np.zeros((len(c.P), 3), F))))
    T.many(av, "belt", it, ((-.34, -.25, .54), (.34, .35, .75)), tris, None, .0038, smooth=4, uv=1.05, hide=False)


def cloth_belt(av, kind="tick", seed=0, x0=-.030, tris=1200):
    """A strip torn off a sheet, wound round the waist and knotted. Same place and thickness as the kit's belt."""
    wr = lambda P: .0024 * np.sin((P[:, 2] - BZ_) * F(TAU / .021) + 5 * vnoise(P, (9, 9, 9), 3 + seed) + ang(P) * 2)
    rg = lambda P: np.abs(P[:, 2] - BZ_ - .003 * np.sin(ang(P) * 3 + seed)) - .029 - .004 * (vnoise(P, 30, 5 + seed) - .5)
    band = lambda P: smax(np.abs(base.under(P) - F(.0080) - wr(P)) - F(.0068), rg(P), .006)

    def paint(c):
        P = c.P
        z = P[:, 2] - BZ_
        col = swatch(P, kind, ang(P) * F(.262), z + .008 * vnoise(P, 14, 4), 21 + seed)
        col = mix(col, col * .55, step(.4, -.8, np.sin(z * F(TAU / .021) + 5 * vnoise(P, (9, 9, 9), 3 + seed) + ang(P) * 2)) * .8)
        col = mix(col, ECRU * 1.1, bell(rg(P), 0, .003) * step(.3, .6, vnoise(P, 90, 3)) * .7)
        return dict(col=T.grime(col, c, .12, hexc("#5F4A33"), 22), rough=.94, M=np.zeros((len(P), 3), F))
    p, n = front(base.under, x0, BZ_)
    B = basis(n)
    q_ = lambda P: (P - p - n * F(.0135)) @ B

    def knot(P):
        q = q_(P)
        d = ell(q, (0, 0, 0), (.0235, .0115, .0225))
        return d - .0045 * (np.abs(np.sin(np.arctan2(q[:, 2] + .5 * q[:, 0], q[:, 1] + .010) * 2 + q[:, 0] * 60)) - .5)
    ends = []
    for s, L, t0 in ((-1, .078, .3), (1, .100, -.25)):
        top, tip = np.array([x0 + .006 * s, BZ_ - .012]), np.array([x0 + s * .034, BZ_ - .012 - L])
        ax, ln = (tip - top) / L, float(np.hypot(*(tip - top)))
        ax = (tip - top) / ln

        def f(P, top=top, ax=ax, ln=ln, s=s):
            U = P[:, [0, 2]] - A(*top)
            t, w = U @ A(*ax), U @ A(-ax[1], ax[0])
            wd = .010 + .010 * np.clip(t / ln, 0, 1) + .0015 * np.sin(t * 160)
            rag = t - ln + .010 * np.abs(np.sin(w * 190 + s)) + .004 * vnoise(P, 160, 3)
            return smax(np.maximum(np.abs(base.under(P) - F(.0105 + .0030 * (s > 0)) - .0045 * np.sin(w * 210 + s)) - F(.0036), np.where(P[:, 1] < .03, np.abs(w) - wd, 9)), np.maximum(rag, -t), .003).astype(F)
        ends.append(nearby(f, np.array([(top[0] + tip[0]) / 2, front(base.under, float(top[0]), float(top[1]))[0][1], (top[1] + tip[1]) / 2]), .11))

    def tied(c):
        P = c.P
        q = q_(P)
        col = swatch(P, kind, P[:, 0] + .3 * P[:, 2], P[:, 2], 22 + seed)
        w = np.abs(np.sin(np.arctan2(q[:, 2] + .5 * q[:, 0], q[:, 1] + .010) * 2 + q[:, 0] * 60))
        col = mix(col, col * .5, step(.4, .05, w) * (norm(q) < .034) * .8)
        return dict(col=T.grime(col, c, .12, hexc("#5F4A33"), 22), rough=.94, M=np.zeros((len(P), 3), F))
    T.many(av, "belt", [(band, paint), (nearby(knot, p + n * F(.0135), .05), tied)] + [(e, tied) for e in ends], ((-.34, -.25, .54), (.34, .35, .75)), tris, None, .0038, smooth=4, uv=1.05, hide=False)


def work_denim(c, seed, worn):
    """Coarse denim: every thread shows, white where it is rubbed."""
    col = denim(c, seed, worn=worn)
    s, t, _, _ = slubs(c.P, seed)
    return mix(col, LT, np.maximum(s, t) * .40)


def pants_patcheddenim():
    """Work trousers of coarse denim: big patches on the knees and the seat, hems turned up by hand at different heights, a rope for a belt. A: denim."""
    av = Avatar("Pants_PatchedDenim", 2048)
    av.title, av.colours = "Yamalı İş Pantolonu", ("#5F7A92", "#5F7A92")
    ZC = lambda P: np.where(P[:, 0] < 0, F(.206), F(.194))
    YK = .612
    MD = Mend(dict(at=(0, 0), on=leg_frame(1, .10, .366), pts=[(-.056, -.066), (.052, -.072), (.060, .060), (-.050, .068)], kind="stripe", turn=4),
              dict(at=(0, 0), on=leg_frame(-1, .05, .360), pts=[(-.052, -.060), (.056, -.064), (.050, .066), (-.058, .060)], kind="sack", turn=12, sew="run"),
              dict(at=(0, 0), on=leg_frame(1, .75, .512), pts=[(-.034, -.030), (.032, -.034), (.036, .032), (-.030, .034)], kind="felt", sew="run"),
              dict(at=(-.098, .548), on="B", pts=[(-.062, -.050), (.058, -.058), (.064, .050), (-.056, .056)], kind="tick", turn=7), seed=51)

    def pants(P):
        d = legs_cloth(P, .185, .008, 1.15, 90, stack=1.05, boot=.0070) - MD.lift(P)
        zc = ZC(P)
        q = P - np.stack([0 * zc, 0 * zc, zc], 1)
        return hem_at(q, d, 0., F(.0785) + F(.0075) * bell(leg_uv(P)[0], 2.20, .80))                 # wider over the work boot's shaft
    SEAM = Seams(inout_seam(.240, .64), fly, path_xz([(.118, .642), (.140, .604), (.182, .586), (.232, .590)], -1, True), lambda P: (np.where((P[:, 1] > .08), P[:, 2] - YK - .16 * X(P), 9).astype(F), P[:, 0]))
    flyd = lambda P: polyline(np.stack([P[:, 0], P[:, 2]], 1), [(.034, .650), (.034, .585), (.022, .560), (.002, .548)])
    SC = [(-.196, .488), (-.168, .478), (-.150, .452), (-.122, .446)]

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, r = leg_uv(P)
        thigh = bell(a, 0, .75) * step(.22, .34, z) * step(.58, .47, z)
        h = z - ZC(P)
        on = step(.036, .032, np.abs(h)) * (z < .26)
        col = work_denim(c, 91, (.55 * thigh + .40 * bell(np.hypot(X(P) - .10, z - .56), 0, .07) * (P[:, 1] > .1)) * (1 - on))
        col = SEAM.paint(col, c, DK, RT_)
        f, al = flyd(P)
        t = np.zeros(len(P), F)
        for o in (0, .007):
            t = np.maximum(t, stitches(np.where(P[:, 1] < .02, f - o, 9), al, .0105, .0012))
        t = np.maximum(t, stitches(h - .019, a * .085, .0135, .0018, .5))
        col = mix(col, LT, on * (.40 + .3 * fbm(P, (200, 200, 60), 2, 5)))                          # the pale inside of the turned-up hem
        col = stained(col, P, 92, .9, "#6B5A3A")
        col = mix(col, hexc("#37332F"), step(.72, .84, vnoise(P, 13, 93)) * step(.4, .6, vnoise(P, 40, 94)) * .40 * (1 - on))      # grease
        ln, th, _ = scar(P, SC)
        col = mix(mix(col, DK * .7, ln * .8), RT_, t * .85)
        col, m = MD.paint(col, c)
        col = mix(col, hexc(TWINE), th * .95)
        col = T.grime(col, c, .05 + .26 * step(.30, .16, z), hexc("#6A5037"), 18)
        return tinted(col, (1 - t * .85) * (1 - np.maximum(m, th)), rough=.90)
    av.add(Part("pants", pants, ((-.32, -.21, .14), (.32, .33, .73)), paint, 4000, lambda P: coarse_h(P, 1.1) + SEAM.detail(P) + MD.detail(P) + scar(P, SC)[2], None, .0052, smooth=4, uv=.95))
    rope_belt(av, seed=1, cloth_=lambda c: work_denim(c, 96, .25 * bell(np.abs(c.P[:, 2] - BZ_), .031, .005)))
    return av


def pants_workpatched():
    """Baggy work trousers, pockets of sacking on the thighs, twine bound crosswise round the shins, a torn strip of sheet for a belt. A: cloth. B: the reinforced seat and knees."""
    av = Avatar("Pants_WorkPatched", 2048)
    av.title, av.colours = "Çuval Cepli Pantolon", ("#857B62", "#5D5747")
    HEM, Z0, Z1 = .183, .204, .318
    KNEE = [(-.054, -.044), (.052, -.046), (.058, .050), (.040, .064), (-.040, .064), (-.058, .050)]
    KN = lambda P: np.where(P[:, 1] < .075, polygon(np.stack([X(P) - .148, P[:, 2] - .388], 1), KNEE), 9).astype(F)
    bound = lambda P: step(Z1 + .018, Z1 - .004, P[:, 2])
    seat = lambda P: np.where(P[:, 1] > .10, polygon(np.stack([X(P), P[:, 2]], 1), [(-.1, .640), (.150, .640), (.206, .560), (.190, .470), (.110, .452), (.050, .500), (-.1, .520)]), 9).astype(F)

    def loose_(P, amp=1.15):
        z = P[:, 2]
        d = legs_cloth(P, HEM, .022, amp, 101, stack=0., cut=.02)
        return d - F(.0100) * bell(z, Z1 + .036, .026) - .0050 * T.fold(z - Z1 - .040 - .012 * np.cos(leg_uv(P)[0] - .5 * np.sign(P[:, 0])), .012)

    def solid(P):
        z = P[:, 2]
        a, _ = leg_uv(P)
        shin = base.legs(P) - F(.0085) - .0030 * np.sin(a * 7 + 5 * vnoise(P, (12, 12, 7), 3)) * step(Z0 - .01, Z0 + .02, z) - F(.0060) * step(Z0 - .004, Z0 - .016, z)
        d = mix(loose_(P), shin, bound(P))
        return smax(d, HEM - .003 * np.sin(a * 9) - z, .005)

    def lines(P):
        """(distance across the nearest turn of twine, metres along it) on the shin."""
        a, r = leg_uv(P)
        z, p = P[:, 2], F((Z1 - Z0) / 2.5)
        w1 = (z - Z0 - p * a / F(TAU) + p * .5) % p - p * .5
        w2 = (z - Z0 + p * a / F(TAU) + p * .5) % p - p * .5
        in_ = (z > Z0 - .001) & (z < Z1 + .001)
        rings = np.minimum.reduce([np.abs(z - v - .0015 * np.sin(a * 2 + i)) for i, v in enumerate((Z0 - .003, Z0 + .005, Z1 - .004, Z1 + .004))])
        o = np.where(in_, np.minimum(np.abs(w1), np.abs(w2)) * .96, 9)
        return np.minimum(o, rings).astype(F), (a * F(.072)).astype(F)

    def pants(P):
        w, _ = lines(P)
        return solid(P) + F(.0032) * bell(w, 0, .0060) - .0036 * step(.0015, -.0015, np.minimum(KN(P), seat(P)))

    def twine(P):
        w, al = lines(P)
        return np.hypot(w, solid(P) - F(.0012)) - F(.0038) * (.88 + .14 * np.abs(np.sin(al * F(TAU / .009) + w * 500)))
    SEAM = Seams(inout_seam(.34, .64), fly, path_xz([(.118, .640), (.205, .560)], -1, True), lambda P: (np.where(P[:, 1] > .08, P[:, 2] - .612, 9).astype(F), P[:, 0]))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        col = coarse(c, 102, .09, 1.0, 1.1, spots=.8)
        col = SEAM.paint(col, c, DK, RT_)
        k = np.minimum(KN(P), seat(P))
        on = step(.0012, -.0012, k)
        kc = coarse(c, 104, .10, .98) * (.92 + .14 * np.abs(np.sin((P[:, 0] + P[:, 2]) * F(math.pi / .016))))[:, None]
        col = mix(mix(col, DK, bell(k, .001, .0024) * .75), kc, on)
        col = mix(col, LT, bell(np.hypot(X(P) - .148, z - .388), 0, .045) * (P[:, 1] < .06) * .45)
        al = P[:, 0] + z
        for o in (.0070, .0135):
            col = mix(col, RT_, stitches(k + F(o), al, .0125, .0015, .5) * .85)
        w, _ = lines(P)
        col = mix(col, DK * .8, bell(w, 0, .0075) * .50 * bound(P))
        col = stained(col, P, 103, .9, "#5F4E33")
        return tinted(T.grime(col, c, .06 + .30 * step(.32, .17, z), hexc("#6A5037"), 18), 1 - on, on, rough=.92)
    av.add(Part("pants", pants, ((-.32, -.21, .14), (.32, .33, .73)), paint, 3500, lambda P: coarse_h(P, 1.1) + SEAM.detail(P) - .0012 * bell(np.minimum(KN(P), seat(P)), -.007, .003), None, .0050, smooth=4, uv=.95))
    HC = hexc("#C6AE7F")

    def twine_paint(c):
        w, al = lines(c.P)
        s = np.abs(np.sin(al * F(TAU / .009) + w * 500))
        return dict(col=T.grime(mix(HC * .55, HC * 1.12, step(.1, .8, s)), c, .12, hexc("#5A452E"), 40), rough=.93, M=np.zeros((len(c.P), 3), F))
    ends = []
    for s in (1, -1):                                                                                # a bow's two short ends at the outside
        p0 = T.ray(solid, A(s * .146, .088, Z1), A(s * .80, -.60, 0), 0, .2)
        for dy, L in ((-.012, .030), (.010, .042)):
            C = curve(np.array([p0, p0 + A(s * .008, dy * .5, .002), p0 + A(s * .010, dy, -L * .5), p0 + A(s * .008, dy * 1.4, -L)], F), 4)
            ends.append((nearby(lambda P, C=C: T.cord(P, C, .0034, .009), C.mean(0), .05), rope_paint("#C6AE7F", 2, .009, C)))
        ends.append((nearby(lambda P, p0=p0, s=s: sphere(P, p0 + A(s * .003, -.002, 0), .0072), p0, .03), rope_paint("#C6AE7F", 2, .009)))
    T.many(av, "twine", [(twine, twine_paint)] + ends, ((-.26, -.02, .185), (.26, .20, .335)), 1150, None, .0030, cast=False, hide=False, uv=1.0)
    side = lambda pts: (lambda P: np.maximum(polygon(np.stack([P[:, 1], P[:, 2]], 1), pts), .165 - X(P)))
    BAG = [(-.002, .520), (.148, .514), (.152, .408), (.136, .388), (.012, .392), (-.004, .412)]
    bag_ = side(BAG)
    lay = lambda P: legs_cloth(P, HEM, .022, .6, 101, cut=.02)
    mouth = lambda P: step(.50, .525, P[:, 2]) * bell(P[:, 1] - .073, 0, .05)
    blown = lambda P: lay(P) - F(.0120) * step(.004, -.018, bag_(P)) - F(.0080) * bell(np.hypot(P[:, 1] - .073, P[:, 2] - .435), 0, .045) - F(.006) * mouth(P)
    bag = lambda P: smax(np.maximum(blown(P), -(lay(P) + F(.006))), bag_(P) + .003 * (vnoise(P, 40, 9) - .5), .006)

    def bag_paint(c):
        P = c.P
        d = bag_(P)
        s = np.where(P[:, 0] > 0, 1, -1)
        col = np.where((P[:, 0] > 0)[:, None], swatch(P, "sack", P[:, 1] * .98 + .2 * P[:, 2], P[:, 2] * .98 - .2 * P[:, 1], 31), swatch(P, "stripe", P[:, 1], P[:, 2] * .97 + .22 * P[:, 1], 32))
        al = polyline(np.stack([P[:, 1], P[:, 2]], 1), BAG, True)[1]
        top = P[:, 2] > .512 - .04 * P[:, 1] - .008
        col = mix(col, SEAM_ * .7, bell(d, .001, .0024) * .6)
        col = mix(col, np.where((s > 0)[:, None], hexc("#4E3426"), hexc(TWINE)), stitches(np.where(top, 9, d + .0075), al, .0155, .0020, .52) * .95)
        col = mix(col, col * 1.22, step(.503, .507, P[:, 2] + .04 * P[:, 1]) * .5)
        col = mix(col, SEAM_ * .6, bell(P[:, 2] + .04 * P[:, 1], .5035, .0020) * .6)
        return dict(col=T.grime(mix(col, col * 1.2, np.clip(c.edge, 0, 1) * .5), c, .12, hexc("#4E3C28"), 22), rough=.95, M=np.zeros((len(P), 3), F))
    T.many(av, "bags", [(bag, bag_paint)], ((-.30, -.05, .36), (.30, .20, .55)), 700, None, .0038, cast=False, uv=1.05)
    cloth_belt(av, "tick", 2)
    return av


def pants_greysweat():
    """Grey sweatpants of the prison store, the number on the thigh, one leg pushed up over the calf, the cord coming apart. A: cloth. B: cord and cuffs."""
    av = Avatar("Pants_GreySweat", 2048)
    av.title, av.colours = "Mahkûm Eşofmanı", ("#96958E", "#62656A")
    HEM, CF, UP = .186, .030, .318                                                                  # UP: where his right leg ends
    MD = Mend(dict(at=(0, 0), on=leg_frame(1, -.05, .362), pts=[(-.050, -.052), (.046, -.056), (.054, .048), (-.046, .054)], kind="felt", turn=6),
              dict(at=(.110, .540), on="B", pts=[(-.050, -.040), (.046, -.046), (.052, .040), (-.044, .046)], kind="stripe", turn=95, sew="run"), seed=61)
    rt = lambda P: P[:, 0] < 0

    def pants(P):
        z = P[:, 2]
        a, _ = leg_uv(P)
        d = legs_cloth(P, HEM, .015, 1.25, 111, stack=1.3) - F(.0080) * bell(z, .350, .042) * step(.06, -.02, P[:, 1])
        d = in_boot(P, d - F(.0100) * bell(z, HEM + CF + .020, .020))
        cuff_ = smax(base.legs(P) - F(.0060) - F(.0150) * bell(a, 2.12, .75), HEM - z, .004)
        d1 = mix(d, cuff_, step(HEM + CF + .004, HEM + CF - .004, z)) - MD.lift(P)
        e = legs_cloth(P, .10, .013, .8, 112, stack=0., knee=.46)                                    # pushed up: rings of cloth over the calf
        for i, (z0, t, ph, w, h) in enumerate(((UP + .036, .014, .5, .0120, .0100), (UP + .062, -.018, 1.9, .0125, .0110), (UP + .090, .016, 3.3, .0125, .0090), (UP + .118, -.012, .8, .0130, .0060))):
            e = e - F(h) * T.fold(z - z0 - F(t) * np.cos(a - ph) - .012 * (vnoise(P, 11, 40 + i) - .5), w)
        c2 = smax(base.legs(P) - F(.0085), UP - z - .008 * np.cos(a), .004)
        e = mix(e, c2, step(UP + CF + .006 + .008 * np.cos(a) * -1, UP + CF - .006 - .008 * np.cos(a), z))
        e = hollow(P, e, z - UP - .030, .0062)
        return np.where(rt(P) & (z < .52), mix(e, d1, step(.46, .52, z)), d1).astype(F)
    zr = lambda P: np.where(rt(P), P[:, 2] - UP + .008 * np.cos(leg_uv(P)[0]), P[:, 2] - HEM).astype(F)      # height over the end of each leg
    SEAM = Seams(fly, inout_seam(.33, .64), lambda P: (np.where(P[:, 2] < .42, zr(P) - CF, 9).astype(F), leg_uv(P)[0] * .07))
    DU = lambda P: np.stack([P[:, 0] + .150, P[:, 2] - .505], 1)
    dn = lambda P: (lambda w, h: (w * ((P[:, 1] < .05) & rt(P)), h))(*darn(P, DU(P), .024, .022, 6))
    TH = leg_frame(1, .12, .500, .098)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, _ = leg_uv(P)
        col = coarse(c, 112, .06, 1.0, .7)
        col = mix(col, LT, step(.78, .92, vnoise(P, 190, 7)) * step(.42, .7, fbm(P, 9, 2, 8)) * .40)
        col = SEAM.paint(col, c, DK, THR * .95)
        r = step(CF + .001, CF - .001, zr(P)) * (z < .42)
        col = mix(col, col * (.70 + .38 * rib(P, a * .062, .0088))[:, None], r)
        col = mix(col, LT, bell(np.hypot(X(P) - .148, z - .355), 0, .040) * (P[:, 1] < .05) * .35)
        col = stained(col, P, 113, .9, "#77623C")
        U, m = TH(P)
        ink = np.zeros(len(P), F)
        j = np.where(m & (np.abs(U).max(1) < .11))[0]
        if len(j):
            ink[j] = printed(P[j], stencil(U[j], "48", .066), 17, .7)
        col = mix(col, INK_, ink * .92)
        w, h = dn(P)
        col = mix(col, DK * .55, step(1.25, .95, np.hypot(DU(P)[:, 0] / .024, DU(P)[:, 1] / .022)) * (w >= 0) * (P[:, 1] < .05) * rt(P) * .7)
        col = mix(col, hexc("#4E6476") * (.55 + .75 * h)[:, None], w)
        col, on = MD.paint(col, c)
        k = 1 - np.maximum.reduce([on, w, ink * .9])
        return tinted(T.grime(col, c, .05 + .16 * step(.30, .16, z), hexc("#6A5037"), 18), (1 - r) * k, r * k, rough=.95)

    def det(P):
        w, h = dn(P)
        return .7 * coarse_h(P) + .0012 * (fbm(P, 70, 3, 5) - .5) + .8 * SEAM.detail(P) + MD.detail(P) + .0018 * w * h + .0018 * rib(P, leg_uv(P)[0] * .062, .0088) * step(CF + .001, CF - .001, zr(P)) * (P[:, 2] < .42)
    av.add(Part("pants", pants, ((-.32, -.21, .14), (.32, .33, .73)), paint, 4300, det, None, .0052, smooth=4, uv=.95))
    bare_leg(av, lambda P: P[:, 0] < 0, .36, 420, 5)
    elastic(av, seed=5)
    return av


def bare_leg(av, side=None, top=.50, tris=900, seed=3, plaster=False):
    """What shows of the leg under short trousers: knee, calf, hair, scrapes. side(P) -> bool: only there."""
    def leg(P):
        q, z = mx(P), P[:, 2]
        d = base.legs(P) + F(.0120) * step(.50, .42, z)
        d = smin(d, ell(q, (.152, .112, .292), (.046, .042, .076)), .030)                           # calf
        d = smin(d, ell(q, (.143, .030, .378), (.034, .024, .034)), .024)                           # kneecap
        d = d + .0055 * bell(z, .205, .030) + .0024 * bell(np.hypot(q[:, 0] - .143, z - .340), 0, .016) * (P[:, 1] < .04)
        d = smax(smax(d, .105 - z, .004), z - top, .004)
        return d if side is None else np.where(side(P), d, 9).astype(F)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, r = leg_uv(P)
        kn = np.hypot(X(P) - .143, z - .378)
        col = T.skin(c, SK, 3, bell(kn, 0, .030) * (P[:, 1] < .06) * .26, hexc("#C0523A"))
        sc = step(.62, .80, vnoise(P @ rotm(0, 25, 0), (240, 240, 40), 7)) * bell(np.hypot(P[:, 0] + .150, z - .366), 0, .022) * (P[:, 1] < .05)      # grazed right knee
        col = mix(col, hexc("#8E3A2C"), sc * .75)
        hr = P54.hairs(-z + .5 + 2 * (P[:, 0] > 0), a * F(.060), 7, (.0078, .0034), .0125, .00036) * step(.375, .33, z) * (.5 + .5 * step(.3, .6, vnoise(P, 40, 31)))
        col = mix(col, hexc("#3A2A20"), hr * .60)
        if plaster:
            q = np.abs(np.stack([P[:, 0] - .146, z - .372], 1) @ np.array([[.80, -.60], [.60, .80]], F))
            pl = np.where(P[:, 1] < .06, np.maximum(q[:, 0] - .026, q[:, 1] - .0095), 9).astype(F)
            on = step(.0006, -.0006, pl)
            pc = mix(hexc("#D0A07A"), hexc("#E6C09A"), fbm(P, 60, 2, 3)) * (1 - .14 * step(.0095, .0085, q[:, 0]))[:, None]
            col = mix(mix(col, SK * .5, bell(pl, .001, .0016) * .5), pc, on)
            c.skin = c.skin * (1 - on)
        return dict(col=T.grime(col, c, np.clip(.08 + .22 * step(.30, .14, z), 0, 1), hexc("#6A5037"), 26), rough=.56, M=np.zeros((len(P), 3), F))
    av.add(Part("shins", leg, ((-.24, -.03, .10), (.24, .19, top + .01)), paint, tris, lambda P: .0007 * (fbm(P, 60, 3, 4) - .5), None, .0046, smooth=4, uv=1.0, hide=False))


def pants_cutoff():
    """Work suit trousers cut off over the knee with something blunt, the hem coming apart; bare, grazed knees. A: cloth. B: the patch at the back."""
    av = Avatar("Pants_CutOff", 2048)
    av.title, av.colours = "Kesik Tulum Pantolon", ("#BF6426", "#7A6248")
    HEM = lambda P: np.where(P[:, 0] < 0, F(.428), F(.412))
    MD = Mend(dict(at=(0, 0), on=leg_frame(1, .30, .516), pts=[(-.046, -.040), (.044, -.046), (.050, .040), (-.042, .046)], kind="stripe", turn=90), seed=71)
    seat = lambda P: np.where(P[:, 1] > .10, polygon(np.stack([X(P), P[:, 2]], 1), [(-.1, .632), (.140, .632), (.196, .572), (.184, .496), (.100, .478), (.046, .512), (-.1, .524)]), 9).astype(F)
    slit = lambda P: np.clip(.050 - 4.0 * np.abs(P[:, 1] - .066), 0, 1) * (X(P) > .19) * (P[:, 0] > 0)      # the side seam has given way

    def edge(P):
        """Height over the ragged edge."""
        a, _ = leg_uv(P)
        s = np.sign(P[:, 0])
        jag = .014 * (vnoise(np.stack([a * .10 + s, 0 * a, 0 * a], 1), 34, 5) - .5) + .012 * step(.60, .85, vnoise(np.stack([a * .10 + s, 0 * a, 0 * a], 1), 90, 6)) + .005 * (vnoise(P, 200, 7) - .5)
        return (P[:, 2] - HEM(P) - .010 * np.cos(a) - jag - slit(P)).astype(F)

    def solid(P):
        z = P[:, 2]
        a, _ = leg_uv(P)
        d = legs_cloth(P, .10, .024, .7, 121, knee=.50, stack=0.)
        return d - F(.0050) * step(.52, .43, z) * np.sin(a * 5 + 4 * vnoise(P, 12, 3) + np.sign(P[:, 0]))

    def shorts(P):
        e = edge(P)
        d = smax(solid(P) - MD.lift(P) - .0034 * step(.0015, -.0015, seat(P)), -e, .003)
        return hollow(P, d, e - .070, .0070)
    SEAM = Seams(fly, path_xz([(.118, .640), (.205, .560)], -1, True), inout_seam(.43, .64))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, _ = leg_uv(P)
        col, d = wool(c, 2, .13)
        s, t_, _, _ = slubs(P, 122)
        col = mix(col, LT, np.maximum(s, t_) * .35)
        col = SEAM.paint(col, c, DK, THR)
        k = seat(P)
        on = step(.0012, -.0012, k)
        col = mix(mix(col, DK, bell(k, .001, .0024) * .75), coarse(c, 124, .10), on)
        for o in (.0070, .0135):
            col = mix(col, THR, stitches(k + F(o), P[:, 0] + z, .0125, .0015, .5) * .85)
        e = edge(P)
        fr = step(.020, .0, e)
        col = mix(col, LT, fr * (.35 + .65 * step(.35, .65, vnoise(P, (150, 150, 30), 4))) * .85)
        col = mix(col, DK * .8, bell(e, .024, .003) * step(.4, .7, vnoise(P, 30, 5)) * .3)
        col = stained(col, P, 123, .8, "#6B4A2A")
        col, m = MD.paint(col, c)
        return tinted(T.grime(col, c, .08, hexc("#6A5037"), 18), (1 - on) * (1 - m) * (1 - .35 * fr), on * (1 - m), rough=.92)
    av.add(Part("shorts", shorts, ((-.33, -.21, .38), (.33, .33, .73)), paint, 2900, lambda P: coarse_h(P, 1.1) + SEAM.detail(P) + MD.detail(P) - .0012 * bell(seat(P), -.007, .003), None, .0050, smooth=4, uv=.95))

    def ring(s):
        def g(t):
            a_ = TAU * t
            p = A(s * (.142 + .001), .066, .430)
            o = A(s * math.sin(a_), -math.cos(a_), 0)
            z_ = float(HEM(A(s, 0, 0)[None])[0]) + .010 * math.cos(a_) + .004
            q = T.ray(solid, A(p[0], p[1], z_), o, 0, .2)
            return q - o * F(.004), (o[0] * .5, o[1] * .5, -.75)
        return g
    T.many(av, "threads", [loose(ring(1), 26, 11, (.012, .040), .0015), loose(ring(-1), 24, 12, (.012, .040), .0015)], ((-.29, -.10, .35), (.29, .22, .47)), 560, None, .0026, cast=False, hide=False)
    bare_leg(av, None, .50, 950, 3, True)
    add_belt(av, leather_c=(hexc("#33261F"), hexc("#86694F")), seed=15)
    return av


# ================================================================================================ shoes
foot_ = lambda P: mx(P) - FC
left_ = lambda P: P[:, 0] > 0


def shoes_canvas():
    """Canvas shoes whose laces were taken away: empty eyelets, the tongue hanging out, a toe through the left one, twine round the right one because its sole comes off. A: canvas. B: socks."""
    av = Avatar("Shoes_Canvas", 1024)
    av.title, av.colours = "Bağcıksız Bez Ayakkabı", ("#8E8A76", "#7C4A40")
    rim = lambda q: q[:, 2] - .116 - .30 * np.clip(.050 - q[:, 1], 0, .055) * step(.052, .030, np.abs(q[:, 0])) - .16 * np.clip(q[:, 1] - .05, 0, .10)
    HOLE = A(.012, -.112)

    def shape(q):
        return upper(q, FW * .97, FL_, .054, .16, .069)

    def throat(q):
        """< 0 in the gap between the two rows of eyelets."""
        return smax(np.abs(q[:, 0]) - .0215 - .13 * np.clip(q[:, 1] + .070, 0, .1), -(q[:, 1] + .068) - 5 * q[:, 0] ** 2, .012)
    toe_hole = lambda P, q: np.where(left_(P) & (q[:, 2] > .035), np.hypot((q[:, 0] - HOLE[0]) / 1.25, q[:, 1] - HOLE[1]) - .0165 - .004 * (vnoise(P, 90, 5) - .5), 9).astype(F)

    def up(P):
        q = foot_(P)
        d = shape(q) - .0022 * (fbm(P, 22, 3, 7) - .5)
        d = d + .0052 * step(.0020, -.0020, throat(q)) - .0016 * bell(throat(q), .0040, .0030)
        d = d + .0030 * T.fold(q[:, 1] + .052 + .10 * q[:, 0] + .012 * (vnoise(P, 24, 3) - .5), .0055) * step(.060, .070, q[:, 2])      # it breaks where the foot bends
        h = toe_hole(P, q)
        d = d + .0095 * step(.0015, -.0015, h) - .0020 * bell(h, .0030, .0030)
        d = smax(d, rim(q), .004)
        d = smax(d, -np.maximum(ankle(P, .0040, .3), .088 - q[:, 2]), .003)
        cap = np.maximum(q[:, 1] + .104 + 2.0 * q[:, 0] ** 2 + .9 * (q[:, 2] - .050), q[:, 2] - .066)      # rubber toe
        return smin(d, smax(d - .0036, cap, .004), .002)

    def tongue(P):
        q = foot_(P)
        sg = np.where(left_(P), 1, -1)
        t, _ = polyline(q[:, 1:3], [(-.030, .098), (-.012, .118), (-.010, .140), (-.026, .160), (-.050, .164)])
        u = q[:, 0] - .004 * sg - .06 * np.clip(q[:, 2] - .12, 0, .1) * sg
        return smax(t - .0052 - .0018 * np.cos(u * 90), np.abs(u) - .0300 + .10 * np.clip(.150 - q[:, 2], 0, .05), .006)
    big_toe = lambda P: np.where(left_(P), ell(foot_(P), (.013, -.109, .0800), (.0190, .0215, .0215)), 9).astype(F)

    def sole(P):
        q = foot_(P)
        o = foot_out(q, FW - .002)
        d = smax(o, np.abs(q[:, 2] - .0195) - .0195, .007)
        d = np.minimum(d, smax(o - .0030, np.abs(q[:, 2] - .036) - .0042, .003))
        gr = np.abs(((q[:, 1] + .5 * np.abs(q[:, 0])) / .020) % 1 - .5) * .020 - .003
        d = np.maximum(d, -np.maximum(gr, q[:, 2] - .0045))
        return d
    TW = (-.076, -.0665, -.0575)

    def twine(P):
        q = foot_(P)
        s = np.minimum(shape(q) - .0030, foot_out(q, FW + .0015) + 9 * (q[:, 2] > .046))
        w = np.min([np.abs(q[:, 1] - y - .10 * q[:, 0] - .004 * np.sin(q[:, 2] * 60 + i)) for i, y in enumerate(TW)], 0)
        d = np.hypot(w, s - F(.0010)) - F(.0036) * (.88 + .14 * np.abs(np.sin((q[:, 0] + q[:, 2]) * F(TAU / .009) + w * 500)))
        return np.where(left_(P), 9, np.maximum(d, .0025 - P[:, 2])).astype(F)
    seam = lambda q: polyline(np.stack([q[:, 1], q[:, 2]], 1), [(-.052, .128), (-.056, .100), (-.036, .074), (-.004, .042)])
    he = lambda q: polyline(np.stack([q[:, 1], q[:, 2]], 1), [(.100, .160), (.090, .105), (.098, .070), (.116, .040)])

    def eyes_(q):
        """Distance from the nearest eyelet, in rows along the throat."""
        s = .72 * q[:, 1] + .69 * q[:, 2]
        on = (s > .016) & (s < .092) & (q[:, 2] > .070)
        return np.where(on, np.hypot(((s / .0185) % 1 - .5) * .0185, throat(q) - .0095), 9).astype(F)

    def up_paint(c):
        P = c.P
        q = foot_(P)
        z = q[:, 2]
        col = coarse(c, 131, .10, 1.0, 1.2)
        wv = vnoise(P, (420, 420, 420), 3) - .5
        col = col * (1 + .20 * wv)[:, None]
        out = np.abs(q[:, 0]) > .036
        for f in (seam, he):
            sd, sa = f(q)
            sd = np.where(out, sd, 9)
            col = mix(col, DK, bell(sd, 0, .0016) * .6)
            col = mix(col, THR, np.maximum(stitches(sd - .0050, sa, .0085, .0012), stitches(sd - .0098, sa, .0085, .0012)) * .85)
        th = throat(q)
        col = mix(col, THR, stitches(th - .0045, q[:, 1] + z, .0085, .0012) * (z > .07) * .85)
        col = mix(col, DK * .55, bell(th, -.0005, .0024) * (z > .06) * .8)
        e = eyes_(q)
        ring = step(.0052, .0044, e) * step(.0020, .0028, e)
        col = mix(col, hexc("#1E1C1A"), step(.0026, .0018, e))
        col = mix(col, hexc("#8E8A7C"), ring)
        r = rim(q)
        col = mix(col, LT, bell(r, -.002, .003) * step(.3, .6, vnoise(P, 90, 6)) * .7)
        col = mix(col, THR, stitches(r + .0085, np.arctan2(q[:, 0], q[:, 1] - .07) * .06, .0085, .0012) * .7)
        h = toe_hole(P, q)
        fr = bell(h, .002, .0045) * step(.25, .6, vnoise(P, (160, 160, 160), 8))
        col = mix(col, LT * 1.02, fr * .9)
        inn = step(.0010, -.0010, h)
        col = mix(col, DK * .30, inn)
        cap = np.maximum(q[:, 1] + .104 + 2.0 * q[:, 0] ** 2 + .9 * (z - .050), z - .066)
        rub = step(.0010, -.0010, cap)
        rc = mix(hexc("#BDB5A2"), hexc("#E2DCCB"), fbm(P, 50, 3, 3))
        rc = mix(rc, hexc("#8E8470"), step(.52, .75, vnoise(P, (60, 60, 160), 8)) * .5)
        rc = mix(rc, hexc("#6E6552"), bell(cap, -.0050, .0014) * .6)
        cr = step(.86, .97, ridged(P, (40, 40, 90), 9)) * bell(q[:, 1], -.13, .03)                  # the rubber cracks
        rc = mix(rc, hexc("#4E4638"), cr * .6)
        col = mix(col, rc, rub)
        w = np.maximum.reduce([rub, ring, inn])
        return tinted(mud(col, c, 1.1), 1 - w, rough=mix(F(.94), F(.62), rub), metal=.6 * ring)

    def tongue_paint(c):
        q = foot_(c.P)
        col = coarse(c, 134, .10, .94, 1.0)
        e = np.abs(q[:, 0]) - .026
        col = mix(col, THR, stitches(e + .003, q[:, 2] + q[:, 1], .0085, .0012) * .8)
        return tinted(mud(col, c, .4), 1, rough=.94)

    def sole_paint(c):
        P = c.P
        q = foot_(P)
        z = q[:, 2]
        col = mix(hexc("#B7AF9C"), hexc("#DDD6C4"), fbm(P, 40, 3, 3))
        col = mix(col, hexc("#7F7460"), step(.50, .78, vnoise(P, (60, 60, 200), 5)) * .55)
        col = mix(col, hexc("#6E6552"), bell(z, .0315, .0014) * .8)
        gap = np.where(left_(P), 9, np.hypot(np.minimum(q[:, 1] + .120, 0) * .4, z - .0385))
        col = mix(col, hexc("#2B251F"), bell(gap, 0, .0030) * (q[:, 1] < -.03) * .9)               # here the right sole has come loose
        return dict(col=mud(col, c, 1.3, .045), rough=.72, M=np.zeros((len(P), 3), F))
    HC = hexc("#C6AE7F")

    def twine_paint(c):
        q = foot_(c.P)
        s = np.abs(np.sin((q[:, 0] + q[:, 2]) * F(TAU / .009)))
        return dict(col=mud(mix(HC * .55, HC * 1.12, step(.1, .8, s)), c, .9), rough=.93, M=np.zeros((len(c.P), 3), F))
    kn = lambda P: np.where(left_(P), 9, sphere(foot_(P), (.012, -.066, .092), .0078)).astype(F)

    def sock_p(c):
        r = sock_paint(1, 133, 1.0)(c)
        r["col"] = mud(r["col"], c, .3)
        return r

    def toe_p(c):
        P = c.P
        q = foot_(P)
        col = coarse(c, 136, .08) * (.74 + .32 * T.yarn(P, q[:, 0], q[:, 1], F(.0068)))[:, None]
        return tinted(col, 0, 1, rough=.95)

    def det(P):
        q = foot_(P)
        out = np.abs(q[:, 0]) > .036
        h = .6 * coarse_h(P, 1.2)
        for f in (seam, he):
            h = h - .0010 * bell(np.where(out, f(q)[0], 9), 0, .0016) * (q[:, 2] > .045)
        return h + .0010 * bell(eyes_(q), .0040, .0012)
    shoe_part(av, [(up, up_paint), (sole, sole_paint), (tongue, tongue_paint), (lambda P: ankle(P, -.0010), sock_p), (big_toe, toe_p), (twine, twine_paint), (kn, twine_paint)], 2600, det=det, vox=.0040)
    return av


def shoes_clogs():
    """Clogs cut out of a beam, a broad strap of old leather nailed on, thick socks darned at toe and heel. A: socks. B: the wool they are darned with."""
    av = Avatar("Shoes_Clogs", 1024)
    av.title, av.colours = "Takunya", ("#8B8A84", "#7C3B33")
    TOP = lambda P: np.where(left_(P), F(.198), F(.188))                                             # stays inside the legs of every pair of trousers

    def foot(q):
        d = ell(q, (0, -.064, .092), (.0800, .0960, .0465))
        d = smin(d, cone(q, (0, -.050, .096), (-.004, FL_ * .52, .102), .052, .058), .05)
        return smin(d, smax(foot_out(q, FW - .017, FL_ - .012), np.abs(q[:, 2] - .068) - .022, .016), .022)      # its flat underside fills the bed

    def sock(P):
        q = foot_(P)
        d = smin(foot(q), cone(q, (-.010, FL_ * .47, .098), (-.020, FL_ * .46, .165), .0585, .0595), .03)
        d = smin(d, base.legs(P) - F(.0022) - .0022 * step(.020, .012, TOP(P) - P[:, 2]), .012)
        a, _ = leg_uv(P)
        s = np.where(left_(P), 0, 1.7)
        for z0, t, ph, h in ((.118, .020, 0., .0075), (.138, -.016, 1.2, .0070), (.158, .012, 2.6, .0050)):      # slipped down in folds
            d = d - F(h) * T.fold(P[:, 2] - z0 - t * np.cos(a - ph - s), .0090) * step(.105, .115, P[:, 2])
        return smax(smax(d, P[:, 2] - TOP(P), .004), .048 - q[:, 2], .006)

    def sole(P):
        """A block of wood: heel and ball stand on the ground, the toe turns up; cut with a knife, so nothing is quite round."""
        q = foot_(P)
        o = foot_out(q, FW - .004) + .0030 * (vnoise(P, (26, 26, 8), 3) - .5)
        top = .046 + .013 * step(-.03, .10, q[:, 1]) + .010 * step(-.10, -.165, q[:, 1])
        low = .024 * np.clip((-.105 - q[:, 1]) / .065, 0, 1) ** 1.6
        d = smax(o, np.maximum(q[:, 2] - top, low - q[:, 2]), .007)
        d = smax(d, -np.maximum(o + .010, top - .005 - q[:, 2]), .004)                               # hollowed for the foot
        arch = smax(np.abs(q[:, 1] - .024) - .030, q[:, 2] - .021, .008)
        return smax(d, -arch, .005)
    across = lambda q: q[:, 1] + .058 - .12 * np.abs(q[:, 0])
    top_ = lambda q: smin(foot(q), smax(foot_out(q, FW - .005), q[:, 2] - .052, .012), .018)

    def strap(P):
        q = foot_(P)
        y = across(q)
        s = top_(q)
        w = .044 + .003 * (vnoise(P, 40, 4) - .5) + .010 * step(.080, .040, q[:, 2])
        d = smax(np.abs(s - .0070) - .0042, np.abs(y) - w, .004)
        d = smin(d, smax(np.abs(s - .0086) - .0040, np.abs(np.abs(y) - w + .0055) - .0048, .003), .002)
        return np.maximum(d, .026 - q[:, 2])
    NY = (-.036, -.018, 0., .018, .036)

    def nail_c(q):
        """Distance from the nearest nail head, on the leather's lower edge."""
        y = across(q)
        return np.where(np.abs(q[:, 0]) > .05, np.min([np.hypot(y - v, q[:, 2] - .0365) for v in NY], 0), 9).astype(F)

    def nails(P):
        q = foot_(P)
        return smax(nail_c(q) - .0062, np.abs(top_(q) - .0125) - .0034, .0022)

    def strap_paint(c):
        P = c.P
        q = foot_(P)
        y = across(q)
        col = T.hide(c, hexc("#5B3A24"), hexc("#A87F55"), 141, .9)
        cr = step(.80, .95, ridged(P, (70, 24, 24), 5)) * step(.4, .7, fbm(P, 20, 2, 6))
        col = mix(col, hexc("#2A1A10"), cr * .55)
        col = mix(col, hexc("#D9C49B"), stitches(np.abs(np.abs(y) - .0345), q[:, 0] * 1.2 + q[:, 2], .0095, .0014, .52) * .85)
        col = mix(col, hexc("#3A2010"), bell(nail_c(q), .0075, .0040) * .6)
        return dict(col=mud(col, c, .7, .09), rough=.62, M=np.zeros((len(P), 3), F))

    def wood_paint(c):
        P = c.P
        q = foot_(P)
        z = q[:, 2]
        g = vnoise(P, (75, 7, 75), 3)
        w = z + .30 * np.abs(q[:, 0]) + .012 * (vnoise(P, (18, 9, 18), 4) - .5) + .05 * np.exp(-((q[:, 1] - .070) / .035) ** 2) * (z - .034)
        yr = .5 + .5 * np.sin(w * F(TAU / .0088))                                                   # year rings run along the block and round the knot
        col = mix(hexc("#A0703F"), hexc("#D9AE74"), np.clip(.30 * step(.22, .78, g) + .70 * yr ** .6, 0, 1))
        col = mix(col, hexc("#6A4526"), step(.72, .88, vnoise(P, (190, 11, 190), 5)) * .60)         # pores
        kn = np.hypot((q[:, 1] - .070) * .55, z - .034) + .4 * np.abs(np.abs(q[:, 0]) - .07)
        col = mix(col, hexc("#5A3A20"), (bell(kn, 0, .0055) + .6 * bell(kn, .0095, .0020)) * .8)    # a knot
        ck = np.where(left_(P), np.abs(z - .026 - .004 * np.sin(q[:, 1] * 60)), 9)
        col = mix(col, hexc("#33200F"), bell(ck, 0, .0016) * step(-.02, -.07, q[:, 1]) * .9)        # and a crack
        col = mix(col, hexc("#E6C391"), np.clip(c.edge, 0, 1) * .65)
        cut_ = step(.62, .80, vnoise(P, (30, 30, 70), 11))
        col = mix(col, hexc("#DDB681"), cut_ * .35)                                                 # flats left by the knife
        inn = (z > .037) * step(.004, .012, -foot_out(q, FW - .004))
        col = mix(col, hexc("#4A3422"), inn * .6)
        rs = np.where(np.abs(q[:, 0]) > .05, np.min([np.abs(across(q) - v) for v in NY], 0), 9)
        col = mix(col, hexc("#6B3A1E"), bell(rs, 0, .0040) * step(.034, .026, z) * step(.004, .02, z) * .55)      # rust runs down
        return dict(col=mud(col, c, 1.3, .036), rough=.72, M=np.zeros((len(P), 3), F))

    def uv_(P, q):
        a, _ = leg_uv(P)
        leg = P[:, 2] > .112
        return np.where(leg, a * .062, np.arctan2(q[:, 0], q[:, 2] - .070) * .046).astype(F), np.where(leg, P[:, 2], q[:, 1]).astype(F), leg

    def darned(P, q):
        """0..1 on heel and toe, and the relief of the darning there."""
        u, v, leg = uv_(P, q)
        r = np.maximum(step(-.112, -.118, q[:, 1]), step(.090, .097, q[:, 1]) * (P[:, 2] < .118))
        i, j = np.floor(u / .0078), np.floor(v / .0078)
        return r, np.where((i + j) % 2 == 0, np.abs(np.sin(u * F(math.pi / .0078))), np.abs(np.sin(v * F(math.pi / .0078))))

    def sock_p(c):
        P = c.P
        q = foot_(P)
        u, v, leg = uv_(P, q)
        r, h = darned(P, q)
        yn = T.yarn(P, u, v, F(.0110))
        col = coarse(c, 145, .12, 1.0, .5)
        tw = step(.55, .75, vnoise(P, (260, 260, 260), 9))
        col = np.clip(col * (.76 + .34 * yn - .08 * tw)[:, None], 0, 1)
        z1 = TOP(P) - P[:, 2]
        rb = step(.026, .024, z1)
        col = mix(col, col * (.80 + .30 * rib(P, u, .0090))[:, None], rb)
        dc = GREY * (.74 + .42 * h)[:, None]
        t = step(.0062, .0052, np.abs(z1 - .034))
        col = mix(col, dc, r)
        M = np.maximum(r, t)
        return tinted(T.grime(np.clip(col, 0, 1), c, np.clip(step(.07, .045, q[:, 2]) * .4 + .07, 0, 1), hexc("#6E563B"), 26), 1 - M, M, rough=.97)

    def det(P):
        q = foot_(P)
        u, v, leg = uv_(P, q)
        k = np.stack([sock(P), strap(P), sole(P), nails(P)], 1).argmin(1)
        r, h = darned(P, q)
        s = mix(.0024 * T.yarn(P, u, v, F(.0110)), .0020 * h, r)
        cr = step(.80, .95, ridged(P, (70, 24, 24), 5)) * step(.4, .7, fbm(P, 20, 2, 6))
        w = .0011 * step(.74, .90, vnoise(P, (190, 11, 190), 5))
        fl = .0030 * (vnoise(P, (30, 30, 70), 11) - .5)
        return np.select([k == 0, k == 1, k == 2], [s, -.0012 * cr - .0008 * bell(nail_c(q), .0080, .0030), fl - w], 0.).astype(F)
    shoe_part(av, [(sock, sock_p), (strap, strap_paint), (sole, wood_paint), (nails, lambda c: dict(T.metal(c, hexc("#6E6660"), hexc("#3E2C20"), hexc("#B8AFA4"), 3, .5), M=np.zeros((len(c.P), 3), F)))], 2650, .225, det, .0040)
    return av


def shoes_workboot2():
    """The work boots of the prison store, resoled again and again: the steel shows through the left toe, a piece of belt is sewn on the right one, one is laced with twine. A: leather."""
    av = Avatar("Shoes_WorkBoot", 1024)
    av.title, av.colours = "İş Botu", ("#5A4C42",)
    w_, l_, toe_ = (SHOE[k] for k in ("w", "l", "toe"))
    cap = lambda q: q[:, 1] + .084 + .3 * np.clip(q[:, 0] ** 2 / .05, 0, 1)                         # < 0 on the toe cap
    HOLE = A(.018, -.136)
    hole = lambda P, q: np.where(left_(P) & (q[:, 2] > .05), np.hypot((q[:, 0] - HOLE[0]) / 1.35, q[:, 1] - HOLE[1]) - .0170 - .010 * (vnoise(P, 70, 5) - .5), 9).astype(F)
    MD = Mend(dict(at=(-.028, .083), on=lambda P: (np.stack([foot_(P)[:, 1], P[:, 2]], 1), (P[:, 0] < 0) & (foot_(P)[:, 0] > .012) & (P[:, 2] < .16)),
                   pts=[(-.034, -.020), (.030, -.026), (.036, .016), (-.020, .026)], kind="hide", thread="#E3D3AE"), seed=61)

    def shape(q):
        """The old boot's foot; its shaft stands round the leg, so a bare leg goes into it and trousers fall over it."""
        z, lg = q[:, 2], base.legs(q + FC)
        d = ell(q, (0, -l_ * .52, .045), (w_ * 1.03, l_ * .52, .070 * toe_))
        d = smin(d, cone(q, (0, -l_ * .35, .055), (0, l_ * .52, .062), w_ * .80, w_ * .92), .04)
        d = smin(d, smax(np.maximum(lg - F(.0045), .060 - z), z - .176, .006), .034)
        d = smin(d, smax(lg - F(.0095), np.abs(z - .1660) - .0100, .008), .005)                     # padded collar
        return np.maximum(d, .02 - z)

    def throat(q):
        """< 0 over the tongue, between the two rows of eyelets."""
        return np.maximum(smax(np.abs(q[:, 0]) - .0170 - .10 * np.clip(q[:, 1] + .070, 0, .1), -(q[:, 1] + .070) - 6 * q[:, 0] ** 2, .010), q[:, 1] - .060)

    def up(P):
        q = foot_(P)
        z = q[:, 2]
        d = shape(q) - .0030 * (fbm(P, 16, 3, 7) - .5)
        sg = np.where(left_(P), 1, -1)
        for y0, h, t in ((-.052, .0062, .16), (-.030, .0050, -.10)):                                # breaks where the foot bends
            d = d + F(h) * T.fold(q[:, 1] - y0 - t * sg * q[:, 0] - .014 * (vnoise(P, 22, 3) - .5), .0060) * step(.062, .078, z)
        d = d + .0048 * step(.0018, -.0018, throat(q)) * step(.066, .078, z) - .0014 * bell(throat(q), .0040, .0028)
        d = smin(d, smax(d - .0036, smax(cap(q), .030 - z, .003), .003), .002)
        d = d + .0052 * step(.0014, -.0014, hole(P, q)) - .0016 * bell(hole(P, q), .0034, .0030)
        d = d - .0028 * step(.0015, -.0015, np.maximum(np.abs(q[:, 0]) - .0165, .06 - q[:, 1]))     # strip up the heel
        return d - MD.lift(P, .0040)
    out = lambda q: foot_out(q, w_ + .002, l_ + .002)

    def sole(P):
        q = foot_(P)
        z = q[:, 2]
        o = out(q) + .0016 * (vnoise(P, (30, 30, 8), 3) - .5)
        d = smax(o, np.abs(z - .0195) - .0195, .006)
        d = smin(d, smax(o - .0042, np.abs(z - .0415) - .0040, .003), .002)                         # welt
        d = np.maximum(d, -smax(np.abs(q[:, 1] - .030) - .026, z - .0125, .006))                    # heel and sole
        return np.maximum(d, -np.maximum(np.abs((q[:, 1] / .034) % 1 - .5) * .034 - .0062, z - .0085))

    def on_boot(sx, x, k, lift):
        """A point over the instep: x across, k along the lacing from the toe up. sx: side of the body."""
        n = A(0, -.69, .72)
        return (T.ray(shape, A(0, .72, .69) * F(k) + A(x, 0, 0), n, .02, .30) + n * F(lift) + FC) * A(sx, 1, 1)
    KS = (.024, .044, .064, .084)

    def up_paint(c):
        P = c.P
        q = foot_(P)
        z = q[:, 2]
        col = T.hide(c, hexc("#8C857D"), hexc("#D6CFC4"), 151, .8)
        cr = step(.78, .95, ridged(P, (46, 80, 46), 5)) * step(.42, .7, fbm(P, 18, 2, 6)) * bell(q[:, 1], -.040, .034)
        col = mix(col, DK * .6, cr * .7)
        cp = cap(q)
        col = mix(col, DK * .45, bell(cp, .0005, .0022) * step(.030, .034, z) * .9)
        for o in (-.0065, -.0125):
            col = mix(col, THR, stitches(cp - F(o), q[:, 0] * 1.25, .0100, .0014) * step(.034, .040, z) * .9)
        hl = np.maximum(np.abs(q[:, 0]) - .0165, .06 - q[:, 1])
        col = mix(col, DK * .5, bell(hl, .0005, .0020) * .8)
        col = mix(col, THR, stitches(hl + .0045, z, .0095, .0013) * .85)
        th = throat(q)
        tg = step(.0010, -.0010, th) * step(.066, .078, z)
        col = mix(col, col * .55, tg)
        col = mix(col, THR, stitches(th - .0046, q[:, 1] + z, .0095, .0013) * (z > .072) * .85)
        at_ = np.maximum(step(-.080, -.165, q[:, 1]), .6 * step(.09, .14, q[:, 1])) * step(.13, .08, z)
        sc = np.maximum(step(.60, .86, vnoise(P @ rotm(0, 0, 24), (46, 210, 210), 8)) * step(.35, .7, fbm(P, 24, 2, 10)),          # scratches along the foot,
                        step(.42, .85, fbm(P, 85, 3, 11) + .35 * np.clip(c.edge, 0, 1)) * .55) * at_                              # and a dull rubbed nap
        raw = mix(hexc("#8E7659"), hexc("#B79F7C"), vnoise(P, (190, 190, 190), 9))                 # scraped down to the raw leather
        col = mix(col, raw, sc * .70)
        h = hole(P, q)
        rag = bell(h, .0030, .0045) * step(.2, .5, vnoise(P, (150, 150, 150), 8))
        col = mix(col, raw * 1.12, rag * .95)
        inn = step(.0010, -.0010, h)
        st = mix(hexc("#7C7D7C"), hexc("#C6C8C6"), step(.25, .8, vnoise(P, (24, 150, 60), 12)))
        st = mix(st, hexc("#7A4A2A"), step(.0, -.0075, -h - .0085) * step(.35, .65, vnoise(P, 90, 13)) * .8)       # rust along the rim
        col = mix(col, st, inn)
        col = mix(col, hexc("#B9B2A0"), bell(z - .086 - .010 * vnoise(P, (22, 22, 4), 14), 0, .0022) * .45 * step(.4, .6, vnoise(P, 14, 15)))      # tide line of old wet
        lg = base.legs(P)
        col = mix(col, DK * .5, bell(lg - .0060, .0, .0022) * bell(z, .155, .004) * .8)
        col, on = MD.paint(col, c, DK * .5)
        m = np.maximum.reduce([on, inn, rag * .9, sc * .65])
        return tinted(mud(col, c, 1.15, .085), 1 - m, rough=mix(F(.66), F(.34), inn), metal=.85 * inn)

    def sole_paint(c):
        P = c.P
        q = foot_(P)
        z, o = q[:, 2], out(q)
        col = mix(hexc("#2A2521"), hexc("#4B443C"), step(.25, .75, fbm(P, 60, 3, 4)) * .7 + np.clip(c.edge, 0, 1) * .5)
        w = step(.0360, .0375, z)
        wl = mix(hexc("#6E5236"), hexc("#A8855A"), step(.25, .75, vnoise(P, (120, 120, 40), 6)))
        col = mix(col, wl, w)
        col = mix(col, hexc("#E3D3AE"), stitches(o - .0008, np.arctan2(q[:, 0] / w_, q[:, 1] / l_) * .118, .0130, .0019, .56) * (z > .042) * .95)
        rg = np.abs(z - .0245)
        col = mix(col, hexc("#15110E"), bell(rg, 0, .0016) * .7)                                    # two layers of an old tyre
        return dict(col=mud(col, c, 1.5, .060), rough=.88, M=np.zeros((len(P), 3), F))
    items = [(up, up_paint), (sole, sole_paint), (lambda P: ankle(P, -.0010, .212), sock_paint(None, 5, .92, "#8F897A"))]
    for sx in (1, -1):
        kind = rope_paint("#CDB386", 7, .0130) if sx < 0 else None
        L, R = [on_boot(sx, -.0265, k, .0015) for k in KS], [on_boot(sx, .0265, k, .0015) for k in KS]
        dark = lambda c: dict(col=T.hide(c, hexc("#2C211A"), hexc("#6B5341"), 5, .8), rough=.7, M=np.zeros((len(c.P), 3), F))
        for i in range(len(KS) - 1):
            for a, b in ((L[i], R[i + 1]), (R[i], L[i + 1])):
                x = [abs(p[0]) - F(FC[0]) for p in (a, b)]
                ln = [on_boot(sx, float(x[0] + (x[1] - x[0]) * t), KS[i] + (KS[i + 1] - KS[i]) * t, .0036 + .0014 * math.sin(math.pi * t)) for t in (0, .25, .5, .75, 1)]
                items.append((cord_of(ln, .0040, sx < 0), kind or dark))
        k = on_boot(sx, .004, KS[-1], .0060)
        items.append((nearby(lambda P, k=k: ell(P - k, (0, 0, 0), (.0100, .0085, .0080)), k, .03), kind or dark))
        for e, dx in ((.020, .034), (-.016, .030)):
            ends = [on_boot(sx, .004 + e * t, KS[-1] - dx * t, .0060 - .0010 * t) for t in (0, .35, .7, 1.)]
            items.append((cord_of(ends, .0036, sx < 0), kind or dark))
    cap_ = [on_boot(sx, x, k, .0008) for sx in (1, -1) for k in KS for x in (-.0265, .0265)]
    eye = lambda P: np.min([np.hypot(np.linalg.norm(P - p, axis=1) - .0056, 0) for p in cap_], 0) - F(.0019)
    items.append((eye, lambda c: dict(col=mix(hexc("#6E6250"), hexc("#B7A687"), np.clip(c.edge, 0, 1)), rough=.45, metal=.8, M=np.zeros((len(c.P), 3), F))))

    def det(P):
        q = foot_(P)
        cr = step(.78, .95, ridged(P, (46, 80, 46), 5)) * step(.42, .7, fbm(P, 18, 2, 6)) * bell(q[:, 1], -.040, .034)
        return .0010 * (fbm(P, 90, 3, 1) - .5) - .0014 * cr + MD.detail(P) * (P[:, 2] > .045)
    shoe_part(av, items, 2500, .19, det)
    return av


def top_tanktop2():
    """The old ribbed vest, now the prison's: its number front and back, a darned hole, a piece of striped cloth at the hem. A: cloth. B: the bound edges."""
    import avatar_prison_g161 as OLD
    keep = OLD.Avatar
    OLD.Avatar = lambda name, tex=2048: Avatar("Top_TankTop", tex)
    try:
        av = OLD.top_tanktop()
    finally:
        OLD.Avatar = keep
    av.title, av.colours = "Numaralı Atlet", ("#D8D0BC", "#A9A390")
    part = next(p for p in av.parts if p.name == "tank")
    sdf, paint, det = part.sdf, part.paint, part.detail
    MD = Mend(dict(at=(-.118, .772), on="F", pts=[(-.044, -.036), (.038, -.040), (.044, .032), (-.036, .040)], kind="stripe", turn=8),
              dict(at=(.158, .768), on="B", pts=[(-.036, -.034), (.040, -.030), (.034, .036), (-.040, .032)], kind="tick", turn=15, sew="run"), seed=71)
    DU = lambda P: np.stack([P[:, 0] - .150, P[:, 2] - .790], 1)

    def dn(P):
        w, h = darn(P, DU(P), .024, .021, 9)
        return w * (P[:, 1] < .06), h

    def paint2(c):
        P = c.P
        r = paint(c)
        col = r["col"]
        k, h = dn(P)
        col = mix(col, DK * .55, step(1.25, .95, np.hypot(DU(P)[:, 0] / .024, DU(P)[:, 1] / .021)) * (P[:, 1] < .06) * .7)
        col = mix(col, hexc("#4F6479") * (.55 + .75 * h)[:, None], k)
        col, on = MD.paint(col, c)
        ink = np.maximum(number(P, "605", -.062, .925, .062, False, 41, .8), number(P, "605", 0, .905, .120, True, 42, .8))
        col = mix(col, INK_, ink * .86)
        return dict(r, col=col, M=r["M"] * (1 - np.maximum.reduce([k, on, ink * .86]))[:, None])
    part.sdf, part.paint, part.detail = lambda P: sdf(P) - MD.lift(P), paint2, lambda P: det(P) + MD.detail(P) + .0020 * dn(P)[0] * dn(P)[1]
    return av


ITEMS = dict(Top_PrisonTee=top_prisontee, Top_Sweatshirt=top_sweatshirt, Top_Chambray=top_chambray, Top_Quilted=top_quilted, Top_WorkBib=top_workbib, Pants_PatchedDenim=pants_patcheddenim,
             Pants_WorkPatched=pants_workpatched, Pants_GreySweat=pants_greysweat, Pants_CutOff=pants_cutoff, Shoes_Canvas=shoes_canvas, Shoes_Clogs=shoes_clogs,
             Shoes_WorkBoot=shoes_workboot2, Top_TankTop=top_tanktop2)

if __name__ == "__main__":
    run(ITEMS)
