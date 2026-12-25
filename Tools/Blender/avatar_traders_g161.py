"""
G-161: the traders' clothes on the shared body (guards and traders only: painted in their final colours, no tints).

  blender -b --factory-startup -P Tools/Blender/avatar_traders_g161.py -- <Top_Smuggler ... or all> [clay] [paint] [tex=512]

The approved designs live in build_traders_g50.py and build_traders_b_g50.py. Their code runs here unchanged (class Old), nothing is copied: every garment is taken over with its volumes and paints and
moved onto the shared body (class Fit). Cloth is stretched with the body; hardware (buttons, buckles, watches, beads) keeps its shape and only changes its place and tilt.
"""
import inspect
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
import build_traders_b_g50 as TB  # noqa: E402
from avatar_kit_g161 import *  # noqa: E402,F403


# ================================================================================================ taking over an old trader
def threads(P):
    """-1..1: irregular threads. An even sine this fine turns into wood grain on a coat of this size."""
    return vnoise(P, (420, 420, 90), 1) + vnoise(P, (110, 110, 420), 2) - 1


def calm_weave(name, sine="np.sin((P[:, 0] + P[:, 1] + P[:, 2] * 1.7) * F(TAU / .0052))"):
    """Gives T a second version of a trader (name + "_calm") with threads() in place of the sine; the old file stays as it is."""
    src = inspect.getsource(getattr(T, name))
    assert sine in src, name
    T.threads = threads
    exec(src.replace("def %s(" % name, "def %s_calm(" % name, 1).replace(sine, "threads(P)"), T.__dict__)
    return name + "_calm"


class Old:
    """Runs an old trader's code on an Avatar's skeleton without building anything. parts: {name: Part}, a Part out of many() keeps its .items [(sdf, paint)]; b: the old body's volumes.
    on_base: trousers and shoes are cut straight on the shared body."""
    def __init__(self, av, who, on_base=False, shoe=None):
        self.parts, self.b = [], None
        self.J, self.J_tail, self.bones, self.v3_co, self.v3_w, self.cx, self.name = av.J, av.J_tail, av.bones, av.v3_co, av.v3_w, av.cx, who
        real = T.body

        def body_(ch, *a, **k):
            b = real(ch, *a, **k)
            if on_base:
                b = NS(torso=base.torso, neck=base.neck, legs=base.legs, arms=b.arms, pts=b.pts, solid=lambda P: smin(base.under(P), b.arms(P, (.070, .070, .064, .056, .056, .050, .042)), .05))
            self.b = b
            return b

        def many_(ch, name, items, box, tris, bone=None, vox=.0028, **kw):
            p = Part(name, lambda P: np.minimum.reduce([f(P) for f, _ in items]), box, lambda c: T.by_part(c, items), tris, kw.pop("detail", None), bone, vox, **kw)
            p.items = items
            self.add(p)
        shoe = dict(SHOE, **(shoe or {}))
        t_sl, tb_sl, t_sh, tb_sh = T.slacks, TB.slacks, T.fine_shoes, TB.shoes2
        slim_ = {k: v for k, v in shoe.items() if k != "toe"}                                       # fine_shoes has a colour of that name
        waist = .715
        mine = {(T, "slacks"): lambda b, puff=.010, hem=.150, w=0, *a, **k: t_sl(b, puff, hem, waist, *a, **k), (TB, "slacks"): lambda b, C, puff=.010, hem=.140, w=0, *a, **k: tb_sl(b, C, puff, hem, waist, *a, **k),
                (T, "fine_shoes"): lambda ch, *a, **k: t_sh(ch, *a, **dict(k, **slim_)), (TB, "shoes2"): lambda ch, *a, **k: tb_sh(ch, *a, **dict(k, **shoe))} if on_base else {}
        new = dict(CutCharacter=lambda n: self, Character=lambda n, *a: self, body=body_, many=many_, hands=lambda *a, **k: None, neck_part=lambda *a, **k: None, unfold=lambda *a, **k: None, slim=lambda *a, **k: None)
        old = [(m, k, getattr(m, k)) for m in (T, TB) for k in new if hasattr(m, k)]
        old += [(m, k, getattr(m, k)) for m, k in mine]
        try:
            for m, k, _ in old:
                setattr(m, k, mine[m, k] if (m, k) in mine else new[k])
            (getattr(T, who, None) or getattr(TB, who))()
        finally:
            for m, k, v in old:
                setattr(m, k, v)

    def add(self, p):
        self.parts.append(p)
        return p

    def carrier(self, *a, **k):
        pass
    add_v3_arms = _seams = carrier

    def __getitem__(self, n):
        return next(p for p in self.parts if p.name == n)


def extent(sdf, z, n=161):
    """Half width, front y and back y of a volume at height z."""
    x = np.linspace(-.42, .42, n).astype(F)
    G = np.stack(np.meshgrid(x, x, indexing="ij"), -1).reshape(-1, 2)
    d = sdf(np.concatenate([G, np.full((len(G), 1), z, F)], 1)).reshape(n, n)

    def zero(v, up):
        i = np.where(v < 0)[0]
        if not len(i):
            return np.nan
        i = i[-1] if up else i[0]
        k = i + (1 if up else -1)
        return x[i] + (x[k] - x[i]) * v[i] / (v[i] - v[k])
    m = d[n // 2]
    return zero(d.min(1), True), zero(m, False), zero(m, True)


# ================================================================================================ from the old bodies to the shared one
class Fit:
    """Where a point of the new garment was on the old trader. Every height has an oval of the old trunk and one of the new trunk: inside the oval space is scaled, outside it the distance to the oval stays,
    so cloth keeps its thickness. Arms are the same tubes on both and stay; the shoulders and the neck of the shared body are lower, so the space above the armpits is pressed together."""
    def __init__(self, old, hem=1.10, drop=.33, z0=1.03, hang=0., grow=0.):
        """hem: how much wider a skirt gets at knee height. hang: metres a hem at z .62 comes down. grow: metres of extra room round the belt."""
        self.drop, self.z0, self.hang = drop, z0, hang
        z = np.arange(.30, 1.341, .02).astype(F)
        new = lambda P: smin(base.torso(P), base.neck(P), .045)
        was = lambda P: smin(old.b.torso(P), old.b.neck(P), .05)
        up = np.maximum(z, .66)
        n = np.array([extent(new, float(v)) for v in up], F)
        o = np.array([extent(was, float(v + drop * max(v - z0, 0))) for v in up], F)
        for a in (n, o):                                                                            # above the neck: like its last row
            bad = np.isnan(a).any(1)
            a[bad] = a[~bad][-1]
        k = n[:, 0] / o[:, 0]
        k = np.where(z > .92, np.interp(z, [.92, 1.02, 1.12, 1.20], [k[np.argmin(np.abs(z - .92))], 1., 1., 1.08]), k)        # the old half width at the shoulders is that of the shoulders
        low = np.interp(z, [.34, .64], [0, 1])
        k = hem + (k - hem) * low
        cn, bn, co, bo = (n[:, 1] + n[:, 2]) / 2, (n[:, 2] - n[:, 1]) / 2, (o[:, 1] + o[:, 2]) / 2, (o[:, 2] - o[:, 1]) / 2
        ky = hem + (bn / bo - hem) * low
        t = np.stack([n[:, 0], cn, bn, n[:, 0] / k, co, bn / ky], 1)
        for _ in range(3):                                                                          # no ripples from the table
            t[1:-1] = t[1:-1] * .5 + (t[:-2] + t[2:]) * .25
        g = grow * step(.34, .60, z) * step(.92, .70, z)
        self.z, self.row = z, (t + g[:, None] * np.array([1, 0, 1, 0, 0, 0])).astype(F)

    def back(self, P):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        ax = np.abs(x)
        an, cn, bn, ao, co, bo = (np.interp(z, self.z, self.row[:, i]).astype(F) for i in range(6))
        r = np.hypot(x / an, (y - cn) / bn) + F(1e-6)
        ux, uy = x / an / r, (y - cn) / bn / r
        ln, lo = np.hypot(an * ux, bn * uy), np.hypot(ao * ux, bo * uy)
        g = np.where(r < 1, r, 1 + (r - 1) * ln / lo)
        t = step(.17, .34, ax) * step(.90, 1.0, z)                                                  # arms stay
        a, b = ao * ux * g, co + bo * uy * g
        return np.stack([a + (x - a) * t, b + (y - b) * t, z + self.drop * np.maximum(z - self.z0, 0) * (1 - step(.33, .48, ax)) + self.hang * (np.maximum(.90 - z, 0) / F(.28)) ** F(1.8)], 1).astype(F)

    def to(self, Q):
        """The other way: where a point of the old garment goes."""
        Q = np.asarray(Q, F).reshape(-1, 3)
        P = Q.copy()
        for _ in range(60):
            P = P + (Q - self.back(P)) * F(.7)
        return P

    def turn(self, q, p, n):
        """Rotation that takes a surface normal along."""
        e = F(.004)
        J = np.stack([(self.back(p[None] + e * i) - self.back(p[None] - e * i))[0] for i in np.eye(3, dtype=F)]) / (2 * e)
        m = J @ n
        m = m / np.linalg.norm(m)
        v, c = np.cross(n, m), float(n @ m)
        K_ = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]], F)
        return (np.eye(3, dtype=F) + K_ + K_ @ K_ / F(1 + c)).astype(F)


def three(f, P):
    """The kit's mix() takes three scalars for a colour: never call it with exactly three points."""
    return f(P) if len(P) != 3 else f(P[[0, 1, 2, 2]])[:3]


def like(c, P, m=None, R=None):
    """A paint context at other points."""
    s = Ctx()
    s.skin = None
    for a in ("N", "S", "h", "ao", "edge", "up"):
        v = getattr(c, a)
        setattr(s, a, v if m is None else v[m])
    if R is not None:
        s.N, s.S = s.N @ R, s.S @ R
    s.P = P
    return s


def soft(fit, f, paint=None):
    """Cloth: goes with the body."""
    return (lambda P: three(f, fit.back(P))), (None if paint is None else lambda c: paint(like(c, fit.back(c.P))))


def grid(box, s):
    ax = [np.arange(box[0][i], box[1][i] + s, s, F) for i in range(3)]
    return np.stack(np.meshgrid(*ax, indexing="ij"), -1), [len(a) for a in ax]


def pieces(f, box, s=.0035, near=.0016):
    """The separate bodies of a volume: [(low corner, high corner)]."""
    G, n = grid(box, s)
    G = G.reshape(-1, 3)
    i = np.where(K._batched(f, G) < near)[0]
    if not len(i):
        return []
    ix = np.stack(np.unravel_index(i, n), 1)
    key = lambda q: (q[:, 0] * (n[1] + 4) + q[:, 1]) * (n[2] + 4) + q[:, 2]
    k = key(ix)
    lab = np.arange(len(i))
    ea, eb = [], []
    for d in [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) > (0, 0, 0)]:
        q = key(ix + d)
        j = np.minimum(np.searchsorted(k, q), len(k) - 1)
        ok = k[j] == q
        ea.append(np.where(ok)[0])
        eb.append(j[ok])
    ea, eb = np.concatenate(ea), np.concatenate(eb)
    while True:
        new = lab.copy()
        m = np.minimum(lab[ea], lab[eb])
        np.minimum.at(new, ea, m)
        np.minimum.at(new, eb, m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    return [(G[i[lab == u]].min(0), G[i[lab == u]].max(0)) for u in np.unique(lab)]


def hard(fit, old, f, paint, box, s=.0035, turn=True, place=None):
    """Hardware: every separate piece keeps its shape and size and only moves. place(p) -> p': a last nudge."""
    body_ = lambda P: smin(old.b.torso(P), old.b.neck(P), .05)
    L = []
    for lo, hi in pieces(f, box, s):
        q = (lo + hi) / 2
        p = fit.to(q)[0]
        R = fit.turn(q, p, grad(body_, q[None], .006)[0]) if turn and abs(q[0]) < .26 else np.eye(3, dtype=F)
        if place:
            p = np.asarray(place(p), F)
        L.append((q, p, R, (lo + hi) / 2, (hi - lo) / 2 + F(.005), float(np.linalg.norm(hi - lo) / 2)))
    assert L, "nothing found"

    def ds(P):
        for q, p, R, c, h, r in L:
            far = norm(P - p) - F(r)
            d = far + F(.004)
            m = far < .03
            if m.any():
                Q = (P[m] - p) @ R + q
                d[m] = np.maximum(three(f, Q), (np.abs(Q - c) - h).max(1))
            yield d

    def sdf(P):
        return np.minimum.reduce(list(ds(P)))

    def p_(c):
        i = np.argmin(np.stack(list(ds(c.P)), 1), 1)
        out = {}
        for j in np.unique(i):
            q, p, R = L[j][:3]
            m = np.where(i == j)[0]
            m = m[[0, 1, 2, 2]] if len(m) == 3 else m
            r = paint(like(c, (c.P[m] - p) @ R + q, m, R))
            for k_, v in dict(dict(rough=.7, metal=0.), **r).items():
                v = np.asarray(v, F)
                w = (3,) if k_ in ("col", "M") else ()
                out.setdefault(k_, np.zeros((len(c.P),) + w, F))[m] = v
        return out
    return sdf, p_


def kept(f, name):
    """A value an old function holds on to."""
    return f.__closure__[f.__code__.co_freevars.index(name)].cell_contents


def new_box(fit, f, box, pad_=.012, s=.010):
    G, _ = grid(box, s)
    G = G.reshape(-1, 3)
    Q = fit.to(G[K._batched(f, G) < .8 * s])
    return tuple(Q.min(0) - F(pad_)), tuple(Q.max(0) + F(pad_))


class Worn(Avatar):
    """Avatar whose bone_mix also works on carried weights, and whose loose pieces (beads, coins, chains) get UV charts of their own."""
    def __init__(self, name, title, tex=2048, loose=True, calm=True):
        self.calm = calm
        super().__init__(name, tex)
        self.title, self.npc = title, True
        if loose:
            self._seams = T.CutCharacter._seams

    def _weights(self, p, V, T_):
        W = super()._weights(p, V, T_)
        if p.bone_mix and p.bone is None and p.carry and p.name != "carrier":
            W = p.bone_mix(V, W, {b[len(K.PRE):]: i for i, b in enumerate(self.bones)})
        if self.calm and p.bone in (None, "rigid"):
            # the flank below the armpit hangs on five bones and only four survive: without the arm no single points are tugged when he lifts it
            i = {b[len(K.PRE):]: i for i, b in enumerate(self.bones)}
            Q = V if p.bone is None else np.broadcast_to(V.mean(0), V.shape)
            k = 1 - (1 - step(.80, .93, Q[:, 2])) * step(.40, .35, np.abs(Q[:, 0]))
            W = W.copy()
            arm = [i[a + b] for a in ("Left", "Right") for b in ("Shoulder", "Arm", "ForeArm", "Hand")]
            lost = W[:, arm].sum(1) * (1 - k)
            W[:, arm] *= k[:, None]
            W[:, i["Spine"]] += lost
        return W


def sleeved(end):
    """For take(clip_=): a sleeve that always leaves the shared arm its room, as far as |x| = end."""
    return lambda P, d: smin(d, smax(base.long_sleeve(P, .0125, end), .150 - X(P), .015), .012)


def take(av, old, fit, name, tris, rigid=(), items=None, clip_=None, **kw):
    """Moves an old part onto the avatar. rigid: True or the numbers of the many() items that are hardware. items: only these. clip_(P, d) -> d: a last change of the volume."""
    p = old[name]
    if hasattr(p, "items"):
        new = [hard(fit, old, f, g, p.box) if rigid is True or i in rigid else soft(fit, f, g) for i, (f, g) in enumerate(p.items) if items is None or i in items]
    else:
        new = [hard(fit, old, p.sdf, p.paint, p.box) if rigid else soft(fit, p.sdf, p.paint)]
    f0 = (lambda P: np.minimum.reduce([f(P) for f, _ in new])) if len(new) > 1 else new[0][0]
    f1 = f0 if clip_ is None else (lambda P: clip_(P, f0(P)))
    G = kw.pop("box", None) or new_box(fit, p.sdf, p.box)
    q = Part(name, f1, G, (lambda c: T.by_part(c, new)) if len(new) > 1 else new[0][1], tris, p.detail and (lambda P: p.detail(fit.back(P))), p.bone, p.vox, p.uv, p.shade, p.brush, p.smooth, p.hide, p.cast,
             p.bone_mix and (lambda V, W, i: p.bone_mix(fit.back(V), W, i)), p.keep and (lambda P: p.keep(fit.back(P))), p.carry)
    for k_, v in kw.items():
        setattr(q, k_, v)
    return av.add(q)


def pants(av, o, tris, name="trousers", **kw):
    """Trousers of an old trader made on `base` (Old(on_base=True)), with the waist every top expects."""
    p = o[name]
    lim = lambda z: np.interp(z, [.50, .59, .635, .655], [.040, .004, .000, -.004]).astype(F)
    return av.add(Part(name, lambda P: smax(p.sdf(P), base.under(P) - lim(P[:, 2]), .004), ((-.32, -.23, .08), (.32, .34, .73)), p.paint, tris, p.detail, None, .0054, smooth=4, uv=p.uv, **kw))


def shoes(av, o, tris=2300):
    p = o["shoes"]
    return av.add(Part("shoes", p.sdf, ((-.30, -.22, -.01), (.30, .24, .21)), p.paint, tris, p.detail, None, .0040, smooth=2, carry=False))


# ================================================================================================ black market
def top_smuggler():
    """Long open trench coat; its left front hangs open and shows the goods. Waistcoat and shirt under it."""
    av = Worn("Top_Smuggler", "Kaçakçı Pardösüsü", calm=False)                                      # the coat's front follows the hand
    o = Old(av, calm_weave("blackmarket"))
    fit = Fit(o, hem=1.16, grow=.012)
    for n, t, r in (("shirt", 120, ()), ("vest", 600, ()), ("flap", 620, ()), ("goods", 1650, True), ("pocketgoods", 360, True), ("outside", 210, (1,)), ("lapel", 260, ()), ("collar", 340, ()),
                    ("storm", 540, ()), ("belt", 470, ()), ("buttons", 360, True), ("cuffstrap", 150, ()), ("sleevewatch", 340, ())):
        take(av, o, fit, n, t, r)
    take(av, o, fit, "coat", 2700, clip_=sleeved(.55))
    return av


def pants_smuggler():
    av = Worn("Pants_Smuggler", "Çizgili Pantolon", loose=False)
    pants(av, Old(av, "blackmarket", True), 4200)
    return av


def shoes_smuggler():
    av = Worn("Shoes_Smuggler", "Kahverengi Ayakkabı", 1024, loose=False)
    shoes(av, Old(av, "blackmarket", True))
    return av


LOBE = (.252, .066, 1.352)                                                                          # where an earring hangs on the shared head


def back_of(f, x=0., zs=np.arange(.96, 1.221, .02)):
    """Height and y of the outside of a volume, seen from behind."""
    y = np.linspace(.05, .45, 400).astype(F)
    o = []
    for z in zs:
        d = f(np.stack([np.full(400, x), y, np.full(400, z)], 1).astype(F))
        o.append(y[d < 0].max() if (d < 0).any() else np.nan)
    o = np.array(o, F)
    ok = ~np.isnan(o)
    return zs[ok].astype(F), o[ok]


RED, RED_LT, RED_DK, CREAM = hexc("#A8322C"), hexc("#D8583E"), hexc("#4E1212"), hexc("#F0DDB6")


def extra_smuggler_scarf():
    """Red neckerchief over nose and mouth, rolled round the neck and tied behind."""
    av = Worn("Extra_SmugglerScarf", "Kaçakçı Fuları", 1024)
    o = Old(av, "blackmarket")
    fit = Fit(o, hem=1.16, grow=.012)
    coat, storm = soft(fit, o["coat"].sdf)[0], soft(fit, o["storm"].sdf)[0]
    zb, yb = back_of(lambda P: np.minimum(coat(P), storm(P)))
    core = lambda P: smin(smin(base.skull(P), ell(P, NC, NR), .020), ell(P, (0, -.165, 1.285), (.085, .035, .045)), .03)
    egg = core
    core = lambda P: smin(egg(P), ell(mx(P), (.118, -.114, 1.348), (.074, .046, .050)), .060)      # the bare face: egg, nose, lips, cheeks
    ang = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .03))

    def top(P):
        a = np.abs(ang(P))
        return 1.384 + .083 * bell(P[:, 0], 0, .052) * (P[:, 1] < 0) - .046 * step(.75, 1.35, a) - .012 * step(1.6, 2.6, a) + .004 * vnoise(P, 25, 3)

    def scarf(P):
        d = smin(core(P), ell(mx(P), (.034, -.196, 1.420), (.036, .046, .036)), .035) - F(.0135)
        d = smin(d, cone(P, (0, .008, 1.262), (0, .050, 1.170), .160, .122), .05)
        a, z = ang(P), P[:, 2]
        t = top(P)
        w = z + .030 * np.cos(a) + .012 * vnoise(P, (9, 9, 5), 8)
        fr = step(1.400, 1.365, z) * step(.03, .085, np.abs(P[:, 0]) + .6 * np.abs(z - 1.40))
        d = d - .0095 * (.5 + .5 * np.sin(w * TAU / .044 + 1.2 * np.sin(a * 2))) ** 2 * fr - .0035 * np.abs(np.sin(w * 118 + 2.5 * np.sin(a * 3 + 1))) ** 2 * fr
        for s in (1, -1):                                                                           # pulled from the nose to the knot
            u = z - 1.392 + .042 * np.abs(a) + s * .004
            d = d - .0060 * T.fold(u + .020 * (s > 0), .0080) * step(.25, .5, s * a) * step(2.6, 1.6, s * a)
        d = d - .005 * bell(z, t - .008, .008)
        return smax(smax(d, np.maximum(z - t, 1.176 - z), .007), -core(P) - F(.004), .003)

    def roll(P):
        q = P - A(0, .066, 1.176)
        a = np.arctan2(q[:, 0], -q[:, 1])
        rr = np.hypot(q[:, 0], q[:, 1] / 1.05)
        zz = q[:, 2] + .012 * np.cos(a)
        d = np.hypot(rr - .116, zz * .85) - .031
        t = np.arctan2(zz, rr - .116)
        return d - .0075 * np.abs(np.sin(t * 2 + a * 1.5 + 1.2 * vnoise(P, 10, 5))) ** 1.4 - .002 * np.sin(t * 9 + a * 4)
    knot = lambda P: ell(P, (.002, .212, 1.176), (.030, .024, .026)) - .0045 * np.sin(np.arctan2(P[:, 2] - 1.176, P[:, 0]) * 5 + 1)
    ENDS = [(0, -.030), (1, .030)]
    end_d = lambda P, i, x: polygon(P[:, [0, 2]], [(x * .5 - .015, 1.190), (x * .5 + .015, 1.190), (x + .042 + i * .02, .985 + .05 * i), (x - .030 + i * .02, .975 + .05 * i)])

    def ends(P):
        out = []
        for i, x in ENDS:
            z = P[:, 2]
            t = np.clip((1.19 - z) / .21, 0, 1)
            fr = step(.030, .020, z - .975 - .05 * i) * (np.abs(((P[:, 0] / .0075) % 1) - .5) > .30) * .02
            y = np.maximum(np.interp(z, zb, yb).astype(F) + F(.0085), .222 + .10 * (1.19 - z) * (z > 1.12) + .007 * (z <= 1.12))
            sh = np.abs(P[:, 1] - y - .010 * i - .0045 * t * np.sin((P[:, 0] - x) * 130 / (1 + t) + i)) - F(.0062)
            out.append(smax(sh, end_d(P, i, x) + fr, .004))
        return np.minimum(*out)

    def cloth_(c, u, v):
        wv = np.sin(u * F(TAU / .0048)) * np.sin(v * F(TAU / .0048))
        col = T.cloth(c, RED, RED_LT, RED_DK, 2, 1.0) * (1 + .13 * wv)[:, None]
        uu, vv = u / F(.040), v / F(.040)
        off = np.floor(vv) % 2 * .5
        x, y = (uu + off) % 1 - .5, vv % 1 - .5
        rr, t = np.hypot(x, y), np.arctan2(x, y)
        col = mix(col, CREAM, np.maximum(step(.155, .125, rr), step(.036, .018, np.abs(rr - .235 - .018 * np.cos(t * 8)))) * (.85 + .1 * wv))
        x2 = (uu + off) % 1
        return mix(col, hexc("#E0A03C"), step(.060, .035, np.hypot(np.minimum(x2, 1 - x2), (vv + .5) % 1 - .5)) * .9)

    def paint(c):
        P = c.P
        a = ang(P)
        col = cloth_(c, a * .20, P[:, 2])
        d = np.where(P[:, 2] > 1.31, top(P) - P[:, 2], 9).astype(F)
        col = mix(col, hexc("#7A1E1C"), step(.012, .010, d) * .55)
        col = mix(col, CREAM, stitches(d - .0125, a * .20, .0085, .0012) * .9)
        return dict(col=T.grime(col, c, np.full(len(P), .12, F), hexc("#3A2418")), rough=.92)

    def ends_paint(c):
        P = c.P
        d = np.minimum(end_d(P, *ENDS[0]), end_d(P, *ENDS[1]))
        col = cloth_(c, P[:, 0], P[:, 2])
        lo = np.minimum(np.abs(P[:, 2] - 1.012), np.abs(P[:, 2] - 1.062))
        col = mix(col, CREAM, np.maximum(step(.0030, .0020, lo), stitches(d + .006, P[:, 2], .0085, .0011)) * .85)
        return dict(col=T.grime(col, c, np.full(len(P), .15, F), hexc("#3A2418")), rough=.92)

    def det(P):
        d = np.where(P[:, 2] > 1.31, top(P) - P[:, 2], 9).astype(F)
        return .0007 * np.sin(ang(P) * .20 * F(TAU / .0048)) * np.sin(P[:, 2] * F(TAU / .0048)) + .0008 * (fbm(P, 60, 2, 4) - .5) - .0012 * bell(d, .0125, .0025)
    av.add(Part("scarf", scarf, ((-.27, -.31, 1.15), (.27, .28, 1.49)), paint, 1350, det, "Head", .0044, uv=1.1))
    T.many(av, "roll", [(roll, paint), (knot, paint), (ends, ends_paint)], ((-.17, -.10, .95), (.17, .34, 1.24)), 930, None, .0044, detail=det, smooth=4)
    return av


def held(name, title, who, *what):
    """What a trader holds, on the bones of his hands. what: (old part, triangles, metres it moves to the longer arm's hand)."""
    av = Worn(name, title, 1024)
    o = Old(av, who)
    for n, tris, d in what:
        p, d = o[n], A(*d)
        av.add(Part(n, lambda P, p=p, d=d: p.sdf(P - d), (tuple(A(*p.box[0]) + d), tuple(A(*p.box[1]) + d)), lambda c, p=p, d=d: p.paint(like(c, c.P - d)), tris,
                    p.detail and (lambda P, p=p, d=d: p.detail(P - d)), p.bone, p.vox, p.uv, p.shade, p.brush, p.smooth, p.hide, p.cast))
    return av


LEFT, RIGHT = (.129, -.011, -.008), (-.073, -.006, -.002)                                           # from the old hands to those of the long arms


def extra_smuggler_prop():
    return held("Extra_SmugglerProp", "Köstekli Saat", "blackmarket", ("chain", 900, (0, 0, 0)))


# ================================================================================================ casino
def top_dealer():
    """White shirt with arm bands, burgundy waistcoat with gold piping, bow tie."""
    av = Worn("Top_Dealer", "Krupiye Yeleği")
    o = Old(av, "casino")
    fit = Fit(o, hang=.055, grow=.010)

    def sleeve(P):
        """Wide sleeve, gathered by a band round the upper arm."""
        x, q = X(P), base.axes(P)
        g = (.5 + .5 * np.sin(np.arctan2(q[:, 1], q[:, 2]) * 11 + 3 * vnoise(P, 14, 4))) ** 1.5
        d = base.long_sleeve(P, .0125, .55) + .011 * bell(x, .335, .012) - .0075 * g * (bell(x, .366, .020) + bell(x, .304, .018))
        return smax(d, .150 - x, .015)
    sh = take(av, o, fit, "shirt", 2700, clip_=lambda P, d: smax(smin(d, sleeve(P), .012), .700 - P[:, 2], .004))
    for n, t, r in (("vest", 1500, ()), ("piping", 1050, ()), ("bow", 620, True), ("chips", 260, True), ("badge", 110, True), ("strap", 170, ()), ("bangle", 230, ())):
        take(av, o, fit, n, t, r)
    sl = o["sleeves"].items
    T.many(av, "sleeves", [(lambda P: smax(np.abs(sh.sdf(P) - F(.0025)) - F(.0050), np.abs(X(P) - .335) - .0110, .002), sl[0][1])] + [soft(fit, *i) for i in sl[1:]], ((-.62, -.03, .92), (.62, .24, 1.19)), 850, None, .0038, cast=False)
    return av


def pants_dealer():
    av = Worn("Pants_Dealer", "Krupiye Pantolonu", loose=False)
    pants(av, Old(av, "casino", True), 4200)
    return av


def shoes_dealer():
    av = Worn("Shoes_Dealer", "Siyah Ayakkabı", 1024, loose=False)
    shoes(av, Old(av, "casino", True, dict(w=.080)))
    return av


def extra_dealer_face():
    """Dice earrings on the lobes of the shared head."""
    av = Worn("Extra_DealerFace", "Zar Küpe", 1024)
    p = Old(av, "casino")["earrings"]
    d = A(*LOBE) - A(.180, -.012, 1.352)
    side = lambda P: P - np.sign(P[:, :1]) * A(1, 0, 0) * d - A(0, 1, 1) * d
    av.add(Part("earrings", lambda P: p.sdf(side(P)), ((-.31, .0, 1.24), (.31, .13, 1.40)), lambda c: p.paint(like(c, side(c.P))), 700, None, "Head", .0020, uv=1.5, cast=False, hide=False))
    return av


def extra_dealer_prop():
    return held("Extra_DealerProp", "İskambil Destesi", "casino", ("deck", 260, LEFT), ("packet", 260, RIGHT))


# ================================================================================================ club
def top_club():
    """Pink and turquoise bomber jacket, open over a black shirt; chain with a star."""
    av = Worn("Top_Club", "Kulüp Ceketi")
    o = Old(av, "club")
    fit = Fit(o, hang=.045, grow=.010)
    take(av, o, fit, "jacket", 3300, clip_=sleeved(.52))
    for n, t, r in (("tee", 800, ()), ("ribs", 1250, ()), ("chain", 480, ()), ("pocket", 420, ()), ("zip", 130, True), ("bands", 240, ())):
        take(av, o, fit, n, t, r)
    return av


def pants_club():
    av = Worn("Pants_Club", "Kulüp Eşofmanı", loose=False)
    o = Old(av, "club", True)
    p, w = pants(av, o, 4200), o["opener"]                                                          # the bottle opener that hangs on his hip
    q, n = front(p.sdf, -.180, .610)
    d = q + n * F(.006) - front(o["trousers"].sdf, -.180, .610)[0]
    av.add(Part("opener", lambda P: w.sdf(P - d), (tuple(A(*w.box[0]) + d), tuple(A(*w.box[1]) + d)), lambda e: w.paint(like(e, e.P - d)), 300, None, "rigid", w.vox, uv=1.3, cast=False, hide=False))
    return av


def shoes_club():
    """Turquoise and pink trainers with a thick sole."""
    av = Worn("Shoes_Club", "Neon Spor Ayakkabı", 1024, loose=False)
    o = Old(av, "club", True)
    p, leg = o["shoes"], o["trousers"].sdf
    k = lambda z: np.interp(z, [.08, .15], [.843, .980]).astype(F)                                  # wider foot, the old ankle
    was = lambda P: np.stack([np.sign(P[:, 0]) * (.163 + (X(P) - .169) * k(P[:, 2])), P[:, 1], P[:, 2] / F(1.10)], 1).astype(F)
    av.add(Part("shoes", lambda P: smax(p.sdf(was(P)), leg(P) + np.interp(P[:, 2], [.140, .160], [-.50, .004]).astype(F), .003), ((-.30, -.21, -.01), (.30, .24, .22)), lambda c: p.paint(like(c, was(c.P))), 2400, lambda P: p.detail(was(P)), None, .0040, smooth=2, carry=False))
    return av


def extra_club_phones():
    """Headphones round the neck, their coiled cable into the breast pocket."""
    av = Worn("Extra_ClubPhones", "Boyun Kulaklığı", 1024)
    o = Old(av, "club")
    fit = Fit(o, hang=.045, grow=.010)
    cups, metal_, leather_ = [o["phones"].items[i] for i in (0, 1)], o["phones"].items[2], o["phones"].items[3]
    B = fit.to(kept(metal_[0], "BAND"))
    B = curve(B[::4], 8)                                                                                # the band, round again on the wider neck
    B[-1, 0] = 0
    padb = lambda P: smax(chain(mx(P), B, [.0165] * len(B)), .170 - P[:, 1], .006)
    T.many(av, "phones", [soft(fit, *c) for c in cups] + [(lambda P: chain(mx(P), B, [.0105] * len(B)), metal_[1]), (padb, lambda c: leather_[1](like(c, fit.back(c.P))))],
           ((-.29, -.24, 1.0), (.29, .34, 1.27)), 1650, "Spine2", .0032, cast=False, hide=False)
    take(av, o, fit, "cable", 600)
    return av


def extra_club_prop():
    return held("Extra_ClubProp", "Bardak ve Bez", "club", ("glass", 800, (0, 0, 0)), ("towel", 1300, RIGHT))


# ================================================================================================ drunkard
def top_captain():
    """Patched blue peacoat, open over a striped jersey; whistle."""
    av = Worn("Top_Captain", "Kaptan Kabanı")
    o = Old(av, "drunkard")
    fit = Fit(o, hem=1.10)
    take(av, o, fit, "jacket", 3900, clip_=sleeved(.55))
    for n, t, r in (("jersey", 1200, ()), ("lapels", 520, ()), ("collar", 480, ()), ("buttons", 360, True), ("pocket", 420, ()), ("whistle", 340, ())):
        take(av, o, fit, n, t, r)
    return av


def pants_captain():
    av = Worn("Pants_Captain", "Yamalı Kaptan Pantolonu", loose=False)
    pants(av, Old(av, "drunkard", True), 4300)
    return av


def shoes_captain():
    """Old brown laced shoes, muddy, with odd laces."""
    av = Worn("Shoes_Captain", "Eski Kaptan Ayakkabısı", 1024, loose=False)
    shoes(av, Old(av, "drunkard", True))
    return av


def extra_captain_prop():
    return held("Extra_CaptainProp", "Tahta Maşrapa", "drunkard", ("tankard", 1900, (0, 0, 0)))


# ================================================================================================ stoner
def top_hippie():
    """Tie-dye shirt under a fringed vest, necklaces, bracelets."""
    av = Worn("Top_Hippie", "Hippi Yeleği")
    o = Old(av, "stoner")
    fit = Fit(o, grow=.010)
    take(av, o, fit, "shirt", 2700, clip_=sleeved(.54))
    for n, t, r in (("vest", 1450, ()), ("yoke", 520, ()), ("pocket", 270, ()), ("pins", 160, True), ("beads", 850, ()), ("pouch", 230, True), ("bracelets", 480, ())):
        take(av, o, fit, n, t, r)
    return av


def pants_hippie():
    av = Worn("Pants_Hippie", "Hippi Pantolonu", loose=False)
    pants(av, Old(av, "stoner", True), 4300)
    return av


def shoes_hippie():
    av = Worn("Shoes_Hippie", "Çiçekli Ayakkabı", 1024, loose=False)
    shoes(av, Old(av, "stoner", True))
    return av


def extra_hippie_prop():
    return held("Extra_HippieProp", "Papatya", "stoner", ("daisy", 1300, (0, 0, 0)))


ITEMS = dict(Top_Smuggler=top_smuggler, Pants_Smuggler=pants_smuggler, Shoes_Smuggler=shoes_smuggler, Extra_SmugglerScarf=extra_smuggler_scarf, Extra_SmugglerProp=extra_smuggler_prop,
             Top_Dealer=top_dealer, Pants_Dealer=pants_dealer, Shoes_Dealer=shoes_dealer, Extra_DealerFace=extra_dealer_face, Extra_DealerProp=extra_dealer_prop,
             Top_Club=top_club, Pants_Club=pants_club, Shoes_Club=shoes_club, Extra_ClubPhones=extra_club_phones, Extra_ClubProp=extra_club_prop,
             Top_Captain=top_captain, Pants_Captain=pants_captain, Shoes_Captain=shoes_captain, Extra_CaptainProp=extra_captain_prop,
             Top_Hippie=top_hippie, Pants_Hippie=pants_hippie, Shoes_Hippie=shoes_hippie, Extra_HippieProp=extra_hippie_prop)

if __name__ == "__main__":
    run(ITEMS)
