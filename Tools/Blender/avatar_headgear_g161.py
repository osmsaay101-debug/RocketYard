"""
G-161: hats, glasses and small things for head and neck. Kit and rules: avatar_kit_g161.py (read its head first).
  blender -b --factory-startup -P Tools/Blender/avatar_headgear_g161.py -- <names, Hat_ Glasses_ Extra_ (a whole group) or all> [clay] [paint] [tex=512]
Hats are solid lumps in the frame of a Seat; whatever lies inside the bare head is thrown away. fits() prints how far the head stays under a hat.
The hats of the traders, the guards and Zargana are the approved ones (build_traders*_g50.py, build_guards_g54.py, build_keeper_g125.py, build_zargana_g63.py), refitted to this head.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_kit_g161 import *  # noqa: E402,F403
import build_traders_b_g50 as TB  # noqa: E402

LT, DK, THR = hexc("#EFECE6"), SEAM_, THREAD_                                                       # tinted cloth: lights, seams, thread
GOLD_M = (T.GOLD, T.GOLD_DK, T.GOLD_LT)
STEEL_M = (hexc("#9A9A98"), hexc("#4D4A46"), hexc("#E4E2DC"))
PALE_M = (hexc("#CFCCC6"), hexc("#75716B"), hexc("#FFFFFF"))                                         # metal that takes a tint
CREAM_, COAL_, DIRT_ = hexc("#DDD5C4"), hexc("#2A292D"), hexc("#5E4A34")
star = TB.star


# ================================================================================================ shared
class Gear(Avatar):
    """follow: shapes this part goes along with on top of its slot's own (earring: EarSize; match: MouthWide ...)."""
    def __init__(self, name, title, colours=(), npc=False, follow=(), tex=1024):
        super().__init__(name, tex)
        self.title, self.colours, self.npc, self.follow, self.bury = title, tuple(colours), npc, follow, .007

    def _mesh_part(self, p):
        V, T_ = super()._mesh_part(p)
        if p.bone == "Head":
            T_ = T_[(base.skull(V)[T_] > -self.bury).any(1)]                                              # nobody sees the inside of the head
        return V, T_

    def _shapes(self, *a):
        old = dict(WARPS)
        for n in self.follow:
            f, slots = old.get(n) or (OWN_SHAPES[n], ())
            WARPS[n] = (f, tuple(slots) + (self.slot,))
        try:
            return super()._shapes(*a)
        finally:
            WARPS.clear()
            WARPS.update(old)


class Seat:
    """A hat's own frame: x to his left, y back, z up from the band. tilt turns the hat on the head, off moves it (metres, frame of base.hat), k enlarges it."""
    def __init__(self, tilt=(0, 0, 0), k=1., off=(0, 0, 0)):
        self.R, self.k, self.o = rotm(*tilt), F(k), A(*off)

    def __call__(self, P):
        return ((base.hat(P) - self.o) @ self.R) / self.k

    def sdf(self, f):
        return lambda P: f(self(P)) * self.k

    def at(self, v):
        return HAT_C + HAT_TILT @ (self.o + self.R @ (A(*v) * self.k))

    def dir(self, v):
        return HAT_TILT @ (self.R @ A(*v))


def fits(name, sdf, gap=.0065):
    """Prints how deep the bare head lies under the hat at its tightest place (flattened hair needs `gap`) and where the hat's lower edge runs."""
    nz, na = 70, 73
    z, a = np.meshgrid(np.linspace(1.56, 1.7405, nz), np.linspace(-math.pi, math.pi, na), indexing="ij")
    z, a = z.ravel(), a.ravel()
    h = curve(HEAD, 6)
    rx, y0, y1 = (np.interp(z, h[:, 0], h[:, i]) for i in (1, 2, 3))
    P = np.stack([rx * np.sin(a), (y0 + y1) / 2 - (y1 - y0) / 2 * np.cos(a), z], 1).astype(F)
    d = sdf(P).reshape(nz, na)
    z = z.reshape(nz, na)
    edge = np.where(d < -.002, z, 9).min(0)
    d = np.where((z > edge + .014) & (base.skull(P).reshape(nz, na) > -.004), d, -9)
    i = int(d.argmax())
    m = na // 2
    print("[G161] %s: head %.1f mm under the hat at the tightest place %s; its edge on the skin: front %.3f, his right %.3f, left %.3f, back %.3f%s"
          % (name, -d.ravel()[i] * 1000, np.round(P[i], 3).tolist(), edge[m], edge[m // 2], edge[m + m // 2], edge[0], "" if d.max() < -gap else "   <<<<<< TOO TIGHT"), flush=True)


ang = lambda q: np.arctan2(q[:, 0], -q[:, 1])                                                       # 0 in front, + to his left
rad = lambda q: np.hypot(q[:, 0], q[:, 1])
_lin = lambda v: np.where(v < .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def dye(want, tone=1., grey=None):
    """The tint that makes a light grey surface (wool of this tone) look like `want`."""
    g = _lin(np.clip((GREY if grey is None else hexc(grey)) * F(tone), 0, 1))
    v = np.clip(_lin(hexc(want)) / g, 0, 1)
    v = np.where(v < .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
    return "#%02X%02X%02X" % tuple(int(round(float(x) * 255)) for x in v)


def around(r, z0, z1, y=0.):
    """Box round the head."""
    return ((-r, .037 + y - r, z0), (r, .037 + y + r, z1))


def dome(q, R=.2125, top=.165, fat=1.15, k=.045):
    """A round crown: straight at the band, closing over it."""
    return smax(rad(q) - F(R), ell(q, (0, 0, 0), (R * fat, R * fat, top)), k)


def gores(q, n, off=0.):
    """Distance to the nearest of n seams that run up to the middle of the crown; off turns them (0: one in front)."""
    w = ang(q) / TAU * n - off
    return ((w - np.round(w)) * rad(q) * TAU / n).astype(F)


def over(a, b, m):
    """Paint b on top of paint a where the mask is 1."""
    n = len(m)
    out = {}
    for k, w, e in (("col", 3, 0), ("rough", 1, .75), ("metal", 1, 0.), ("M", 3, 0.)):
        s = (n, 3) if w == 3 else (n,)
        x, y = (np.broadcast_to(np.asarray(r.get(k, e), F), s) for r in (a, b))
        out[k] = x + (y - x) * (m[:, None] if w == 3 else m)
    return out


def tint_metal(c, ch=0, seed=0, rough=.26):
    r = T.metal(c, *PALE_M, seed, rough)
    M = np.zeros(3, F)
    M[ch] = 1
    return dict(r, M=M)


def plain(col, light=None, rough=.6, metal=0.):
    return lambda c: dict(col=mix(np.broadcast_to(col, (len(c.P), 3)) * (.90 + .20 * vnoise(c.P, 60, 2))[:, None], col * 1.6 if light is None else light, np.clip(c.edge, 0, 1) * .5), rough=rough, metal=metal)


def weft(c, seed=0, dirt=.10, tone=1.0):
    """Tintable cloth like wool() of the kit, but without oil spots: on something as small as a hat they look like holes. Returns (colour, 0)."""
    P = c.P
    b, lt, dk = GREY * F(tone), hexc("#EFECE6") * F(min(tone, 1.05)), hexc("#77726B") * F(tone)
    col = T.cloth(c, b, lt, dk, seed, 1.35)
    col = mix(col, hexc("#F2EEE6") * F(min(tone, 1.05)), step(.52, .78, fbm(P, 5.5, 3, seed + 12)) * .22 * (.5 + .5 * np.clip(c.up + .4, 0, 1)))       # bleached on top
    col = mix(col, dk, step(.48, .28, fbm(P, 11, 3, seed + 14)) * .22)
    col = col * (1 + .13 * (vnoise(P, (760, 760, 130), seed + 1) + vnoise(P, (170, 170, 760), seed + 2) - 1))[:, None]                          # threads
    sc = step(.66, .84, vnoise(P @ rotm(25, 40, 10), (40, 40, 210), seed + 4)) * step(.52, .70, fbm(P, 10, 2, seed + 6))
    col = T.grime(mix(col, lt, sc * .45), c, np.full(len(P), dirt * .6, F), hexc("#8A7A66"), 22)
    return col, np.zeros(len(P), F)


def seam(col, d, al, dark=.45, off=.0055, thread=None, k=.75):
    """A sewn seam on cloth: the groove and a row of stitches on both sides."""
    col = mix(col, col * F(dark), step(.0030, .0008, np.abs(d)) * .85)
    return mix(col, THR if thread is None else thread, stitches(np.abs(d) - F(off), al, .0090, .0011) * k)


def stains(col, c, seed, amount=.25, tint=DIRT_):
    v = fbm(c.P, 13, 3, seed)
    return mix(col, tint, (step(.56, .72, v) + bell(v, .55, .012) * .8) * amount)


# ================================================================================================ hats for everybody
def hat_striped():
    """Zargana's cap. A: light stripes. B: dark stripes."""
    av = Gear("Hat_Striped", "Mahkûm Kepi", (dye("#DDD5C4", 1.15), dye("#2A292D")))
    S = Seat((0, -4, 0))
    TOP = .150

    def shape(q):
        x = q[:, 0] + .014 * np.clip(q[:, 2] / TOP, 0, 1)                                            # the crown leans to his right
        r, z = np.hypot(x, q[:, 1]), q[:, 2]
        d = r - np.interp(z, [-.02, .03, .10, TOP], [.2110, .2100, .1980, .1850]).astype(F)
        t = TOP - .0050 * bell(np.hypot(x - .03, q[:, 1] - .02), 0, .11) + .0035 * bell(r, .172, .010)
        d = smax(d, z - t, .016) - crumple(q, .0055, bell(z, .085, .04), (7, 7, 22), 31)
        d = smin(d, smax(np.abs(r - .2105) - .0055, np.abs(z - .012) - .021, .006), .003)            # band
        w = .082 * np.sqrt(np.clip(step(-.02, -.19, q[:, 1]), 0, 1))
        vz = z - .006 + .50 * (r - .210) + 1.6 * np.clip(r - .210, 0, 1) ** 2
        v = smax(smax(np.abs(vz) - .0085, r - .209 - w, .012), np.maximum(np.maximum(q[:, 1] + .01, .180 - r), np.abs(q[:, 0]) - .2145), .006)
        return smin(smax(d, -.012 - z, .006), v, .008)
    cap = S.sdf(shape)
    fits(av.short, cap)
    SN = [front(cap, x, z) for x, z in ((-.158, 1.692), (.150, 1.716))]
    snaps = lambda P: np.minimum.reduce([button(P, c + n * F(.001), n, .0095, .0038) for c, n in SN])

    def paint(c):
        P = c.P
        q = S(P)
        x = q[:, 0] + .014 * np.clip(q[:, 2] / TOP, 0, 1)
        r, u = np.hypot(x, q[:, 1]), np.arctan2(x, -q[:, 1]) * F(.20)
        z = q[:, 2] + .003 * (vnoise(P, 20, 4) - .5)
        lt = ((z > .036) & (z < .086)) | (z > .124)
        rt = step(.168, .164, r) * (z > .11)                                                        # on top: light ring, dark ring, light, dark middle
        lt = np.where(rt > .5, np.sin((np.hypot(x / 1.35, q[:, 1]) + .006) * TAU / .074) > .1, lt).astype(F)
        a, b = weft(c, 7, .12, 1.15)[0], weft(c, 8, .10)[0]
        th = vnoise(P, (760, 760, 130), 1) + vnoise(P, (170, 170, 760), 2) - 1
        col = mix(b, a, lt) * (1 + .12 * th)[:, None]
        own = np.zeros(len(P), F)
        for e in (.036, .086, .124):
            col = mix(col, col * .45, bell(z - e, 0, .0012) * .6 * (1 - rt))
            s = stitches(np.abs(z - e) - .0050, u, .0092, .0011) * .55 * (1 - rt)
            col, own = mix(col, hexc("#B7A888"), s), np.maximum(own, s)
        sm = np.where(q[:, 1] > 0, np.abs(x), 9)                                                    # seam at the back
        col = mix(col, col * .4, bell(sm, 0, .0016) * .7 * (1 - rt))
        col = T.grime(stains(col, c, 17, .22, hexc("#A98A62")), c, np.full(len(P), .06, F), hexc("#A08868"), 20)
        w = .082 * np.sqrt(np.clip(step(-.02, -.19, q[:, 1]), 0, 1))
        vis = step(.2165, .2195, r) * (z < .02)
        lc = mix(hexc("#2B2A2E") * (.75 + .5 * fbm(P, 22, 3, 5))[:, None], hexc("#77706C"), np.clip(c.edge * .8, 0, 1))
        lc = mix(lc, hexc("#A59A84"), stitches(np.abs(np.maximum(r - .209 - w, np.abs(q[:, 0]) - .2145) + .013) - .0004, u, .0092, .0012) * .8)
        return over(tinted(col, lt * (1 - own), (1 - lt) * (1 - own), rough=.9), dict(col=T.grime(lc, c, np.full(len(P), .10, F), DIRT_, 20), rough=.72), vis)

    def det(P):                                                                                     # cloth, but the visor is smooth: threads glitter there in the sun
        q = S(P)
        return twill(P) * (1 - .85 * step(.208, .2165, rad(q)) * (q[:, 1] < 0) * step(.030, .020, q[:, 2]))
    av.add(Part("cap", cap, around(.31, 1.52, 1.82, -.02), paint, 3000, det, "Head", .0044, smooth=2, uv=1.1))
    T.many(av, "snaps", [(snaps, lambda c: T.metal(c, hexc("#6A6660"), hexc("#26241F"), hexc("#B8B2A4"), 2, .4))], ((-.22, -.22, 1.64), (.22, .0, 1.76)), 160, "Head", .0022, cast=False, hide=False, uv=1.2)
    return av


def knit_uv(q, z0=-.01):
    """(round the head, up along the dome) in metres."""
    return ang(q) * F(.205), np.arctan2(q[:, 2] - F(z0), rad(q)) * F(.185)


def hat_beanie():
    """Knitted wool cap with a turned-up brim, darned on one side. A: cap. B: brim."""
    av = Gear("Hat_Beanie", "Örgü Bere", (dye("#35505A"), dye("#24343C")))
    S = Seat((-2, 2.5, 0))
    KN, KB = .0165, .0190

    def crown(q):
        d = smin(dome(q, .2130, .194, 1.10, .05), ell(q, (.012, .070, .105), (.145, .140, .098)), .06)                      # a little loose at the back
        d = d - crumple(q, .0060, bell(q[:, 2], .085, .035), (7, 7, 18), 12) + .0045 * bell(q[:, 2] - .15 * q[:, 1], .148, .010) * step(-.05, .08, q[:, 1])
        return smax(d, -.010 - q[:, 2], .006)

    def brim(q):
        a = ang(q)
        h = .037 + .003 * np.sin(a * 2 + 1) + .002 * np.sin(a * 5)
        d = smax(np.abs(rad(q) - .2205 - .0015 * np.sin(a * 3)) - .0125, np.abs(q[:, 2] - .013) - h, .017)
        return d - .0016 * np.abs(np.sin(a * F(.205 * math.pi / KB)))
    fits(av.short, S.sdf(crown))

    def darn(q):
        """A hole closed with crossing threads, on his left."""
        a, z = (ang(q) - .95) * .19, q[:, 2] - .092
        on = step(1.05, .92, np.hypot(a / .024, z / .019))
        return np.maximum(np.abs(np.sin(a * 620)) ** .7 * (np.sin(z * 620) > 0), np.abs(np.sin(z * 620)) ** .7 * (np.sin(a * 620) > 0)) * on, on

    def cap_h(P):
        q = S(P)
        u, v = knit_uv(q)
        t, on = darn(q)
        return mix(.0042 * T.yarn(P, u, v, KN), .0026 * t, on) + .0005 * vnoise(P, 480, 3)

    def cap_p(c):
        q = S(c.P)
        col = mix(GREY * .92, LT, step(.35, .75, fbm(c.P, 9, 3, 4)) * .45)
        col = mix(col * .36, col * 1.10, step(.0002, .0032, c.h)) * (.86 + .28 * vnoise(c.P, 480, 4))[:, None]
        fuzz = step(.90, .97, vnoise(c.P @ rotm(30, 20, 40), (400, 400, 110), 8))
        r = tinted(mix(col, LT, fuzz * .35), 1, rough=.95)
        t, on = darn(q)
        return over(r, dict(col=hexc("#B98A3C") * (.55 + .55 * t)[:, None], rough=.92), on)
    rib = lambda P: (lambda q: .0045 * np.abs(np.sin(ang(q) * F(.205 * math.pi / KB))) ** .7 + .0009 * np.sin((q[:, 2] + .3 * np.abs(((ang(q) * .205 / KB) % 1) - .5) * KB) * F(TAU / .0068)) + .0004 * vnoise(P, 480, 3))(S(P))

    def brim_p(c):
        col = mix(GREY * .92, LT, step(.35, .75, fbm(c.P, 9, 3, 6)) * .45)
        col = mix(col * .34, col * 1.08, step(.0006, .0044, c.h)) * (.86 + .28 * vnoise(c.P, 480, 4))[:, None]
        return tinted(T.grime(col, c, np.full(len(c.P), .04, F), hexc("#8A7A66")), 0, 1, rough=.95)
    av.add(Part("cap", S.sdf(crown), around(.27, 1.56, 1.83, .02), cap_p, 1700, cap_h, "Head", .0044, uv=1.05))
    av.add(Part("brim", S.sdf(brim), around(.26, 1.54, 1.70), brim_p, 1650, rib, "Head", .0036, uv=1.1))
    return av


def hat_baseball():
    """Six panels, a curved peak, a strap over a half moon at the back. A: crown. B: peak, button and underside."""
    av = Gear("Hat_Baseball", "Beyzbol Şapkası", (dye("#8E2B26"), dye("#23304A")))
    S = Seat((-2, 1.5, 3))
    PK = lambda q: (np.sqrt((q[:, 0] / .178) ** 2 + ((q[:, 1] + .120) / .232) ** 2) - 1) * F(.19)        # outline of the peak seen from above
    pz = lambda q: .001 - .24 * np.clip(-q[:, 1] - .19, -.05, 1) - 1.35 * q[:, 0] ** 2

    def crown(q):
        f = step(.06, -.12, q[:, 1])
        d = smax(rad(q) - .2130, ell(q, (0, -.010 * 1, 0), (.247, .250, .170)), .045) - .0045 * f * bell(q[:, 2], .095, .045)              # stiff front
        d = d + .0016 * step(.0040, .001, np.abs(gores(q, 6))) * (q[:, 2] > .012)
        d = d - .0050 * crumple(q, 1., (1 - f) * bell(q[:, 2], .07, .04), (6, 6, 18), 5) + .004 * bell(np.hypot(q[:, 0] + .09, q[:, 2] - .125), 0, .03) * f
        moon = np.maximum(np.maximum(np.hypot(q[:, 0], (q[:, 2] - .014) / .92) - .055, .014 - q[:, 2]), -q[:, 1])
        return smax(smax(d, -moon, .004), -.012 - q[:, 2], .005)

    def peak(q):
        d = smax(np.maximum(np.abs(q[:, 2] - pz(q)) - .0052, q[:, 1] + .10), PK(q), .005)
        return np.maximum(d, .195 - rad(q))
    knob = lambda q: ell(q, (0, -.010, .1655), (.0135, .0135, .0085))
    cap = S.sdf(crown)
    fits(av.short, lambda P: np.where((S(P)[:, 1] > .1) & (np.abs(S(P)[:, 0]) < .07) & (S(P)[:, 2] < .075), -9, cap(P)))

    def cap_p(c):
        q = S(c.P)
        col = weft(c, 3, .10)[0]
        g = np.where(q[:, 2] > .010, gores(q, 6), 9)
        col = seam(col, g, rad(q) + q[:, 2], off=.0062, thread=LT, k=.8)
        w = ang(q) / TAU * 6 - .5
        e = np.hypot((w - np.round(w)) * rad(q) * TAU / 6, (q[:, 2] - .112) * 1.25)                   # an eyelet in every panel
        e = np.where(np.abs(ang(q)) < 2.9, e, 9)
        col = mix(col, LT, bell(e, .0058, .0018) * .8)
        col = mix(col, hexc("#17120F"), step(.0040, .0028, e))
        col = mix(col, col * .55, bell(q[:, 2], .012, .0011) * .8)
        col = mix(col, LT, stitches(q[:, 2] - .0175, ang(q) * .21, .0090, .0011) * .7)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .35)
        moon = np.maximum(np.hypot(q[:, 0], (q[:, 2] - .014) / .92) - .055, -q[:, 1])
        col = mix(col, LT, stitches(moon - .0065, np.arctan2(q[:, 0], q[:, 2]) * .06, .0080, .0011) * (q[:, 2] > .015) * .8)
        col = mix(stains(col, c, 5, .12, hexc("#9A8468")), hexc("#D8CDB8"), bell(q[:, 2] + .006 * (vnoise(c.P, 16, 3) - .5), .036, .0045) * step(.4, .7, vnoise(c.P, 24, 5)) * .35)             # dried sweat
        r = tinted(col, 1, rough=.88)
        st = (q[:, 1] > .10) * (np.abs(q[:, 0]) < .078) * (q[:, 2] < .0135) * (moon < .02)                                                                   # plastic strap with its row of studs
        ho = np.hypot((q[:, 0] / .0125) % 1 - .5, q[:, 2] / .0125)
        pl = mix(hexc("#34323A") * (.9 + .2 * vnoise(c.P, 60, 2))[:, None], hexc("#77737C"), np.maximum(c.edge * .6, step(.30, .20, ho)))
        return over(r, dict(col=pl, rough=.42), st.astype(F))

    def cap_d(P):
        q = S(P)
        g = np.where(q[:, 2] > .010, gores(q, 6), 9)
        return .6 * twill(P) - .0010 * step(.0036, .001, np.abs(g)) + .0008 * stitches(np.abs(g) - .0062, rad(q) + q[:, 2], .0090) + .0010 * (fbm(P, 26, 3, 5) - .5)

    def peak_p(c):
        q = S(c.P)
        col = weft(c, 6, .10)[0]
        up = q[:, 2] > pz(q)
        for o in (.012, .024, .036, .048, .060):
            col = mix(col, LT, stitches(PK(q) + o, np.arctan2(q[:, 0], -q[:, 1] - .10) * .15, .0085, .0011) * .55)
            col = mix(col, col * .75, bell(PK(q) + o, 0, .0020) * .5)
        col = mix(col, LT, np.maximum(np.clip(c.edge, 0, 1) * .7 * step(.25, .7, fbm(c.P, 34, 3, 4)), 0))     # rubbed edge
        col = mix(col, col * .72, (1 - up) * .8)
        return tinted(stains(col, c, 8, .16, hexc("#9A8468")), 0, 1, rough=.86)
    pk_d = lambda P: .6 * twill(P) - .0009 * sum(bell(PK(S(P)) + o, 0, .0018) for o in (.012, .024, .036, .048, .060))
    av.add(Part("crown", cap, around(.26, 1.56, 1.82, -.01), cap_p, 1950, cap_d, "Head", .0042, uv=1.05))
    av.add(Part("peak", S.sdf(lambda q: np.minimum(peak(q), knob(q))), ((-.21, -.36, 1.52), (.21, .06, 1.80)), peak_p, 1350, pk_d, "Head", .0034, uv=1.1, cast=False))
    return av


def dots(u, v, s=.036):
    """(light rings and dots, small dots between them) of the black market trader's scarf."""
    uu, vv = u / F(s), v / F(s)
    o = np.floor(vv) % 2 * .5
    x, y = (uu + o) % 1 - .5, vv % 1 - .5
    r, t = np.hypot(x, y), np.arctan2(x, y)
    x2, y2 = (uu + o) % 1, (vv + .5) % 1 - .5
    return np.maximum(step(.155, .125, r), step(.036, .018, np.abs(r - .235 - .018 * np.cos(t * 8)))), step(.075, .045, np.hypot(np.minimum(x2, 1 - x2), y2))


def printed(c, u, v, seed=2, s=.036, dirt=.10):
    """Tinted cotton with the scarf's print: A cloth, B pattern."""
    wv = np.sin(u * F(TAU / .0048)) * np.sin(v * F(TAU / .0048))
    a, b = weft(c, seed, dirt)[0] * (1 + .10 * wv)[:, None], weft(c, seed + 1, .04, 1.15)[0] * (.94 + .06 * wv)[:, None]
    k, d = dots(u, v, s)
    k = np.maximum(k, d * .9)
    return mix(a, b, k), k


def hat_bandana():
    """A cloth tied tight round the head, knot and ends at the back. A: cloth. B: pattern."""
    av = Gear("Hat_Bandana", "Bandana", (dye("#A02C27"), dye("#EFE2C4", 1.15)))
    S = Seat((-4, 2, 0))
    HEM = lambda a: -.020 + .004 * step(1.6, 3.1, np.abs(a)) + .003 * np.sin(a * 3 + 1)

    def cloth_(P):
        q = S(P)
        a, z = ang(q), q[:, 2]
        d = smin(base.skull(P) - F(.0150), dome(q, .2085, .149, 1.08, .06), .03)
        for s, z0, k in ((1, .030, 1.), (-1, .040, .9), (1, .068, .8), (-1, .080, .7), (1, .104, .5)):                       # pulled towards the knot
            t = z - z0 * (1 - .75 * step(.4, 2.9, s * a)) - .012 * np.sin(a * 2)
            d = d - .0058 * k * T.fold(t, .0085) * step(.25, 1.0, s * a) * step(3.12, 2.6, s * a)
        d = d - crumple(P, .0045, step(1.7, 2.9, np.abs(a)) * step(.12, .02, z), (7, 7, 26), 8) - .0030 * vnoise(q, 14, 5)
        d = d - .0042 * bell(z, HEM(a) + .010, .0085)                                               # rolled edge
        return smax(d, HEM(a) - z, .006)
    KP = S.at((0, .2235, .004))
    KB_ = basis(S.dir((0, 1, .06)))
    kq = lambda P: (P - KP) @ KB_

    def knot(P):
        q = kq(P)
        d = ell(q, (0, .010, 0), (.021, .018, .018))
        d = smin(d, ell(mx(q), (.022, .004, .003), (.018, .013, .014)), .008)
        return d - .0035 * np.abs(np.sin(q[:, 0] * 190 + q[:, 2] * 120)) ** 1.5
    EN = [[(-.010, .014, -.012, .009), (-.026, .030, -.050, .017), (-.042, .034, -.098, .024), (-.046, .040, -.132, .015)], [(.012, .014, -.012, .009), (.034, .032, -.044, .016), (.060, .034, -.082, .023), (.072, .042, -.108, .014)]]
    ENDS = [curve(e, 4) for e in EN]

    def flat_(q, C, i):
        """(distance to the strip, along, across) of one loose end."""
        t = np.interp(q[:, 2], C[::-1, 2], np.linspace(1, 0, len(C))).astype(F)
        x, y, w = (np.interp(t, np.linspace(0, 1, len(C)), C[:, k]).astype(F) for k in (0, 1, 3))
        u = q[:, 0] - x
        n = q[:, 1] - y - .0050 * np.sin(u * 190 + i * 2) * t - .10 * np.abs(u)
        e = np.maximum(np.abs(u) - w, np.maximum(C[-1, 2] + .7 * np.abs(u) - q[:, 2], q[:, 2] - C[0, 2]))
        return smax(np.abs(n) - .0036, e, .002), e, u
    tails = lambda P: (lambda q: np.minimum(*[flat_(q, C, i)[0] for i, C in enumerate(ENDS)]))(kq(P))
    fits(av.short, cloth_)

    def paint(c):
        q = S(c.P)
        a, z = ang(q), q[:, 2]
        top = step(.090, .105, z)
        col, k = printed(c, a * .205, z)
        c2, k2 = printed(c, q[:, 0], q[:, 1] + .01)
        col, k = mix(col, c2, top), k + (k2 - k) * top
        h = z - HEM(a)
        col = mix(col, col * .62, bell(h, .0215, .0014) * .8)
        col = mix(col, LT, stitches(h - .0180, a * .205, .0088, .0011) * .8)
        return tinted(T.grime(col, c, np.full(len(z), .06, F), hexc("#8A6F56")), 1 - k, k, rough=.9)

    def end_p(c):
        q = kq(c.P)
        i = tails(c.P) < knot(c.P)
        col, k = printed(c, np.where(i, q[:, 0] + .3 * q[:, 2], q[:, 0] * 1.2), q[:, 2])
        e = np.minimum(*[np.abs(flat_(q, C, j)[1]) for j, C in enumerate(ENDS)])
        col = mix(col, LT, stitches(e - .005, q[:, 2], .0088, .0011) * i * .8)
        return tinted(col, 1 - k, k, rough=.9)
    weave = lambda P: .0004 * cloth_weave(P, 1300) + .0010 * (fbm(P, 50, 2, 4) - .5)
    av.add(Part("cloth", cloth_, around(.255, 1.53, 1.80), paint, 2100, weave, "Head", .0042, uv=1.05))
    T.many(av, "knot", [(knot, end_p), (tails, end_p)], (tuple(KP + A(-.10, -.05, -.17)), tuple(KP + A(.12, .08, .05))), 900, "Head", .0028, detail=weave, uv=1.15, hide=False)
    return av


def hat_bucket():
    """Bucket hat with a stitched brim. A: cloth. B: ribbon and underside."""
    av = Gear("Hat_Bucket", "Balıkçı Şapkası", (dye("#7C7350"), dye("#3F3A2E")))
    S = Seat((-3, -3, 0))
    R1 = lambda a: .288 + .004 * np.sin(a * 3 + 1) + .003 * np.sin(a * 5)
    drop = lambda a: .40 + .10 * step(.5, 1.7, np.abs(a)) - .06 * bell(a, 2.2, .5) + .05 * np.sin(a * 4 + 2)
    bz = lambda q, r: -.002 - drop(ang(q)) * np.clip(r - .212, 0, 1) - .6 * np.clip(r - .235, 0, 1) ** 2

    def hat(q):
        r, z = rad(q), q[:, 2]
        side = r - (.2150 - .185 * np.clip(z, 0, .2)) - .0040 * vnoise(q, 13, 6)
        d = smax(side, z - .160 + .8 * r * r, .026) - crumple(q, .0060, bell(z, .075, .035), (6, 6, 20), 4)
        d = smin(d, np.hypot(side + .0035, z - .130) - .0040, .003)                                    # piped edge of the lid
        d = smax(d, -.012 - z, .004)
        b = smax(np.maximum(np.abs(z - bz(q, r)) - .0052, .19 - r), r - R1(ang(q)), .005)
        return smin(d, b, .010)
    f = S.sdf(hat)
    fits(av.short, f)
    rib = S.sdf(lambda q: smax(np.abs(rad(q) - (.2185 - .185 * np.clip(q[:, 2], 0, .2))) - .0030, np.abs(q[:, 2] - .026) - .0145, .002))

    def paint(c):
        q = S(c.P)
        r, a, z = rad(q), ang(q), q[:, 2]
        col = weft(c, 12, .12)[0]
        br = (r > .222) & (z < .02)
        under = br & (z < bz(q, r))
        for i in range(6):
            o = .012 + i * .0115
            s = (r - R1(a) + o)
            col = mix(col, LT, stitches(s, a * .26, .0088, .0011) * br * .7)
            col = mix(col, col * .70, bell(s, 0, .0028) * br * .5)
        g = np.where(~br & (z > .02) & (z < .125), np.abs(np.abs(q[:, 0]) - .0) + 9 * (np.abs(q[:, 1]) < .1), 9)
        col = seam(col, g, z, thread=LT)
        col = np.where(((z > .132) & (r < .172))[:, None], mix(col, LT, stitches(r - .166, a * .165, .0088, .0011) * .7), col)
        e = np.hypot((np.abs(np.abs(a) - 1.45) - .085) * .20, z - .085)                               # two eyelets on each side
        met = bell(e, .0060, .0022)
        r_ = tinted(stains(mix(col, LT, np.clip(c.edge, 0, 1) * .4), c, 21, .14, hexc("#8E7C5E")), 1 - under, under, rough=.9)
        r_ = over(r_, T.metal(c, *STEEL_M, 2, .4), step(.0085, .0070, e) * ~br)
        return over(r_, dict(col=hexc("#120E0B")), step(.0042, .0032, e) * ~br)

    def rib_p(c):
        q = S(c.P)
        col = weft(c, 5, .10)[0] * (.92 + .10 * np.sin(q[:, 2] * F(TAU / .0036)))[:, None]
        return tinted(mix(col, LT, stitches(np.abs(q[:, 2] - .026) - .0110, ang(q) * .21, .0088, .0011) * .6), 0, 1, rough=.8)

    def det(P):
        q = S(P)
        br = (rad(q) > .222) & (q[:, 2] < .02)
        return twill(P) - .0013 * sum(bell(rad(q) - R1(ang(q)) + .012 + i * .0115, 0, .0022) for i in range(6)) * br
    av.add(Part("hat", f, around(.31, 1.50, 1.81), paint, 2900, det, "Head", .0044, uv=1.05))
    av.add(Part("ribbon", rib, around(.24, 1.59, 1.68), rib_p, 460, None, "Head", .0032, uv=1.0, cast=False))
    return av


def hat_straw():
    """Plaited straw hat, frayed at the edge. A: ribbon. B: straw."""
    av = Gear("Hat_Straw", "Hasır Şapka", (dye("#8A2F26"), dye("#E8B877", 1.08)))
    S = Seat((-4, 3, 0))
    PT = .0125
    R1 = lambda a: .338 + .005 * np.sin(a * 5 + 1) - .020 * bell(a, 2.0, .05) - .012 * bell(a, -.75, .04)
    bz = lambda q, r: .030 * step(.24, .345, r) * np.cos(2 * ang(q) + math.pi) * .9 - .020 * step(.23, .34, r) * np.cos(ang(q)) - .012 * step(.21, .34, r) + .004 * np.sin(ang(q) * 7) * step(.27, .34, r)

    def crown(q):
        z = q[:, 2]
        d = smax(rad(q) - (.2135 - .10 * np.clip(z, 0, .2)), z - .180 - .05 * q[:, 1], .055)
        d = smax(d, -ell(q, (0, -.01, .232), (.050, .150, .070)), .040)                                # crease
        d = smax(d, -ell(mx(q), (.158, -.130, .150), (.050, .065, .060)), .035)
        return smax(d - .0035 * vnoise(q, 12, 5), -.010 - z, .004)

    def straw(q):
        r, z = rad(q), q[:, 2]
        b = smax(np.maximum(np.abs(z - bz(q, r)) - .0052, .19 - r), r - R1(ang(q)), .004)
        return smin(b, crown(q), .014)
    rnd = np.random.default_rng(4)
    ST_ = []
    for i in range(46):                                                                             # loose stalks along the edge
        a = rnd.uniform(-math.pi, math.pi) if i < 30 else rnd.choice([2.0, -.75]) + rnd.uniform(-.09, .09)
        r0 = float(R1(np.array([a]))[0]) - .010
        ln, tw = rnd.uniform(.014, .036), rnd.uniform(-.5, .5)
        p = A(math.sin(a) * r0, -math.cos(a) * r0, 0)
        p[2] = float(bz(p[None], np.array([r0]))[0]) + rnd.uniform(-.003, .003)
        e = p + A(math.sin(a + tw) * ln, -math.cos(a + tw) * ln, rnd.uniform(-.008, .008))
        ST_.append((S.at(p), S.at(e)))

    def stalks(P):
        d = np.full(len(P), 9, F)
        for p, e in ST_:
            m = norm(P - (p + e) / 2) < .035
            if m.any():
                d[m] = np.minimum(d[m], cone(P[m], p, e, .0019, .0014))
        return d
    f = S.sdf(straw)
    fits(av.short, f)
    rib = S.sdf(lambda q: smax(np.abs(rad(q) - (.2180 - .10 * np.clip(q[:, 2], 0, .2))) - .0034, np.abs(q[:, 2] - .034) - .020 - .002 * np.sin(ang(q) * 6), .003))

    def plait(P):
        """(relief 0..1, number of the plait) of the braids that run round and round."""
        q = S(P)
        r, z, a = rad(q), q[:, 2], ang(q)
        br = (r > .222) & (z < .03)
        v = np.where(br, r, .5 + np.where(r > .15, z + .10 * step(.19, .14, r), .29 - r * .9))
        u = a * np.where(br, .28, np.where(r > .15, .21, .09))
        v = v + u * F(PT / 1.6) * 0
        n, t = np.floor(v / PT), np.abs((v / PT) % 1 - .5) * 2
        leg = np.abs(np.sin(math.pi * (u / .0145 + .60 * t + .5 * (n % 2))))
        return np.sqrt(np.clip(1 - t ** 2.6, 0, 1)) * (.55 + .45 * leg ** .6), n, leg

    def paint(c):
        h, n, leg = plait(c.P)
        v = vnoise(np.stack([n * .37, ang(S(c.P)) * 9, 0 * n], 1), 1., 3)
        col = mix(GREY * 1.02, LT, step(.3, .8, v) * .7) * (.86 + .22 * vnoise(c.P, 420, 5))[:, None]
        col = mix(col * A(.50, .42, .36), col, step(.25, .72, h))
        col = mix(col, hexc("#8C6A3C"), step(.70, .86, fbm(c.P, 12, 3, 9)) * .30)
        q = S(c.P)
        sw = bell(q[:, 2] + .006 * (vnoise(c.P, 15, 2) - .5), .062, .006) * (rad(q) < .222) * .35
        return tinted(mix(col, hexc("#7A5A34"), sw), 0, 1, rough=.72)

    def rib_p(c):
        q = S(c.P)
        col = weft(c, 5, .10)[0] * (.90 + .12 * np.sin(ang(q) * F(.21 * TAU / .0042)))[:, None]
        return tinted(mix(col, col * .6, bell(np.abs(q[:, 2] - .034), .0170, .0012) * .7), 1, rough=.62)
    knot_at = S.at((.2140, .030, .034))
    kb = basis(S.dir((1, .14, 0)))
    bow = lambda P: (lambda q: np.minimum(smax(box(q, (0, .003, 0), (.0075, .0062, .0225), .004), -9 - q[:, 0], .001), np.minimum(*[smax(np.abs(q[:, 1] - .0040 - .10 * np.abs(q[:, 0]) - .0030 * np.sin(q[:, 2] * 200)) - .0026, polygon(q[:, [0, 2]], pts), .002) for pts in
                                               ([(0, .016), (.050, .021), (.041, .003), (.052, -.013), (0, -.012)], [(0, .012), (-.044, .008), (-.036, -.010), (-.047, -.027), (0, -.016)])])))((P - knot_at) @ kb)
    av.add(Part("straw", f, around(.375, 1.50, 1.84), paint, 2250, lambda P: .0026 * plait(P)[0], "Head", .0048, uv=1.0))
    T.many(av, "stalks", [(stalks, lambda c: tinted(GREY * (.8 + .4 * vnoise(c.P, 90, 3))[:, None], 0, 1, rough=.75))], around(.39, 1.50, 1.68), 500, "Head", .0022, cast=False, hide=False, uv=.8)
    T.many(av, "ribbon", [(rib, rib_p), (bow, rib_p)], around(.26, 1.58, 1.71), 560, "Head", .0030, cast=False, uv=1.05, hide=False)
    return av


def tufts(u, v, w=.036, l=.056, seed=0):
    """(height 0..1, shade 0..1) of fur: scattered tufts, each a tapering lock with hairs that run to its tip; they fall to all sides, mostly downwards (-v)."""
    gu, gv = F(w * .80), F(l * .36)
    iu, iv = np.floor(u / gu), np.floor(v / gv)
    best, shade = np.full(len(u), .08, F), np.full(len(u), .3, F)
    rnd = lambda a, b, k: (np.sin(a * 127.1 + b * 311.7 + k * 74.7 + seed * 13.3) * 43758.547) % 1
    for j in range(-1, 5):
        for i in range(-2, 3):
            a, b = iu + i, iv + j
            x0, y0 = (a + .5 + .9 * (rnd(a, b, 1) - .5)) * gu, (b + .5 + .9 * (rnd(a, b, 2) - .5)) * gv
            t = .55 * (rnd(a, b, 3) - .5) + .42 * np.sin(x0 * 17 + 1.5 * np.sin(y0 * 30))
            L, W = l * (.70 + .55 * rnd(a, b, 4)), w * (.46 + .22 * rnd(a, b, 5))
            x, y = u - x0, y0 - v
            x = x - .5 * t * np.clip(y, 0, None) ** 2 / L                                            # each lock curls a little
            s_ = (y * np.cos(t) + x * np.sin(t)) / L
            c_ = (x * np.cos(t) - y * np.sin(t)) / W
            k = np.clip(s_, 0, 1)
            half = np.sqrt(np.clip(k * 5, 0, 1)) * (1 - k ** 2.2) + 1e-3
            q = np.abs(c_) / half
            hair = .90 + .10 * np.cos(c_ / half * 11 + rnd(a, b, 6) * 6)
            h = np.where((q < 1) & (s_ > 0) & (s_ < 1), np.sqrt(np.clip(1 - q * q, 0, 1)) * (.30 + .60 * k) * hair + .10 * rnd(a, b, 7), 0)
            m = h > best
            best = np.where(m, h, best)
            shade = np.where(m, .30 * rnd(a, b, 8) + .70 * k, shade)
    return best.astype(F), shade.astype(F)


def hat_ushanka():
    """Fur hat, ear flaps tied up on top. A: cloth. B: fur."""
    av = Gear("Hat_Ushanka", "Kürk Kalpak", (dye("#4B3A2E"), dye("#8A6B4A")))
    S = Seat((-4, 0, 0))

    def uv(q):
        a = ang(q)
        return (a * .235).astype(F), (q[:, 2] + .012 * np.sin(a * 6) + .25 * np.abs(np.abs(a) - .8) * .05).astype(F)

    def crown(q):
        d = smax(rad(q) - .2100, ell(q, (0, 0, 0), (.246, .246, .184)), .045)
        d = d + .0040 * step(.007, .001, np.abs(gores(q, 4, .5))) * (q[:, 2] > .06) - .004 * vnoise(q, 14, 3)
        return smax(d, -.010 - q[:, 2], .004)

    def fur_(q):
        a, z, r = ang(q), q[:, 2], rad(q)
        u, v = uv(q)
        ft = np.abs(a) < .86
        t = tufts(u, v, seed=2)[0]
        lean = np.where(ft, .010 + .10 * np.clip(z, 0, .2), .004 + .02 * np.clip(z, 0, .2))
        m = r - .2240 - lean                                                                         # middle of the pelt
        top = np.where(ft, .110 - .026 * (a / .86) ** 4, .114 - .020 * step(2.3, 3.0, np.abs(a)) - .012 * bell(np.abs(a), .95, .15)) + .006 * (t - .5)
        d = smax(np.abs(m) - .0155 - .0120 * (t - .45), np.maximum(z - top, -.020 - z), .024)
        return smax(d, .010 * 1 - np.abs(np.abs(a) - .86) * .22 + .004 * vnoise(q, 40, 6), .012)         # the front piece is cut free from the ear flaps
    f = lambda q: np.minimum(crown(q), fur_(q))
    fits(av.short, S.sdf(crown))
    TOP = curve([(-.205, .010, .108), (-.150, .004, .158), (-.075, 0, .180), (0, -.004, .189), (.075, 0, .180), (.150, .004, .158), (.205, .010, .108)], 4)
    CO = np.array([S.at(p) for p in TOP], F)
    KP = S.at((0, -.004, .196))

    def lace(P):
        d = T.cord(P, CO, .0050, .014, 2)
        q = (P - KP) @ HAT_TILT
        m = mx(q)
        d = np.minimum(d, ell(q, (0, 0, 0), (.011, .010, .009)))
        d = np.minimum(d, chain(m, curve([(.004, 0, 0), (.030, -.020, .010), (.052, -.024, .004), (.034, -.004, -.001), (.004, 0, 0)], 4), [.0044] * 17))
        return np.minimum(d, chain(m, curve([(.004, .0, 0), (.020, .026, .002), (.034, .052, -.008), (.040, .072, -.020)], 4), [.0044] * 13))

    def fur_p(c):
        q = S(c.P)
        u, v = uv(q)
        h, sh = tufts(u, v, seed=2)
        s = strands(u + .25 * v, v, 7, 210, .10)
        col = mix(GREY * .74, LT, step(.25, 1.0, sh)) * (.84 + .22 * s)[:, None]
        col = mix(col * .72, col, step(.12, .50, h))
        col = mix(col, GREY * .80, step(.50, .75, fbm(c.P, 9, 3, 5)) * .30)
        return tinted(col, 0, 1, rough=.88)

    def crown_p(c):
        q = S(c.P)
        col = weft(c, 9, .10)[0]
        g = np.where(q[:, 2] > .05, gores(q, 4, .5), 9)
        return tinted(seam(col, g, rad(q), off=.0070), 1, rough=.82)
    fur_h = lambda P: (lambda q: .0034 * tufts(*uv(q), seed=2)[0] + .0010 * strands(uv(q)[0] + .25 * uv(q)[1], uv(q)[1], 7, 210, .10))(S(P))
    av.add(Part("crown", S.sdf(crown), around(.24, 1.58, 1.83), crown_p, 700, lambda P: twill(P), "Head", .0050, uv=.9))
    av.add(Part("fur", S.sdf(fur_), around(.30, 1.55, 1.77), fur_p, 2350, fur_h, "Head", .0042, uv=1.1))
    T.many(av, "lace", [(lace, lambda c: dict(col=hexc("#B9A27C") * (.75 + .4 * vnoise(c.P, 220, 3))[:, None], rough=.85))], around(.24, 1.68, 1.85), 340, "Head", .0024, cast=False, hide=False, uv=.9)
    return av


def hat_hardhat():
    """Miner's helmet: ridges, a short peak, scratches. A: shell."""
    av = Gear("Hat_HardHat", "Madenci Bareti", (dye("#E0A21E", 1.12),))
    S = Seat((-2, 0, 0))
    R1 = lambda a: .2440 + .052 * step(1.05, .25, np.abs(a)) + .006 * step(2.4, 3.1, np.abs(a))
    bz = lambda q, r: -.004 - .30 * np.clip(r - .226, 0, 1) - .5 * q[:, 0] ** 2 * step(0, -.2, q[:, 1])

    def shell(q):
        r, z = rad(q), q[:, 2]
        d = smax(r - .2230 - .010 * step(.03, -.01, z), ell(q, (0, .004, 0), (.258, .268, .180)), .045)
        x = np.abs(q[:, 0])
        up = step(.075, .115, z)
        d = d - .0075 * step(.027, .016, x) * up - .0050 * step(.012, .005, np.abs(x - .074 + .05 * np.clip(q[:, 1], -.2, .2) ** 2 / .04 * .2)) * up
        dent = bell(norm(q - A(.150, -.120, .085)), 0, .030)
        d = smax(d + .0070 * dent, -.012 - z, .004)
        b = smax(np.maximum(np.abs(z - bz(q, r)) - .0050, .20 - r), r - R1(ang(q)), .004)
        lip = np.hypot(r - R1(ang(q)) + .002, z - bz(q, r)) - .0078
        return smin(smin(d, b, .012), lip, .004)
    f = S.sdf(shell)
    fits(av.short, f)
    rv = [(S.at((math.sin(a) * .2255, -math.cos(a) * .2255, .034)), S.dir((math.sin(a), -math.cos(a), .10))) for a in (-1.35, 1.35, -2.35, 2.35)]
    rivets = lambda P: np.minimum.reduce([ell((P - p) @ basis(n), (0, .001, 0), (.0095, .0050, .0095)) for p, n in rv])

    def tape_d(q):
        """A strip of cloth tape over a crack, on his right."""
        U = np.stack([(ang(q) + 1.25) * .22, q[:, 2] - .080], 1) @ np.array([[.93, .37], [-.37, .93]], F)
        return np.maximum(np.abs(U[:, 0]) - .047 - .002 * np.sin(U[:, 1] * 900), np.abs(U[:, 1]) - .0165), U

    def paint(c):
        q = S(c.P)
        col = mix(GREY * 1.12, LT, step(.4, .8, fbm(c.P, 8, 3, 3)) * .4)
        scr = step(.86, .95, vnoise(c.P @ rotm(30, 10, 25), (240, 26, 60), 3)) * step(.45, .65, fbm(c.P, 16, 2, 5)) + step(.90, .97, vnoise(c.P @ rotm(-20, 35, -50), (24, 260, 80), 4)) * step(.5, .7, fbm(c.P, 14, 2, 8))
        col = mix(col, GREY * .62, np.clip(scr, 0, 1) * .55)
        r = tinted(col, 1, rough=np.clip(.40 + .25 * scr + .18 * step(.4, .7, fbm(c.P, 20, 3, 6)), 0, 1))
        chip = step(.60, .66, c.edge * .55 + .62 * vnoise(c.P, 85, 7) * step(.15, .5, c.edge) + .12 * vnoise(c.P, 260, 2))
        r = over(r, dict(col=hexc("#C9C0AE") * (.8 + .3 * vnoise(c.P, 200, 3))[:, None], rough=.7), chip * .9)
        soot = step(.52, .78, fbm(c.P, 7, 4, 11)) * .26 + .22 * step(.04, -.01, q[:, 2]) + .50 * (1 - c.ao)
        r = over(r, dict(col=hexc("#453A30"), rough=.85), np.clip(soot, 0, .50))
        d, U = tape_d(q)
        tp = hexc("#8F8B84") * (.88 + .10 * np.sin(U[:, 0] * 1500) * np.sin(U[:, 1] * 1500) + .16 * (vnoise(c.P, 40, 5) - .5))[:, None]
        tp = mix(tp, hexc("#55504A"), bell(d, -.001, .003) * .7)
        return over(r, dict(col=tp, rough=.7), step(.0006, -.0006, d))
    det = lambda P: .0005 * (fbm(P, 60, 3, 2) - .5) + .0016 * step(.0012, -.0012, tape_d(S(P))[0]) + .0009 * crumple(P, 1., step(.002, -.002, tape_d(S(P))[0]), (60, 60, 30), 3)
    av.add(Part("shell", f, around(.32, 1.55, 1.83, -.02), paint, 3100, det, "Head", .0044, uv=1.05))
    T.many(av, "rivets", [(rivets, lambda c: T.metal(c, *STEEL_M, 3, .42))], around(.25, 1.61, 1.69), 240, "Head", .0024, cast=False, hide=False, uv=1.)
    return av


# ================================================================================================ the traders' hats
def hat_fedora():
    """The mafia trader's felt hat. A: felt. B: ribbon."""
    av = Gear("Hat_Fedora", "Fötr Şapka", (dye("#2D2F3B", .92), dye("#7E1E2A")))
    S = Seat((-4.5, -6, 0), 1.035, (0, -.004, .014))
    rim = lambda q: np.hypot(q[:, 0] / .96, q[:, 1])
    cr = lambda q: np.hypot(q[:, 0] / .985, q[:, 1])

    def shape(q):
        r, a = rim(q), ang(q)
        bz = .024 * np.cos(2 * a + math.pi) * step(.19, .30, r) + .010 * step(.27, .305, r) - .012 * step(.21, .3, r) * np.cos(a) ** 3 * (np.cos(a) > 0)
        brim = smax(np.abs(q[:, 2] - bz) - .0048 - .0016 * step(.2925, .2945, r), r - .306, .004)      # bound edge
        crown = smax(cr(q) - (.208 - .16 * np.clip(q[:, 2], 0, .3)), q[:, 2] - .205 - .10 * q[:, 1], .070)
        crown = smax(crown, -(q[:, 2] + .012), .01)
        crown = smax(crown, -ell(q, (0, .01, .235), (.040, .165, .080)), .040)                       # crease on the top
        crown = smax(crown, -ell(mx(q), (.156, -.138, .165), (.058, .075, .075)), .036)               # pinches
        crown = crown + .0045 * bell(q[:, 2] + .4 * q[:, 0], .115, .010) * bell(a, -1.3, .5) - .003 * vnoise(q, 16, 5)          # a dent, soft felt
        return smin(np.maximum(brim, .17 - r), crown, .014)

    def band(q):
        z = q[:, 2]
        d = smax(cr(q) - (.2135 - .16 * np.clip(z, 0, .3)), np.abs(z - .036) - .023, .002)
        d = np.maximum(d, .190 - cr(q))
        w = np.abs(np.arctan2(q[:, 1] + .03, q[:, 0]) * .195)                                         # flat bow on his left
        loops = smax(np.abs(cr(q) - (.2215 - .16 * np.clip(z, 0, .3)) - .004 * np.sin(np.clip(w / .046, 0, 1) * math.pi)) - .0034, np.maximum(w - .046 - .006 * np.cos((z - .036) * 180), np.abs(z - .036) - .019 - .06 * w), .002)
        kn_ = smax(np.maximum(cr(q) - (.2305 - .16 * np.clip(z, 0, .3)), .20 - cr(q)), np.maximum(w - .0085, np.abs(z - .036) - .025), .004)
        return np.minimum(d, np.where(q[:, 0] > 0, np.minimum(loops, kn_), 9))
    f = S.sdf(shape)
    fits(av.short, f)
    Q = T.quill(S.at((.172, -.128, .038)), S.at((.186, .000, .150)), S.dir((.87, -.42, .25)), .0165, ("#C9B79A", "#5A3A28", "#2F5F6A"))

    def felt(c):
        q, P = S(c.P), c.P
        r = rim(q)
        col = GREY * .92 * (1 + .22 * (fbm(P, (30, 30, 12), 3, 8) - .5) + .34 * (vnoise(P, 480, 2) - .5))[:, None]
        col = mix(col, LT, np.clip(c.edge * 1.2, 0, 1) * .45)
        dust = step(.74, .90, fbm(P, (70, 70, 25), 3, 12)) * step(-.1, .6, c.up) * .35
        o = tinted(mix(col, LT, stitches(r - .2885, ang(q) * .29, .0085, .0009) * .5), 1, rough=.95)
        o = over(o, dict(col=hexc("#8A8A8C"), rough=.95), dust * .6)
        bd = step(.2915, .2935, r)
        rb = weft(c, 4, .04)[0] * (.62 + .3 * step(.4, .6, .5 + .5 * np.sin(ang(q) * 520)))[:, None]
        return over(o, tinted(rb, 0, 1, rough=.55), bd)

    def band_p(c):
        col = GREY * (.92 + .25 * np.clip(c.h / .0004, -1, 1) * .5 + .2 * (fbm(c.P, 20, 2, 3) - .5))[:, None]
        return tinted(mix(col, LT, np.clip(c.edge, 0, 1) * .5), 0, 1, rough=.45)
    felt_h = lambda P: .0007 * fbm(P, 90, 3, 4) + .00035 * vnoise(P, 520, 6)
    band_h = lambda P: (lambda q: .0004 * np.sin(np.arctan2(q[:, 1], q[:, 0]) * .2 * TAU / .0036) - .0010 * bell(np.abs(q[:, 2] - .036), .0195, .0010))(S(P))
    av.add(Part("felt", f, around(.345, 1.52, 1.87), felt, 2350, felt_h, "Head", .0048, uv=1.0))
    av.add(Part("band", S.sdf(band), around(.265, 1.58, 1.74), band_p, 800, band_h, "Head", .0032, cast=False, uv=1.1))
    T.many(av, "feather", [(Q.sdf, Q.paint)], (tuple(np.minimum(Q.p, Q.p + Q.d * Q.L) - .035), tuple(np.maximum(Q.p, Q.p + Q.d * Q.L) + .035)), 250, "Head", .0021, uv=1.4, cast=False, hide=False)
    return av


def hat_captain():
    """The drunkard's captain's cap. A: white cloth. B: the band."""
    av = Gear("Hat_Captain", "Kaptan Şapkası", (dye("#DDD5C2", 1.17), dye("#1E2A40")))
    S = Seat((-4, -9, 3), 1.055, (.004, -.004, .016))

    def wedge(a, r):
        w = np.zeros(len(a), F)
        for a0, wd in ((-2.4, .10), (-1.5, .08), (-.6, .09), (.35, .07), (1.1, .10), (2.0, .09), (2.8, .08)):
            w = w + bell(a, a0, wd)
        return w * step(.12, .19, r)

    def cap(q):
        r, a = rad(q), ang(q)
        bnd = smax(r - .2020, np.abs(q[:, 2] - .010) - .040, .006)
        top = ell(q, (0, .012, .080), (.240, .250, .060)) - .004 * np.sin(a * 5 + 1) * step(.10, .2, r) - .006 * vnoise(q, 22, 3)
        top = top - .0050 * wedge(a, r)                                                              # pulled pleats at the band
        return smin(bnd, top, .010) - .0028 * bell(np.abs(q[:, 2] - .083 + .02 * np.sin(a)), 0, .0030) * step(.21, .225, r)              # piping

    def peak(q):
        r = np.hypot(q[:, 0] / 1.05, q[:, 1] + .055)
        zs = -.012 - .36 * np.clip(-q[:, 1] - .16, -.05, 1) - 1.2 * np.clip(np.abs(q[:, 0]) - .05, 0, 1) ** 2
        return np.maximum(smax(np.maximum(np.abs(q[:, 2] - zs) - .0046 - .0018 * step(.212, .2145, r), q[:, 1] + .115), r - .222, .003), .175 - rad(q))
    aq = lambda P: S(P) - A(0, -.209, .025)

    def anchor(P):
        q = aq(P)
        x, z = q[:, 0] / .042, q[:, 2] / .042
        r, t = np.hypot(x, z), np.arctan2(x, -z)
        an = T.anchor2(x / .66, z / .66) * .66
        fr = (t * 22 / TAU * 1.0) % 1 - .5                                                           # wreath of leaves round it
        lf = np.hypot((r - .84) / .17, (fr - .5 * (r - .84)) / .40) - 1
        h = .0038 + .0026 * step(.04, -.05, an) + .0020 * step(.15, -.25, lf) * (r > .66) + .0008 * bell(r, .665, .02)
        return smax((r - .99 - .035 * np.cos(t * 22)) * .042, np.abs(q[:, 1]) - h, .0014)

    def anchor_p(c):
        q = aq(c.P)
        x, z = q[:, 0] / .042, q[:, 2] / .042
        m = T.metal(c)
        up = np.maximum(step(.05, -.02, T.anchor2(x / .66, z / .66) * .66), step(.62, .68, np.hypot(x, z)))
        return dict(m, col=mix(hexc("#1E2A40"), m["col"], up), metal=m["metal"] * up)
    GC = np.array([S.at((.208 * math.sin(a), -.208 * math.cos(a) - .004 * math.cos(a), .000 + .004 * math.cos(a * 2))) for a in np.linspace(-1.35, 1.35, 13)], F)
    gcord = lambda P: T.cord(P, GC, .0052, .0135, 2)
    side_b = [(S.at((s * .196, -.052, .004)), S.dir((s * .95, -.30, 0))) for s in (1, -1)]

    def cap_p(c):
        q, P = S(c.P), c.P
        a, r = ang(q), rad(q)
        st = step(.55, .8, vnoise(P, 15, 3))
        w = GREY * 1.17 * (.93 + .06 * vnoise(P, 460, 2) + .14 * (fbm(P, 20, 3, 4) - .5))[:, None]
        w = T.grime(w, c, .10 + .36 * st, hexc("#A58E60"))
        w = mix(w, hexc("#A08A56"), bell(vnoise(P, 15, 3) + .05 * (vnoise(P, 80, 5) - .5), .56, .018) * step(.35, .65, vnoise(P, 28, 9)) * .30)                       # sweat line
        w = mix(w, GREY * .6, stitches(np.minimum(np.abs(q[:, 0]) - .003, 9), q[:, 1], .0080, .0010) * (q[:, 2] > .09) * .7)
        n = GREY * (.75 + .5 * step(.3, .7, .5 + .5 * np.sin(a * 200 * F(math.pi / 3))))[:, None]
        on = step(.048, .044, q[:, 2])
        o = over(tinted(w, 1, rough=.86), tinted(n, 0, 1, rough=.8), on)
        gp = step(.0030, .0022, np.abs(q[:, 2] - .083 + .02 * np.sin(a))) * step(.215, .225, r) * .9
        return over(o, dict(col=hexc("#C9A245") * (.8 + .3 * np.abs(np.sin(a * 90)))[:, None], rough=.6), gp)
    f = S.sdf(cap)
    fits(av.short, f)
    fl0 = S.at((.150, -.138, .030))                                                                  # a fishing fly in the band
    FQ = T.quill(fl0 + S.dir((0, 0, .004)), fl0 + S.dir((.030, .010, .052)), S.dir((.76, -.64, 0)), .0085, ("#C83A2A", "#7A1E1A", "#E8B53A"))
    hook = curve([fl0 + S.dir(v) for v in ((0, -.004, .006), (.002, -.006, -.020), (.010, -.004, -.026), (.015, .000, -.016))], 3)
    peak_p = lambda c: dict(col=mix(hexc("#17171C"), hexc("#7E7C86"), np.clip(c.edge, 0, 1) * .5 + .30 * step(.72, .9, vnoise(c.P @ rotm(0, 0, 25), (240, 26, 30), 3))), rough=.20 + .3 * step(.5, .8, fbm(c.P, 40, 2, 5)))
    av.add(Part("cap", f, around(.30, 1.55, 1.83), cap_p, 1750, lambda P: .0005 * vnoise(P, 460, 2) + .0010 * (fbm(P, 30, 3, 5) - .5), "Head", .0046, uv=1.05))
    T.many(av, "bits", [(S.sdf(peak), peak_p), (lambda P: anchor(P) * S.k, anchor_p), (gcord, T.metal), (lambda P: np.minimum(*[T.anchor_button(P, p + n * F(.004), n, .0115) for p, n in side_b]), T.metal), (FQ.sdf, FQ.paint),
                         (lambda P: chain(P, hook, [.0016] * len(hook)), lambda c: T.metal(c, *STEEL_M))], ((-.27, -.31, 1.50), (.27, .06, 1.74)), 1650, "Head", .0028, cast=False, hide=False, uv=1.2)
    return av


def hat_boonie():
    """The black market trader's wide slouch hat. A: felt."""
    av = Gear("Hat_Boonie", "Orman Şapkası", (dye("#3A4634"),))
    S = Seat((-6, 5, 0), 1.03, (0, -.002, .008))
    R1 = lambda a: .338 + .008 * np.sin(a * 5) - .024 * bell(a, 1.05, .035)                          # a nick in the brim

    def shape(q):
        r, a = rad(q), ang(q)
        fr = .55 + .45 * np.cos(a)
        bz = -(.050 + .022 * step(.5, 1.4, np.abs(a))) * step(.19, .36, r) * fr + .020 * np.sin(a * 3 + .8) * step(.21, .36, r) * step(.3, 1.2, np.abs(a)) + .012 * step(.21, .36, r) * np.sin(2 * a) * .6 + .003 * np.sin(a * 11 + 2) * step(.26, .35, r)
        brim = smax(np.maximum(np.abs(q[:, 2] - bz) - .0056 - .0018 * step(R1(a) - .012, R1(a) - .010, r), .17 - r), r - R1(a), .004)
        crown = smax(r - (.208 - .22 * np.clip(q[:, 2], 0, .3)), q[:, 2] - .172 - .12 * q[:, 1], .060)
        crown = smax(crown, -q[:, 2] - .014, .01)
        crown = smax(crown, -ell(q, (.02, -.01, .232), (.060, .130, .075)), .05) - .004 * vnoise(q, 14, 6)
        crown = smax(crown, -ell(mx(q), (.166, -.128, .125), (.045, .050, .050)), .035)               # pinched in front
        crown = crown - .0045 * T.fold(q[:, 2] - .080 - .020 * np.sin(a * 2 + .6), .008) * step(.12, .16, r)       # sagging felt
        return smin(brim, crown, .022)
    hband = lambda q: smax(np.maximum(rad(q) - (.2150 - .22 * np.clip(q[:, 2], 0, .3)), .185 - rad(q)), np.abs(q[:, 2] - .034) - .0185, .003)
    HB = basis((-.62, -.78, .12))
    hbk = lambda q: (q - A(-.133, -.166, .036)) @ HB

    def hbuckle(q):
        q = hbk(q)
        d = smax(box(q, (0, 0, 0), (.0195, .0038, .0225), .003), -box(q, (0, 0, 0), (.0118, .02, .0145), .002), .001)
        return np.minimum(d, cone(q, (.013, 0, 0), (-.015, .0030, 0), .0026, .0020))
    f = S.sdf(shape)
    fits(av.short, f)

    def paint(c):
        q, P = S(c.P), c.P
        r, a = rad(q), ang(q)
        col = weft(c, 7, .10)[0] * (.88 + .24 * vnoise(P, 480, 3))[:, None]
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .5)
        col = mix(col, LT, step(.60, .85, vnoise(P, 16, 9)) * .20)
        bd = step(R1(a) - .0125, R1(a) - .0115, r)
        col = mix(col, GREY * .52 * (.85 + .3 * np.abs(np.sin(a * 260)))[:, None], bd * .9)
        for k in (.0175, .0220):
            col = mix(col, LT, stitches(r - R1(a) + k, a * .33, .0090, .0011) * .75)
        t = np.abs(a + .85) * r                                                                     # a cut, sewn with big stitches
        ln = (r > .235) * (r < .300)
        col = mix(col, GREY * .25, step(.0016, .0008, np.abs(a + .85 + .02 * np.sin(r * 90)) * r) * ln)
        xs = np.abs(((r / .0125) % 1) - .5) * .0125
        th = step(.0016, .0010, np.abs(xs - .42 * t)) * (t < .0085) * ln
        ring = bell(q[:, 2] + .006 * np.sin(a * 6), .060, .006) * (r < .22) * step(.35, .7, vnoise(P, 30, 5)) * .30                                # sweat above the band
        o = tinted(T.grime(col, c, np.full(len(P), .06, F), hexc("#8A7A62")), 1, rough=.95)
        return over(over(o, dict(col=hexc("#A89F82"), rough=.95), ring), dict(col=hexc("#D8C288"), rough=.9), th)

    def det(P):
        q = S(P)
        r, a = rad(q), ang(q)
        return .0010 * fbm(P, 210, 3, 4) + .0014 * (fbm(P, 40, 2, 6) - .5) - .0009 * bell(r, R1(a) - .0198, .0035) - .0020 * bell(np.abs(a + .85) * r, 0, .002) * (r > .235) * (r < .300)
    dia = lambda q: np.abs((ang(q) * .2 / .022) % 1 - .5) + np.abs(q[:, 2] - .034) / .022

    def band_p(c):
        q = S(c.P)
        col = T.leather(c, hexc("#5A3420"), hexc("#A87C50"), 2)
        col = mix(col, hexc("#D9B071"), stitches(np.abs(q[:, 2] - .034) - .0140, ang(q) * .2, .0080, .0011) * .9)
        dm = dia(q)
        return dict(col=mix(col, hexc("#2C160C"), step(.05, .02, np.abs(dm - .38)) * .8 + step(.12, .08, dm) * .8), rough=.55)              # tooled diamonds
    band_d = lambda P: (lambda q: step(.0015, -.0005, hband(q)) * (-.0011 * step(.06, .02, np.abs(dia(q) - .38)) - .0010 * step(.13, .08, dia(q))))(S(P))
    av.add(Part("hat", f, around(.375, 1.47, 1.84), paint, 2500, det, "Head", .0050, uv=1.05))
    T.many(av, "band", [(S.sdf(hband), band_p), (S.sdf(hbuckle), T.metal)], around(.25, 1.60, 1.71), 800, "Head", .0028, detail=band_d, cast=False, uv=1.15, hide=False)
    return av


def hat_rasta():
    """The stoner's big knitted cap in its own colours."""
    av = Gear("Hat_Rasta", "Renkli Örgü Bere")
    S = Seat((3, 4, 0), 1.075, (0, .002, .012))
    KN = .0168

    def hat(q):
        u, a = ang(q) * F(.19), ang(q)
        d = ell(q, (0, .012, .026), (.208, .216, .137))
        d = smin(d, ell(q, (.03, .115, .024), (.160, .150, .112)), .07)
        d = smax(d, -.030 - q[:, 2], .010)
        d = d - .007 * bell(np.abs(q[:, 1] * .3 + q[:, 2] - .11 + .02 * np.sin(q[:, 0] * 20)), 0, .02) + .006 * bell(q[:, 2] - .25 * q[:, 0], .065, .012) * bell(a, 1.0, .5)
        rolls = .0032 * np.abs(np.sin(q[:, 2] / .036 * math.pi)) ** .5 * step(-.002, .01, q[:, 2])                      # every colour ring bulges a little
        return smin(d - rolls, torus(q, (0, .002, -.020), .184, .0215, None, (1., 1.01)) - .0022 * np.abs(np.sin(u / .013 * math.pi)), .006)

    def hat_h(P):
        q = S(P)
        u, a = ang(q) * F(.19), ang(q)
        fuzz = .0005 * vnoise(P, 480, 3)
        tw = .0005 * np.sin((u + q[:, 2]) * F(TAU / .0046))
        return np.where(q[:, 2] < -.002, .0030 * np.abs(np.sin(u / .013 * math.pi)) + tw, .0044 * T.yarn(P, u, q[:, 2] + .0016 * np.sin(a * 9), KN)) + fuzz

    def paint(c):
        q = S(c.P)
        u = ang(q) * F(.19)
        row = np.floor(q[:, 2] / KN + .55 * np.abs((u / KN) % 1 - .5) * 2)                            # whole stitches change colour
        cols = [hexc(x) for x in ("#22774A", "#DDAA22", "#C43A22", "#1F5F80", "#DDAA22", "#6B3FA8", "#D6701E", "#22774A")]
        i = np.clip(np.floor((row + .5) * KN / .0336), -1, 6).astype(int)
        col = np.where((q[:, 2] < -.002)[:, None], hexc("#8A3420"), np.stack(cols)[i])
        two = ((np.floor(u / KN) + row) % 4 == 0) & (i % 2 == 1) & (q[:, 2] > -.002)                  # jacquard dots in every other ring
        col = np.where(two[:, None], mix(col, hexc("#F1E2C0"), .75), col)
        col = mix(col * .34, col * 1.10, step(.0002, .0030, c.h)) * (.88 + .24 * vnoise(c.P, 500, 4))[:, None]
        return dict(col=T.grime(col, c, np.full(len(c.P), .05, F)), rough=.95)
    f = S.sdf(hat)
    fits(av.short, f)
    hpn, HPB = S.at((.130, -.166, -.018)), HAT_TILT @ S.R @ basis((.62, -.78, .05))                  # safety pin with a cherry in the brim
    hpq = lambda P: (P - hpn) @ HPB - A(0, .012, 0)

    def safety(P):
        q = hpq(P)
        d = np.minimum(chain(q, [(-.026, 0, .006), (.022, 0, .006)], [.0020] * 2), chain(q, [(-.026, 0, -.006), (.022, 0, -.006)], [.0020] * 2))
        d = np.minimum(d, torus(q, (-.026, 0, 0), .0060, .0020, rotm(90, 0, 0)) + 9 * (q[:, 0] > -.024))
        return np.minimum(d, ell(q, (.024, 0, 0), (.007, .0035, .0095)))
    charm = lambda P: (lambda q: np.minimum(cone(q, (-.006, .001, -.006), (-.006, .001, -.022), .0014, .0014), smax(np.hypot(np.abs(q[:, 0] + .006) - .0042, q[:, 2] + .026) - .0062, np.abs(q[:, 1] - .001) - .003, .001)))(hpq(P))
    av.add(Part("hat", f, around(.29, 1.53, 1.86, .03), paint, 3050, hat_h, "Head", .0044, uv=1.2))
    T.many(av, "pin", [(safety, lambda c: T.metal(c, *STEEL_M)), (charm, plain(hexc("#C8322E"), rough=.3))], (tuple(hpn - .05), tuple(hpn + .05)), 230, "Head", .0022, cast=False, hide=False, uv=1.2)
    return av


def hat_visor():
    """The casino trader's green dealer's visor with an ace behind the band; the top of the head stays free. A: visor."""
    av = Gear("Hat_Visor", "Krupiye Siperliği", (dye("#3DB878", grey="#CFCBC6"),))
    av.notes = dict(under_hat=.90)                                                                  # hair on top stays in sight: at 1.0 it is pressed so flat that skin shows through
    S = Seat((-5, 0, 0))
    LIFT = .0185                                                                                    # outside of the band over the bare head: flattened hair fits under it
    band = lambda P: smax(np.abs(base.skull(P) - F(LIFT - .0060)) - F(.0060), np.abs(S(P)[:, 2]) - .021, .005)
    rim_ = lambda q: (np.sqrt((q[:, 0] / .2120) ** 2 + ((q[:, 1] + .100) / .232) ** 2) - 1) * .21       # curls back into the band, no corner
    b_z = lambda q: -.012 - .30 * np.clip(-q[:, 1] - .19, 0, 1) - 1.3 * q[:, 0] ** 2 * step(.216, .285, rad(q)) * step(-.045, -.235, q[:, 1])

    def brim(P):
        q = S(P)
        d = smax(np.maximum(np.abs(q[:, 2] - b_z(q)) - .0036, q[:, 1] + .030), rim_(q), .003)
        d = np.minimum(d, np.maximum(np.hypot(rim_(q) + .002, q[:, 2] - b_z(q)) - .0066, q[:, 1] + .032))      # bead round the edge
        return np.maximum(d, -base.skull(P) - .002)

    def brim_p(c):
        q = S(c.P)
        r = rim_(q)
        col = mix(hexc("#9A9792"), hexc("#E4E1DC"), step(-.075, -.030, r) * .55 + .35 * bell(q[:, 0], .03, .07))
        col = mix(col, hexc("#5E5B57"), step(-.050, -.078, r) * .75)                                 # where it goes into the band
        s_ = q[:, 0] + .4 * q[:, 1]
        gl = np.clip(bell(s_, -.150, .012) + .5 * bell(s_, -.118, .005) + .45 * bell(s_, .055, .007), 0, 1) * .60 * step(0, .3, c.up)
        col = mix(col, hexc("#FFFFFF"), step(-.0110, -.0070, r) * .75)
        col = mix(col, hexc("#5E5B57"), bell(r, -.0135, .0016) * .7)
        scr = step(.80, .94, vnoise(c.P @ rotm(0, 0, 30), (260, 22, 22), 4)) * step(.5, .7, fbm(c.P, 20, 2, 5))
        return over(tinted(mix(col, hexc("#FFFFFF"), scr * .25), 1, rough=.10 + .25 * scr), dict(col=hexc("#F4FFF8"), rough=.1), gl)

    def band_p(c):
        q = S(c.P)
        a = ang(q) * F(.21)
        col = T.cloth(c, hexc("#242026"), hexc("#565058"), hexc("#121014"))
        g = step(.0036, .0026, np.abs(np.abs(q[:, 2]) - .0145))
        col = mix(col, mix(T.GOLD, T.GOLD_LT, .5 + .5 * np.sin(a * 1500 + q[:, 2] * 900)), g * .95)
        col = mix(col, T.GOLD_LT, step(.0004, -.0004, np.maximum(np.abs((a / .024) % 1 - .5) * .024 + np.abs(q[:, 2]) * .8 - .0040, 0) - .0001) * .85)       # row of little diamonds
        return dict(col=col, rough=.6 - .25 * g)
    BP, BN = front(band, 0, float(S.at((0, -.2, .001))[2]))
    BB = basis(BN)
    spd = lambda P: (lambda q: smax(TB.suit(q[:, [0, 2]] / F(.0165), "spade") * F(.0165), np.abs(q[:, 1]) - .0060, .0015))((P - BP) @ BB)
    KP, KN_ = (lambda p: (p, grad(band, p[None], .004)[0]))(snap(band, S.at((0, .2040, .0))[None], 6)[0])
    KB_ = basis(KN_)
    bkl = lambda P: smax(np.abs(box((P - KP) @ KB_, (0, .002, 0), (.020, .006, .017), .003)) - .0026, np.abs(((P - KP) @ KB_)[:, 1]) - .009, .001)
    # the ace stands behind the band
    a0 = math.radians(-47)
    e_ = snap(lambda P: base.skull(P) - F(.0155), S.at((math.sin(a0) * .19, -math.cos(a0) * .19, .040))[None], 8)[0]
    n_ = grad(base.skull, e_[None], .004)[0]
    AR_ = basis(n_, (.0, .0, 1.)) @ rotm(0, 14, 0)
    ap = lambda P: (P - e_ - n_ * F(.0010)) @ AR_ - A(0, 0, .010)
    ace = lambda P: box(ap(P), (0, 0, 0), (.030, .0022, .042), .0012)

    def ace_p(c):
        q = ap(c.P)
        return dict(col=np.where(((c.S @ AR_)[:, 1] > 0)[:, None], TB.card_face(q[:, 2], q[:, 0], .042, .030, "heart", 1), TB.card_back(q[:, 2], q[:, 0], .042, .030)), rough=.40)
    av.add(Part("brim", brim, ((-.25, -.36, 1.50), (.25, .04, 1.68)), brim_p, 1250, None, "Head", .0030, uv=1.2, shade=.45, cast=False, hide=False))
    T.many(av, "band", [(band, band_p), (bkl, T.metal), (spd, T.metal)], around(.24, 1.56, 1.67), 1050, "Head", .0028, cast=False, hide=False, uv=1.35)
    av.add(Part("ace", ace, (tuple(e_ - .065), tuple(e_ + .070)), ace_p, 90, None, "Head", .0020, uv=1.6, shade=.5, brush=.3, cast=False, hide=False))
    return av


def hat_paper():
    """The canteen keeper's folded white cap. A: linen. B: piping."""
    av = Gear("Hat_Paper", "Aşçı Kepi", (dye("#E9E2D2", 1.17), dye("#B3322A")))
    S = Seat((3, -5, 4), 1., (0, -.002, .012))
    CZ, CX_, CY_ = [-.03, .0, .045, .090, .125, .150], [.206, .204, .190, .148, .094, .060], [.218, .220, .220, .217, .208, .192]
    capv = lambda q, r=0.: loft(q, CZ, [v + r for v in CX_], [v + r for v in CY_], [.0] * 6)

    def shell(q, r=0.):
        top = q[:, 2] - .140 - .018 * step(.10, .20, np.abs(q[:, 1])) + .005 * vnoise(q, 20, 4)
        d = smax(capv(q, r) - .0030 * crumple(q, 1., 1., (9, 9, 22), 5), top - F(r), .014)
        return smax(d, -cone(q, (0, -.30, .176), (0, .30, .176), .036, .036), .010)                  # the crease along the top
    FE = lambda q: .062 - .020 * np.cos(ang(q) * 2) + .006 * np.sin(q[:, 1] * 9)                      # upper edge of the turned-up flap
    cap = S.sdf(lambda q: smax(shell(q), -.004 - q[:, 2], .005))
    fe_d = lambda q: np.maximum(q[:, 2] - FE(q), -.012 - q[:, 2]).astype(F)
    flap = S.sdf(lambda q: smax(np.maximum(shell(q) - F(.0092) - .004 * step(.02, .07, q[:, 2]), -.010 - shell(q)), fe_d(q), .003))
    fits(av.short, cap)

    def paint(fl):
        def g(c):
            q = S(c.P)
            col = GREY * 1.17 * (.965 + .05 * np.sin(q[:, 1] * 1400) * np.sin((q[:, 2] + q[:, 0]) * 1400))[:, None]
            col = mix(col, GREY * .86, step(.46, .28, fbm(c.P, (7, 7, 5), 3, 5)) * .5)
            al = ang(q) * F(.20)
            pip = np.zeros(len(al), F)
            if fl:
                e = fe_d(q)
                pip = step(.0052, .0040, np.abs(e + .0060)) * .95                                    # piping
                col = mix(col, GREY * .72, stitches(e + .0165, al, .0080, .0011) * .8)
                col = mix(col, hexc("#C9AE74"), bell(q[:, 2], -.004, .014) * step(.30, .60, fbm(c.P, 15, 3, 9)) * .60)
            else:
                col = mix(col, GREY * .68, step(.0040, .001, np.abs(q[:, 0])) * (q[:, 2] > .05) * .7)
            v = np.minimum(np.hypot(q[:, 1] + .060, q[:, 2] - .048) - .017 + 9 * (q[:, 0] < 0), np.hypot(q[:, 1] - .045, q[:, 2] - .070) - .021 + 9 * (q[:, 0] > 0)) + .008 * (vnoise(c.P, 45, 4) - .5)
            col = mix(col, hexc("#C09A5C"), step(.002, -.004, v) * .30 + bell(v, 0, .0018) * .30)       # grease
            o = tinted(T.grime(col, c, np.full(len(al), .04, F), hexc("#A08E70")), 1, rough=.86)
            return over(o, tinted(GREY * (.9 + .2 * vnoise(c.P, 300, 3))[:, None], 0, 1, rough=.7), pip)
        return g
    cap_d = lambda P: .0005 * cloth_weave(P, 1100) + .0012 * (fbm(P, 24, 3, 5) - .5) - .0012 * step(.0040, .001, np.abs(S(P)[:, 0])) * (S(P)[:, 2] > .05)
    flap_d = lambda P: .0005 * cloth_weave(P, 1100) + .0012 * (fbm(P, 24, 3, 5) - .5) + .0009 * step(.0056, .0040, np.abs(fe_d(S(P)) + .0060)) + .0006 * stitches(fe_d(S(P)) + .0165, ang(S(P)) * F(.20), .0080)
    av.add(Part("cap", cap, around(.25, 1.59, 1.81), paint(False), 1300, cap_d, "Head", .0042, uv=1.05))
    av.add(Part("flap", flap, around(.26, 1.58, 1.74), paint(True), 1500, flap_d, "Head", .0032, uv=1.15))
    return av


# ================================================================================================ the guards' hats (own colours, not for players)
def hat_guardranger():
    """Guard 1: campaign hat with four dents, badge and cord."""
    av = Gear("Hat_GuardRanger", "Çavuş Şapkası", npc=True)
    HATC, HATC_LT, HATC_DK = hexc("#8A7242"), hexc("#BCA468"), hexc("#4A3A1E")
    S = Seat((-3, -2.5, 0), 1., (0, 0, .004))
    CR = [.2140, .2100, .1930, .1580, .1080]

    def crown(q):
        z = q[:, 2]
        d = loft(q, [-.02, .03, .10, .165, .21], CR, CR, [.0] * 5)
        d = smax(smax(d, z - .204 - .012 * vnoise(q, 14, 3), .045), -.014 - z, .004)
        for sx in (1, -1):
            for sy in (1, -1):
                d = smax(d, -ell(q, (sx * .140, sy * .140, .180), (.076, .080, .092)), .022)
        return d
    bz = lambda q: .034 * (np.abs(q[:, 0]) / .32) ** 2.2 - .010 * step(0, -.32, q[:, 1]) + .010 * (vnoise(q, 7, 5) - .5) * step(.20, .32, rad(q))

    def shape(q):
        r = rad(q)
        b = np.maximum(smax(np.abs(q[:, 2] - bz(q)) - .0058, r - .330, .006), .18 - r)
        b = np.minimum(b, np.hypot(q[:, 2] - bz(q), r - .328) - .0092)
        return smin(b, crown(q), .016)
    hat = S.sdf(shape)
    fits(av.short, hat)

    def hband(q):
        d = smax(np.abs(crown(q) - F(.0050)) - F(.0040), np.abs(q[:, 2] - .030) - .0185, .003)
        a = np.arctan2(q[:, 0], q[:, 1])
        return np.minimum(d, smax(np.abs(crown(q) - F(.0110)) - F(.0036), np.maximum(np.abs(a - 1.15) - .055, np.abs(q[:, 2] - .030) - .0235), .003))      # keeper

    def hpin(q):
        q = q - A(0, -.2205, .040)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        sh = polygon(q[:, [0, 2]], [(0, .032), (.012, .026), (.026, .028), (.026, .0), (.016, -.020), (0, -.032), (-.016, -.020), (-.026, .0), (-.026, .028), (-.012, .026)])
        d = np.minimum(smax(sh, np.abs(q[:, 1]) - .0065, .003), smax(np.abs(sh + .004) - .0015, np.abs(q[:, 1]) - .0090, .001))
        st = (r - .0125 * (1 + .30 * np.cos(a * 5))) * .7
        return np.minimum(d, smax(st, np.abs(q[:, 1] + .004) - .0060, .001))
    acorn = lambda q: (lambda q: np.minimum(np.minimum(cone(q, (.028, -.216, .012), (.058, -.268, .002), .0050, .0046), cone(q, (.028, -.216, .012), (.030, -.274, -.001), .0050, .0046)),
                                            np.minimum(ell(q, (.062, -.278, .004), (.0100, .0140, .0095)), ell(q, (.031, -.286, .001), (.0100, .0140, .0095)))))(q)          # two acorns of the cord on the brim

    def paint(c):
        P = c.P
        q = S(P)
        r, a = rad(q), np.arctan2(q[:, 0], q[:, 1])
        v = fbm(P, 9, 3, 4)
        col = mix(HATC, HATC_LT, step(.50, .75, v) * .45 + c.edge * .5)
        col = mix(col, HATC_DK, step(.46, .28, v) * .40)
        col = mix(col, HATC_LT, step(.6, .9, vnoise(P, 420, 3)) * .25)                               # felt
        for e in (.299, .308, .317):
            col = mix(col, HATC_DK, stitches(r - e, a * r, .009) * .8)
        col = mix(col, HATC_DK, bell(q[:, 2] + .012 * (vnoise(P, 14, 2) - .5), .062, .009) * (crown(q) < .004) * .55)
        col = mix(col, HATC_DK, step(.62, .70, vnoise(P, 24, 9)) * step(.80, .60, vnoise(P, 24, 9)) * .22)
        col = mix(col, col * .55, step(-.3, -.8, c.up) * .6)
        return dict(col=T.grime(col, c, .08 + .2 * step(.68, .84, vnoise(P, 9, 5)), hexc("#5E4A30")), rough=.93)

    def det(P):
        q = S(P)
        r, a = rad(q), np.arctan2(q[:, 0], q[:, 1])
        h = .0006 * fbm(P, 180, 2, 3) + .0010 * (fbm(P, 20, 3, 5) - .5)
        for e in (.299, .308, .317):
            h = h + .0009 * stitches(r - e, a * r, .009) - .0006 * bell(r - e, 0, .003)
        return h
    band_p = lambda c: (lambda q: dict(col=mix(T.leather(c, hexc("#4A2C1C"), hexc("#A87850"), 5), hexc("#D9B981"), stitches(np.abs(q[:, 2] - .030) - .0140, np.arctan2(q[:, 0], q[:, 1]) * .20, .009) * .9), rough=.46))(S(c.P))
    av.add(Part("hat", hat, around(.36, 1.55, 1.85), paint, 2350, det, "Head", .0046, uv=1.0, shade=.9))
    T.many(av, "band", [(S.sdf(hband), band_p), (S.sdf(hpin), T.metal), (S.sdf(acorn), lambda c: dict(col=mix(hexc("#8A5A1E"), hexc("#F0C860"), .5 + .5 * np.sin((c.P[:, 1] * 1.3 + c.P[:, 0]) * 900)), rough=.6))],
           ((-.25, -.31, 1.56), (.25, .28, 1.74)), 1050, "Head", .0028, cast=False, hide=False, uv=1.25)
    return av


SHIELD = [(0, .046), (.016, .038), (.034, .040), (.034, .004), (.022, -.024), (0, -.042), (-.022, -.024), (-.034, .004), (-.034, .040), (-.016, .038)]


def shield(q, k=1.):
    """Guard 2's badge."""
    U = q[:, [0, 2]] / F(k)
    g = polygon(U, SHIELD) * F(k)
    r = np.hypot(U[:, 0], U[:, 1] - .004) * k
    d = smax(g, np.abs(q[:, 1]) - .0055, .003)
    d = np.minimum(d, smax(np.abs(g + .0045 * k) - .0017, np.abs(q[:, 1]) - .0088, .0015))
    d = np.minimum(d, smax(np.abs(r - .0170 * k) - .0018, np.abs(q[:, 1]) - .0088, .0015))
    rays = np.maximum(np.maximum(np.abs(np.sin(np.arctan2(U[:, 0], U[:, 1] - .004) * 8)) * .004 - .0014, r - .031 * k), np.maximum(.019 * k - r, g + .006 * k))
    d = np.minimum(d, np.maximum(rays, np.abs(q[:, 1]) - .0072))
    return np.minimum(d, smax(star(U - A(0, .004), .0135, .444) * k, np.abs(q[:, 1]) - .0095, .0015))


def hat_guardcap():
    """Guard 2: blue peaked cap, eight panels, gold cord and badge."""
    av = Gear("Hat_GuardCap", "Gardiyan Kasketi", npc=True)
    BLUE, BLUE_LT, BLUE_DK, TH = hexc("#34689F"), hexc("#6F9FCC"), hexc("#173558"), hexc("#A9C8E4")
    NAVY, NAVY_DK = hexc("#22304E"), hexc("#10182A")
    S = Seat((-5, 3.5, 0), 1., (0, 0, .016))
    ctop = lambda q: .140 - .32 * np.minimum(q[:, 1], .03 + .25 * np.maximum(q[:, 1] - .03, 0)) - .022 * bell(np.hypot(q[:, 0] - .11, q[:, 1] - .11), 0, .08)

    def cap_top(q):
        r = rad(q)
        top = ctop(q) - .012 * bell(q[:, 0], 0, .05) * step(.05, .2, q[:, 1])
        R = .214 + .100 * step(.030, .110, q[:, 2]) - .006 * np.abs(np.sin(ang(q) * 4)) - .004 * vnoise(q, 14, 5)
        return smax(smax(r - R, q[:, 2] - top + .16 * r * r, .035), .022 - q[:, 2], .01)
    pipe = lambda q: np.hypot(cap_top(q) + .002, q[:, 2] - ctop(q) + .16 * rad(q) ** 2 + .020) - .0052
    zp = lambda q: -.016 - .36 * np.clip(-q[:, 1] - .18, -.03, 1) - .50 * q[:, 0] ** 2
    low = lambda q: -.024 + np.minimum(zp(q) + .024, 0) * step(-.04, -.10, q[:, 1])                    # G-167: the band reaches down to the peak (hair showed between them)
    band = lambda q: smax(rad(q) - .2185, np.maximum(q[:, 2] - .040, low(q) - q[:, 2]), .006)

    def peak(q):
        x, y = q[:, 0], q[:, 1] + .080
        r = (np.sqrt((x / .202) ** 2 + (y / .225) ** 2) - 1) * .20
        zs = zp(q)
        d = smax(np.maximum(np.abs(q[:, 2] - zs) - .0058, q[:, 1] + .080), r, .006)
        return np.maximum(np.minimum(d, np.maximum(np.hypot(r + .004, q[:, 2] - zs) - .0088, q[:, 1] + .085)), .19 - rad(q))                  # rolled edge
    cord = lambda q: smax(np.hypot(rad(q) - .2215, q[:, 2] + .012) - .0072 + .0016 * np.abs(np.sin(np.arctan2(q[:, 0], q[:, 1]) * 60 + q[:, 2] * 200)), q[:, 1] + .070, .002)
    studs = lambda q: ell(mx(q), (.209, -.070, -.012), (.010, .012, .012))
    cbadge = lambda q: shield((q - A(0, -.2360, .030)) @ rotm(-14, 0, 0), .98)
    cap = S.sdf(cap_top)
    fits(av.short, S.sdf(lambda q: np.minimum(cap_top(q), band(q))))

    def paint(c):
        q = S(c.P)
        col = T.cloth(c, BLUE, BLUE_LT, BLUE_DK, 5, 1.3)
        d = gores(q, 8)
        col = seam(col, d, rad(q) + q[:, 2], off=.0060, thread=TH, k=.6)
        sw = bell(q[:, 2], .048, .012) * step(.35, .6, fbm(c.P, 16, 3, 9))
        return dict(col=T.grime(mix(col, BLUE_DK, sw * .6), c, np.full(len(d), .07, F)), rough=.86)

    def det(P):
        q = S(P)
        d = gores(q, 8)
        return .0005 * cloth_weave(P, 1100) - .0015 * step(.0045, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .006, rad(q) + q[:, 2], .0085) + .0016 * (fbm(P, 22, 3, 5) - .5)
    blk = lambda c: dict(col=mix(T.cloth(c, hexc("#17181E"), hexc("#50525C"), hexc("#0A0A0D"), 3), hexc("#50525C"), step(.7, .9, vnoise(c.P, (30, 30, 260), 3)) * .3), rough=.55)
    lacq = lambda c: dict(col=mix(hexc("#15151A"), hexc("#8A8894"), np.clip(c.edge, 0, 1) * .5 + .30 * step(.72, .9, vnoise(c.P @ rotm(0, 0, 25), (240, 26, 30), 3))), rough=.16 + .3 * step(.5, .8, fbm(c.P, 40, 2, 5)))
    av.add(Part("cap", cap, around(.35, 1.58, 1.86), paint, 1450, det, "Head", .0050))
    T.many(av, "band", [(S.sdf(band), blk), (S.sdf(pipe), lambda c: dict(col=T.cloth(c, NAVY_DK, NAVY, NAVY_DK, 3), rough=.6))], around(.35, 1.50, 1.86), 760, "Head", .0036, uv=1.0)
    T.many(av, "peak", [(S.sdf(peak), lacq), (S.sdf(cord), T.metal), (S.sdf(studs), T.metal)], around(.35, 1.50, 1.70), 1040, "Head", .0030, uv=1.2, hide=False)
    bc = S.at((0, -.2360, .030))
    av.add(Part("badge", S.sdf(cbadge), (tuple(bc - .062), tuple(bc + .062)), T.metal, 420, None, "Head", .0020, cast=False, hide=False, uv=1.4))
    return av


def hat_guardofficer():
    """The guard ship trader's service cap: orange piping, oak leaves on the peak, rosette."""
    av = Gear("Hat_GuardOfficer", "Subay Kasketi", npc=True)
    NAVY, NAVY_LT, NAVY_DK = hexc("#1F2C46"), hexc("#4A5E84"), hexc("#0D1422")
    S = Seat((-3, 2.5, 0), 1.045, (0, -.004, .016))

    zp = lambda q: -.014 - .42 * np.clip(-q[:, 1] - .17, -.03, 1) - 1.0 * q[:, 0] ** 2

    def cap_(q):
        r = rad(q)
        low = -.028 + np.minimum(zp(q) + .028, 0) * step(-.04, -.10, q[:, 1])                          # G-167: the band reaches down to the peak (hair showed between them)
        bnd = smax(r - .2030, np.maximum(q[:, 2] - .052, low - q[:, 2]), .006)
        c0 = .094 - .26 * q[:, 1] * (q[:, 1] < 0) * .8
        top = ell(np.stack([q[:, 0], q[:, 1], q[:, 2] - c0 + .094], 1), (0, .004, .092), (.244, .252, .048)) - .004 * vnoise(q, 18, 3)
        neck__ = smax(r - (.196 + .30 * np.clip(q[:, 2] - .04, 0, .06)), np.abs(q[:, 2] - .07) - .040, .01)
        return smin(smin(bnd, top, .010), neck__, .010)
    sd_ = lambda q: np.where(q[:, 2] > .056, gores(q, 6, .5), 9)

    def paint(c):
        q = S(c.P)
        col = T.cloth(c, NAVY, NAVY_LT, NAVY_DK, 5, 1.2)
        col = mix(col, hexc("#11131A"), step(.054, .050, q[:, 2]) * .75)
        sd = sd_(q)
        col = mix(col, NAVY_DK, step(.0045, .001, np.abs(sd)) * .8)
        col = mix(col, NAVY_LT, stitches(np.abs(sd) - .006, rad(q) + q[:, 2], .0085, .0010) * .8)
        lint = step(.93, .97, vnoise(c.P @ rotm(30, 10, 40), (420, 420, 90), 8))
        col = mix(col, hexc("#A8B0BC"), lint * .35)
        pip = np.maximum(step(.0042, .0030, np.abs(q[:, 2] - .052)), step(.0040, .0028, np.abs(q[:, 2] + .014)))
        col = mix(col, hexc("#E2601C") * (.86 + .14 * np.sin(ang(q) * 260))[:, None], pip)
        return dict(col=T.grime(col, c, np.full(len(c.P), .05, F), hexc("#7A7060")), rough=.85)
    pr = lambda q: (np.sqrt((q[:, 0] / .194) ** 2 + ((q[:, 1] + .080) / .205) ** 2) - 1) * .19

    def peak(q):
        r = pr(q)
        zs = zp(q)
        d = smax(np.maximum(np.abs(q[:, 2] - zs) - .0050, q[:, 1] + .095), r, .005)
        return np.maximum(np.minimum(d, np.maximum(np.hypot(r + .004, q[:, 2] - zs) - .0082, q[:, 1] + .097)), .18 - rad(q))                       # bound edge

    def peak_p(c):
        q = S(c.P)
        x, y, r = q[:, 0], q[:, 1] + .080, pr(q)
        col = mix(hexc("#14141A"), hexc("#7A7884"), np.clip(c.edge, 0, 1) * .45)
        t = np.abs(np.arctan2(x / .194, -y / .205)) * .190                                           # along the edge, from the middle
        v = r + .034
        k = (t / .0150) % 1 - .5
        sg = np.where(np.floor(t / .0150) % 2 > 0, 1, -1)
        lx, ly = k * .0150, v - sg * .0058
        q0, q1 = lx * .80 + sg * ly * .60, -sg * lx * .60 + ly * .80
        leaf = np.maximum((np.sqrt((q0 / .0088) ** 2 + (q1 / .0040) ** 2) - 1) * .0040, .0006 - np.abs(q1))                      # oak leaves left and right of a stalk
        lv = step(.0004, -.0004, np.minimum(leaf, np.abs(v) - .0009)) * (t > .012) * (t < .150) * (c.up > .2)
        col = mix(col, mix(T.GOLD_DK, T.GOLD_LT, .5 + .5 * np.sin(x * 1700)), lv)
        scr = step(.0006, .0002, np.abs(((q[:, 0] * .8 + q[:, 1] * .6 + .004 * np.sin(q[:, 1] * 70)) / .043) % 1 - .5) * .043) * step(.55, .75, vnoise(c.P, 22, 6))
        return dict(col=mix(col, hexc("#8A8894"), scr * .5), rough=np.clip(.14 + .35 * lv + .2 * step(.55, .8, fbm(c.P, 26, 2, 5)), 0, 1), metal=.5 * lv)

    def badge(q):
        q = q - A(0, -.2055, .032)
        U = q[:, [0, 2]]
        r = np.hypot(U[:, 0], U[:, 1] * .92)
        d = smax(r - .031 - .0022 * np.cos(np.arctan2(U[:, 0], U[:, 1]) * 12), np.abs(q[:, 1]) - .0050, .003)
        d = np.minimum(d, smax(np.abs(r - .020) - .0022, np.abs(q[:, 1]) - .0085, .002))
        return np.minimum(d, smax(star(U, .016, .45), np.abs(q[:, 1]) - .0090, .002))
    cord = lambda q: smax(np.abs(rad(q) - .2065) + np.abs(q[:, 2] + .002) - .0085, q[:, 1] + .06, .002)
    f = S.sdf(cap_)
    fits(av.short, f)
    av.add(Part("cap", f, around(.31, 1.55, 1.85), paint, 1750, lambda P: .0006 * cloth_weave(P, 900) + .0014 * (fbm(P, 22, 3, 5) - .5) - .0014 * step(.0045, .001, np.abs(sd_(S(P)))), "Head", .0048, uv=1.15))
    T.many(av, "peak", [(S.sdf(peak), peak_p), (S.sdf(badge), T.metal), (S.sdf(cord), T.metal)], ((-.25, -.31, 1.50), (.25, .02, 1.73)), 1650, "Head", .0027, cast=False, hide=False, uv=1.25)
    return av


# ================================================================================================ glasses
def on_side(y, z, lift):
    """Point on his left side of the bare head at (y, z), `lift` metres over the skin."""
    x = np.linspace(.02, .36, 900)
    P = np.stack([x, np.full(900, y), np.full(900, z)], 1).astype(F)
    i = np.where(base.skull(P) < lift)[0]
    return (float(P[i[-1], 0]), y, z)


def temple(hinge, r=.0043, z=1.476, tip=1.418, flat=1.):
    """The arm of a frame: from the hinge along the head, over the ear and down behind it (mirrored). flat > 1: a tall plastic arm."""
    L = r + .0030
    a, b = np.array(hinge), np.array(on_side(-.040, z, L))
    mid = []
    for t in (.30, .55, .80):                                                                       # straight back, but never into the temple of the head
        q = a + (b - a) * t
        mid.append((max(float(q[0]) + .010 * math.sin(math.pi * t), on_side(q[1], float(q[2]), L + .0015)[0]), float(q[1]), float(q[2])))
    pts = curve([hinge, *mid, tuple(b), on_side(.035, z + .002, L), on_side(.082, z, L), on_side(.118, z - .018, L), on_side(.146, tip, L)], 4)
    rr = np.interp(np.linspace(0, 1, len(pts)), [0, .15, .7, .88, 1], [r * 1.10, r, r, r * 1.25, r * 1.15]).astype(F)

    def f(P):
        q = mx(P)
        if flat == 1.:
            return chain(q, pts, rr)
        s = A(1, 1, 1 / flat)
        return chain(q * s, pts * s, rr) * F(.9)
    return f


class Lens:
    """Frame of his left lens: x outwards, y back, z up. c: its middle, rot: turn; crook: the whole frame hangs askew by so many degrees."""
    def __init__(self, c, rot=(-5, 0, 13), crook=0.):
        self.c, self.R, self.K = A(*c), rotm(*rot), rotm(0, crook, 0)

    def straight(self, P):
        return P if self.K[0, 0] == 1 else (P - A(0, -.22, 1.45)) @ self.K + A(0, -.22, 1.45)

    def __call__(self, P):
        return (mx(self.straight(P)) - self.c) @ self.R

    def at(self, x, z, y=0.):
        return tuple(float(v) for v in self.c + self.R @ A(x, y, z))


def rim(g, s, w, d, k=.0025):
    """A bar along the outline s = 0 of a lens: w wide, d deep (half sizes)."""
    return smax(np.abs(s) - F(w), np.abs(g[:, 1]) - F(d), k)


def glint(G, outline, at=.012, w=(.0036, .0014), inset=.006):
    """The light on clear glass: two short slanting strips that hang on the rim, up and outwards. Everything else of the glass stays open."""
    def f(P):
        g = G(P)
        s = g[:, 0] * .78 + g[:, 2] * .62
        b = np.minimum(np.abs(s - .030) - w[0], np.abs(s - .0205) - w[1])
        return np.maximum(np.maximum(np.maximum(b, outline(g)), .010 - g[:, 2]), np.abs(g[:, 1] + .0010) - .0011)
    return f


SHINE = lambda c: dict(col=hexc("#F4FAFF"), rough=.12)
GFOLLOW = ("NoseWide", "NoseHook")                                                                  # the bridge lies on the nose: it goes where the nose goes
GBOX = ((-.29, -.29, 1.34), (.29, .19, 1.56))


def shades_paint(G, half, lo, hi, chs=(1, 1)):
    """Tinted opaque lens: light greys with a sky, a darker foot and two streaks of light. chs: tint channel of the lower and the upper half."""
    def p(c):
        g = G(c.P)
        t = np.clip(g[:, 2] / half * .5 + .5, 0, 1)
        col = mix(hexc(lo), hexc(hi), t)
        s = g[:, 0] * .75 + g[:, 2] * .65
        gl = np.clip(bell(s, .014, .0052) + .6 * bell(s, .0270, .0024), 0, 1) * .85
        M = np.zeros((len(t), 3), F)
        up = step(.30, .70, t)
        M[:, chs[0]] += 1 - up
        M[:, chs[1]] += up
        return dict(col=mix(col, hexc("#FFFFFF"), gl), rough=.06, metal=.15, M=M * (1 - gl)[:, None])
    return p


def pane(G, outline, bulge=.007, r=.055, th=.0019):
    """A closed lens, slightly domed."""
    def f(P):
        g = G(P)
        return np.maximum(np.abs(g[:, 1] + F(bulge) * (1 - (g[:, 0] / r) ** 2 - (g[:, 2] / r) ** 2)) - F(th), outline(g))
    return f


def nose_bridge(G, x, z, r=.0043, y=-.2380, top=1.4490, bow=.0):
    """From lens to lens over the ball of the nose; (x, z): where it leaves the lens."""
    a = G.at(x, z, -.001)
    pts = curve([a, ((a[0] + 0) * .52, y - .0015, top - .0015 + bow * .5), (0, y, top + bow)], 4)
    return lambda P: chain(mx(G.straight(P)), pts, [r] * len(pts))


def add_glasses(av, items, tris=1650, vox=.0025):
    T.many(av, "glasses", items, GBOX, tris, "Head", vox, cast=False, hide=False, uv=1.3, shade=.45)
    return av


def glasses_round():
    """Thin round wire frame, clear glass. A: wire."""
    av = Gear("Glasses_Round", "Yuvarlak Gözlük", ("#C79A3E",), follow=GFOLLOW)
    G = Lens((.1040, -.2255, 1.4520))
    s = lambda g: np.hypot(g[:, 0], g[:, 2]) - .0490
    h = G.at(.0500, .0130, .001)
    frame = lambda P: np.minimum(rim(G(P), s(G(P)), .0050, .0046, .004), np.minimum(sphere(mx(P), h, .0068), temple(h, .0048)(P)))
    return add_glasses(av, [(frame, lambda c: tint_metal(c, 0, 3)), (nose_bridge(G, -.0485, .000, .0048), lambda c: tint_metal(c, 0, 3)), (glint(G, lambda g: s(g) + .002), SHINE)])


def plastic(c, seed=0, ch=0):
    """Tinted frame plastic with rubbed edges."""
    col = GREY * 1.05 * (.93 + .12 * fbm(c.P, 40, 2, seed))[:, None]
    col = mix(col, hexc("#FFFFFF"), np.clip(c.edge, 0, 1) * .55)
    M = np.zeros(3, F)
    M[ch] = 1
    return dict(col=col, rough=np.where(X(c.P) > .185, .55, .24).astype(F), M=M)


def wayfarer(w=.0525, h=.0390, r=.017):
    """Outline: square above, a little narrower below."""
    def s(g):
        k = 1 - .17 * np.clip(-g[:, 2] / h, -1, 1)
        U = np.abs(np.stack([g[:, 0] / k, g[:, 2] + .06 * g[:, 0]], 1)) - A(w - r, h - r)
        return np.sqrt((np.maximum(U, 0) ** 2).sum(1)) + np.minimum(U.max(1), 0) - F(r)
    return s


def glasses_square():
    """Thick plastic frame, clear glass. A: frame."""
    av = Gear("Glasses_Square", "Kemik Gözlük", (dye("#1C1A1E", 1.05),), follow=GFOLLOW)
    G = Lens((.1070, -.2260, 1.4560))
    s = wayfarer(.0560, .0430, .019)
    h = G.at(.0635, .0250, .002)

    def frame(P):
        g = G(P)
        d = rim(g, s(g) - .0010 * 0, .0088 + .0024 * step(0, .03, g[:, 2]), .0066, .004)
        d = smin(d, ell(mx(P), h, (.0095, .0085, .0105)), .006)
        return np.minimum(d, temple(h, .0050, flat=1.7)(P))
    pin = lambda P: ell(G(P), (.0610, -.0074, .0270), (.0046, .0024, .0024))
    return add_glasses(av, [(frame, lambda c: plastic(c, 3)), (nose_bridge(G, -.0555, .004, .0078, top=1.4530), lambda c: plastic(c, 3)), (pin, lambda c: T.metal(c, *STEEL_M)), (glint(G, lambda g: s(g) + .005), SHINE)])


def glasses_taped():
    """An old round frame, broken in the middle and at one hinge, mended with tape; hangs askew. A: frame."""
    av = Gear("Glasses_Taped", "Bantlı Gözlük", (dye("#6A3A20", 1.05),), follow=GFOLLOW)
    G = Lens((.1050, -.2260, 1.4530), crook=2.6)
    s = lambda g: (np.abs(g[:, 0] / .0510) ** 2.4 + np.abs(g[:, 2] / .0440) ** 2.4) ** (1 / 2.4) * .0475 - .0475
    h = G.at(.0545, .0140, .002)

    def frame(P):
        g = G(P)
        d = smin(rim(g, s(g), .0062, .0052, .004), ell(mx(G.straight(P)), h, (.0085, .0080, .0090)), .005)
        return np.minimum(d, temple(h, .0048, flat=1.4)(P))
    br = nose_bridge(G, -.0500, .002, .0056, top=1.4510)
    tp = lambda P: (lambda q: smax(chain(q, [G.at(-.045, .003), (.020, -.2395, 1.4510), (0, -.2390, 1.4515)], [.0092, .0108, .0112], .004) - .0010 * np.sin(q[:, 0] * 700 + P[:, 2] * 260), q[:, 0] - .0330 - .0025 * np.sin(P[:, 2] * 500), .001))(mx(G.straight(P)))
    end = lambda P: (lambda q: smax(np.abs(q[:, 0] - .012 - .3 * (q[:, 2] - 1.434)) - .0050 - .12 * (1.446 - q[:, 2]), np.maximum(np.abs(q[:, 1] + .2480 + .25 * (q[:, 2] - 1.446)) - .0014, np.maximum(1.4270 - q[:, 2], q[:, 2] - 1.4500)), .001))(G.straight(P))
    arm = temple(h, .0048, flat=1.4)
    wr = lambda P: np.maximum(arm(P) - F(.0046), np.maximum(P[:, 0], np.abs(P[:, 1] - h[1] - .024) - .0150)) - .0009 * np.sin(P[:, 1] * 700 + P[:, 2] * 240)

    def tape_p(c):
        col = mix(hexc("#E9E1CD"), hexc("#B9AC8C"), step(.35, .75, vnoise(c.P, 120, 3)) * .6)
        col = mix(col, hexc("#7E6E52"), step(.60, .20, c.ao) * .5 + step(.66, .80, fbm(c.P, 60, 3, 4)) * .35)
        return dict(col=col, rough=.85)
    crack = lambda P: (lambda g: np.maximum(np.minimum.reduce([np.abs(polyline(g[:, [0, 2]], l)[0]) - .00085 for l in ([(.044, -.020), (.026, -.013), (.017, -.020), (.004, -.012)], [(.026, -.013), (.022, .002), (.028, .012)], [(.017, -.020), (.012, -.036)])]),
                                                       np.maximum(np.maximum(np.abs(g[:, 1] + .0010) - .0010, s(g) + .001), P[:, 0])))(G(P))
    return add_glasses(av, [(frame, lambda c: plastic(c, 5)), (br, lambda c: plastic(c, 5)), (tp, tape_p), (end, tape_p), (wr, tape_p), (crack, SHINE), (glint(G, lambda g: s(g) + .004), SHINE)], 1700, .0024)


def glasses_aviator():
    """Guard 1's mirrored sunglasses. A: metal."""
    av = Gear("Glasses_Aviator", "Aynalı Pilot Gözlüğü", ("#F2B63C",), follow=GFOLLOW)
    G = Lens((.1060, -.2250, 1.4570), (-6, 0, 14))

    def s(g):
        x, z = g[:, 0], g[:, 2]
        w = np.where(x > 0, .0560, .0500) * (1 - .16 * np.clip(-z / .04, 0, 1) * np.where(x > 0, 1, .10))
        h = np.where(z > 0, .0320, .0480)
        return ((np.abs(x / w) ** 2.6 + np.abs((z + .08 * np.abs(x)) / h) ** 2.6) ** (1 / 2.6) - 1) * .040
    h = G.at(.0560, .0170, .002)

    def rims(P):
        g = G(P)
        d = np.minimum(rim(g, s(g), .0052, .0054, .002), sphere(mx(P), h, .0072))
        a = G.at(-.0400, .0290, -.001)
        d = np.minimum(d, chain(mx(P), curve([a, (.035, -.2405, 1.4860), (0, -.2400, 1.4850)], 3), [.0048] * 7))                                    # sweat bar
        return np.minimum(d, temple(h, .0042)(P))

    def lens_p(c):
        g = G(c.P)
        t = g[:, 2] / .038 + .22 * g[:, 0] / .05
        l = mix(hexc("#D88A34"), hexc("#6A3018"), step(-.10, -.95, t))
        l = mix(l, mix(hexc("#F5DCA4"), hexc("#2E6EA8"), step(-.05, .75, t)), step(-.12, -.06, t))
        l = mix(l, hexc("#1E3A5C"), step(-.02, -.10, t + .06 * np.sin(g[:, 0] * 190)) * step(-.20, -.12, t) * .85)       # skyline
        q = g[:, 0] * .75 + g[:, 2] * .65
        l = mix(l, A(1, 1, 1), np.clip(bell(q, -.012, .0055) + .6 * bell(q, .004, .0024), 0, 1) * .75)
        scr = step(.0007, .0002, np.abs(g[:, 0] + .4 * g[:, 2] - .020 - .004 * np.sin(g[:, 2] * 90))) * (np.abs(g[:, 2] + .012) < .010)
        return dict(col=mix(l, hexc("#F4E9D0"), scr * .7), rough=.07, metal=.40)
    gm = lambda c: tint_metal(c, 0, 4, .20)
    return add_glasses(av, [(rims, gm), (nose_bridge(G, -.0490, -.004, .0038, top=1.4490), gm), (pane(G, s, .006, .056), lens_p)], 1700, .0024)


def glasses_shades():
    """The club trader's sunglasses. A: frame. B and C: lower and upper half of the lens (make both dark for plain sunglasses)."""
    av = Gear("Glasses_Shades", "Güneş Gözlüğü", (dye("#1E1A24", 1.05), "#FF8A1E", "#C8208A"), follow=GFOLLOW)
    G = Lens((.1075, -.2265, 1.4560), (-5, 0, 15))

    def s(g):
        U = np.abs(np.stack([g[:, 0], g[:, 2] + .10 * g[:, 0]], 1)) - A(.0560 - .019, .0370 - .019)
        return np.sqrt((np.maximum(U, 0) ** 2).sum(1)) + np.minimum(U.max(1), 0) - F(.019)
    h = G.at(.0590, .0130, .002)

    def frame(P):
        g = G(P)
        d = smin(rim(g, s(g), .0054, .0060, .003), ell(mx(P), h, (.0090, .0085, .0100)), .006)
        return np.minimum(d, temple(h, .0052, flat=1.6)(P))
    return add_glasses(av, [(frame, lambda c: plastic(c, 7)), (nose_bridge(G, -.0540, .006, .0058, top=1.4515), lambda c: plastic(c, 7)), (pane(G, s, .009, .060), shades_paint(G, .037, "#F4F0EA", "#D9D4CE", (1, 2)))], 1650)


def glasses_hippie():
    """The stoner's round glasses, slipped down a little; one hinge is held by tape. A: wire. B: lens."""
    av = Gear("Glasses_Hippie", "Hippi Gözlüğü", ("#D9A63E", "#8E46C8"), follow=GFOLLOW)
    G = Lens((.1020, -.2300, 1.4400), (-9, 0, 10))
    s = lambda g: np.hypot(g[:, 0], g[:, 2]) - .0445
    h = G.at(.0455, .0100, .001)

    def frame(P):
        g = G(P)
        return np.minimum(np.minimum(rim(g, s(g), .0050, .0046, .004), sphere(mx(P), h, .0068)), temple(h, .0046)(P))
    arm = temple(h, .0046)
    tape = lambda P: np.maximum(arm(P) - F(.0038), np.maximum(P[:, 0], np.abs(P[:, 1] - h[1] - .020) - .0120)) - .0007 * np.sin(P[:, 0] * 900 + P[:, 2] * 300)
    gm = lambda c: tint_metal(c, 0, 4)
    return add_glasses(av, [(frame, gm), (nose_bridge(G, -.0440, .006, .0038), gm), (pane(G, s, .009, .050), shades_paint(G, .044, "#FFE9F6", "#C9C2D4")),
                            (tape, lambda c: dict(col=mix(hexc("#E8E0CC"), hexc("#B0A488"), step(.3, .7, vnoise(c.P, 300, 3)) * .6), rough=.8))])


def glasses_reading():
    """The guard ship trader's half moons, low on the nose: he looks over them. A: frame."""
    av = Gear("Glasses_Reading", "Okuma Gözlüğü", (dye("#7A4424", 1.05),), follow=GFOLLOW + ("NoseUp",))
    G = Lens((.1010, -.2330, 1.4165), (-12, 0, 9))
    s = lambda g: smax(np.hypot(g[:, 0], g[:, 2] * 1.15) - .0385, g[:, 2] - .0125, .008)
    h = G.at(.0370, .0090, .001)

    def frame(P):
        g = G(P)
        return np.minimum(np.minimum(rim(g, s(g), .0038, .0046, .002), sphere(mx(P), h, .0062)), temple(h, .0043)(P))
    a = G.at(-.0350, .0100, -.001)
    br = curve([a, (.040, -.2430, 1.4440), (.018, -.2430, 1.4500), (0, -.2425, 1.4505)], 4)

    def lens_p(c):
        g = G(c.P)
        q = g[:, 0] * .7 + g[:, 2] * .7
        col = mix(hexc("#BFD8DA"), hexc("#8FB4BC"), step(.02, -.03, g[:, 2]))
        return dict(col=mix(col, hexc("#FFFFFF"), (bell(q, .004, .0050) + .6 * bell(q, .016, .0022)) * .8), rough=.07)

    def horn(c):
        r = plastic(c, 3)
        return dict(r, col=r["col"] * mix(F(.70), F(1.1), step(.45, .7, vnoise(c.P, 90, 3)))[:, None])
    return add_glasses(av, [(frame, horn), (lambda P: chain(mx(P), br, [.0042] * len(br)), horn), (pane(G, s, .004, .045, .0016), lens_p)], 1600, .0024)


def glasses_eyepatch():
    """A patch over his right eye, its strap round the head. A: leather."""
    av = Gear("Glasses_Eyepatch", "Göz Bandı", (dye("#2B2422", 1.0),))
    dress = lambda P: smin(base.skull(P), ell(P * A(-1, 1, 1), (E[0], E[1], E[2] + .002), (.0840, .0785, .0840)), .030)                         # skin with the eye under it, eyelids and big eyes included
    OUT = [(-.166, 1.472), (-.160, 1.494), (-.130, 1.508), (-.090, 1.512), (-.056, 1.502), (-.041, 1.484), (-.042, 1.456), (-.055, 1.424), (-.082, 1.390), (-.108, 1.378), (-.136, 1.394), (-.158, 1.432)]
    OUT = [tuple(p) for p in curve(OUT + [OUT[0]], 4)[:-1]]
    reg = lambda P: np.where(P[:, 1] < -.04, polygon(P[:, [0, 2]], OUT), 9).astype(F)

    def patch_(P):
        g = reg(P)
        return np.minimum(smax(np.abs(dress(P) - F(.0040)) - F(.0030), g, .004), np.hypot(g + .0035, dress(P) - .0062) - .0036)                      # welted edge
    n = A(-.209, -.043, 1) / F(math.sqrt(1 + .209 ** 2 + .043 ** 2))
    pl = lambda P: (P - A(0, .04, 1.527)) @ n                                                        # plane of the strap: over his left brow, over his right ear
    strap = lambda P: smax(np.maximum(np.abs(np.minimum(dress(P), base.skull(P)) - F(.0022)) - F(.0021), np.abs(pl(P)) - .0085 + .0008 * np.sin(P[:, 0] * 40)), -.0035 - reg(P), .001)

    def paint(c):
        P = c.P
        g, st = reg(P), reg(P) > .001
        col = mix(GREY * .92, LT, step(.45, .75, fbm(P, 24, 3, 3)) * .4 + np.clip(c.edge, 0, 1) * .5)
        col = mix(col, GREY * .5, step(.86, .98, ridged(P, (16, 16, 110), 3)) * .4)
        o = tinted(col, 1, rough=.55)
        th = np.where(st, stitches(np.abs(pl(P)) - .0058, np.arctan2(P[:, 0], -(P[:, 1] - .04)) * .22, .0080, .0010) * .6, stitches(g + .0105, np.arctan2(P[:, 0] + .104, P[:, 2] - 1.445) * .055, .0080, .0012) * .9)
        return over(o, dict(col=hexc("#B9A88A"), rough=.85), th)
    KN = snap(lambda P: base.skull(P) - F(.007), A(.030, .272, 1.527 + .209 * .03 + .043 * .232)[None], 8)[0]
    knot = lambda P: np.minimum(ell(P, KN, (.013, .009, .010)), np.minimum(*[cone(P, KN, KN + A(s * .018, .004 - .010 * (s < 0), -.034 - .008 * s), .0042, .0036) for s in (1, -1)]))
    T.many(av, "patch", [(patch_, paint), (strap, paint), (knot, paint)], ((-.27, -.25, 1.36), (.27, .31, 1.62)), 1650, "Head", .0026, cast=False, hide=False, uv=1.2)
    return av


def glasses_goggles():
    """Welding goggles worn over the eyes. A: strap. B: lens."""
    av = Gear("Glasses_Goggles", "Kaynakçı Gözlüğü", (dye("#5A3A24"), "#2E5A3C"))
    av.bury = .040
    G = Lens((.1000, -.2300, 1.4480), (-4, 0, 9))
    rg = lambda g: np.hypot(g[:, 0], g[:, 2])
    R0 = lambda g: .0560 + .0220 * step(.012, .085, g[:, 1])

    def cup(P):
        g = G(P)
        d = smax(rg(g) - R0(g), np.maximum(.001 - g[:, 1], g[:, 1] - .125), .006)
        d = d + .0016 * np.abs(np.sin(g[:, 1] * 230)) * step(.020, .030, g[:, 1])                    # folds of the leather bellows
        return np.maximum(smax(d, .004 - mx(P)[:, 0], .004), -base.skull(P) - .036)

    def ring(P):
        g = G(P)
        r, a = rg(g), np.arctan2(g[:, 0], g[:, 2])
        d = smax(np.abs(r - .0530) - .0085 - .0012 * np.sin(a * 20) * (r > .055), np.abs(g[:, 1] + .0020) - .0105, .003)
        return np.minimum(d, smax(np.abs(r - .0480) - .0040, np.abs(g[:, 1] + .0110) - .0040, .002))
    lens = lambda P: (lambda g: np.maximum(np.abs(g[:, 1] + .0060) - .0030, rg(g) - .0475))(G(P))
    links = lambda P: np.minimum.reduce([cone(mx(P), (.0, -.2440, 1.4620 + z), (.046, -.2430, 1.4640 + z), .0036, .0036) for z in (.006, -.006)] + [ell(mx(P), (.0450, -.2430, 1.4640), (.0070, .0060, .0130)), ell(P, (0, -.2440, 1.4620), (.0060, .0052, .0125))])
    zc = lambda P: np.interp(P[:, 1], [-.20, -.14, .04, .10, .27], [1.448, 1.456, 1.4960, 1.4980, 1.4900]).astype(F)
    strap = lambda P: smax(np.maximum(np.abs(base.skull(P) - F(.0052)) - F(.0042), np.abs(P[:, 2] - zc(P)) - .0165), -.166 - P[:, 1], .002)
    lug = lambda P: (lambda q: smax(np.maximum(np.abs(base.skull(q) - F(.0070)) - F(.0068), np.abs(q[:, 2] - zc(q)) - .0205), np.abs(q[:, 1] + .154) - .0130, .002))(mx(P))
    bk = lambda P: (lambda q: smax(np.maximum(np.abs(base.skull(P) - F(.0110)) - F(.0024), np.abs(np.maximum(np.abs(P[:, 0] + .060) - .0190, np.abs(P[:, 2] - zc(P)) - .0190)) - .0036), .12 - P[:, 1], .001))(P)

    def leather_p(c):
        return dict(col=mix(T.leather(c, hexc("#4A3020"), hexc("#94704E"), 4), hexc("#C9A66B"), stitches(G(c.P)[:, 1] - .020, np.arctan2(G(c.P)[:, 0], G(c.P)[:, 2]) * .06, .0085, .0011) * .8), rough=.6)

    def brass(c):
        g = G(c.P)
        m = T.metal(c, hexc("#A87C3A"), hexc("#4A3216"), hexc("#EBCB82"), 5, .32)
        return dict(m, col=mix(m["col"], hexc("#2A2018"), np.clip(1 - c.ao, 0, 1) * .5 + step(.55, .75, fbm(c.P, 45, 3, 6)) * .30))

    def strap_p(c):
        col = weft(c, 6, .14)[0] * (.86 + .16 * np.sin(c.P[:, 2] * F(TAU / .0052)))[:, None]
        return tinted(mix(col, LT, stitches(np.abs(c.P[:, 2] - zc(c.P)) - .0125, np.arctan2(c.P[:, 0], -(c.P[:, 1] - .04)) * .23, .0085, .0011) * .7), 1, rough=.85)

    def lens_p(c):
        g = G(c.P)
        q = g[:, 0] * .75 + g[:, 2] * .65
        gl = np.clip(bell(q, .016, .0062) + .6 * bell(q, .0300, .0026), 0, 1) * .75
        col = mix(hexc("#8E8B86"), hexc("#E6E2DC"), step(-.045, .050, g[:, 2]))
        o = tinted(mix(col, hexc("#FFFFFF"), gl), 0, 1 - gl, rough=.07)
        spat = step(.86, .92, vnoise(c.P, 150, 7))                                                   # weld spatter
        return over(o, dict(col=hexc("#3A352E"), rough=.8), spat * .7)
    T.many(av, "goggles", [(cup, leather_p), (ring, brass), (lens, lens_p), (links, lambda c: T.metal(c, *STEEL_M, 2, .36)), (strap, strap_p), (lug, brass), (bk, brass)], ((-.27, -.27, 1.35), (.27, .31, 1.54)), 1700, "Head", .0030, cast=False, hide=False, uv=1.2)
    return av


# ================================================================================================ small things
def extra_plaster():
    """Koca's sticking plaster, a cross on the bald head."""
    av = Gear("Extra_Plaster", "Yara Bandı", tex=512)
    C = snap(base.skull, A(.092, -.110, 1.662)[None], 12, .05)[0]
    N = grad(base.skull, C[None])[0]
    B = basis(N, (.25, -1, .3))
    PR = [rotm(0, a, 0) for a in (28, -52)]
    strip = lambda P, i: (lambda q: np.maximum(np.maximum(np.maximum(np.abs(q[:, 0]) - .042, np.abs(q[:, 2]) - .0135), np.hypot(np.maximum(np.abs(q[:, 0]) - .0285, 0), q[:, 2]) - .0135), np.abs(q[:, 1]) - .03))(((P - C) @ B) @ PR[i])
    items = []
    for i in (0, 1):
        def paint(c, i=i):
            q = ((c.P - C) @ B) @ PR[i]
            col = mix(hexc("#D9A77C"), hexc("#EBC49C"), fbm(c.P, 60, 2, 3))
            col = mix(col, hexc("#A87850"), step(.0016, .0008, np.hypot(((q[:, 0] / .006) % 1 - .5) * .006, ((q[:, 2] / .006) % 1 - .5) * .006)) * .7)
            pad_ = np.maximum(np.abs(q[:, 0]) - .0145, np.abs(q[:, 2]) - .0112)
            col = mix(col, hexc("#C08E62"), bell(pad_, 0, .0012) * .7)
            return dict(col=mix(col, hexc("#8E6A4A"), step(-.004, .0, strip(c.P, i)) * .5), rough=.7)
        items.append((lambda P, i=i: smax(np.abs(base.skull(P) - F(.0034 + .0030 * i)) - F(.0030), strip(P, i), .002), paint))
    T.many(av, "plaster", items, (tuple(C - .055), tuple(C + .055)), 380, "Head", .0018, cast=False, hide=False, uv=1.)
    return av


def extra_earring():
    """Koca's ring in the left ear lobe. A: metal."""
    av = Gear("Extra_Earring", "Halka Küpe", ("#F2B63C",), follow=("EarSize", "EarOut"), tex=512)
    R = ER_ @ rotm(90, 0, 0)
    C = A(*ES) + ER_ @ A(.002, -.016, -.0765)
    ring = lambda P: torus(P, C, .0220, .0048, R)
    bead = lambda P: sphere(P, C + ER_ @ A(0, 0, -.0220), .0082)
    T.many(av, "ring", [(ring, lambda c: tint_metal(c, 0, 3, .2)), (bead, lambda c: tint_metal(c, 0, 5, .2))], (tuple(C - .042), tuple(C + .042)), 420, "Head", .0016, cast=False, hide=False, uv=1.)
    return av


def behind_ear(side, y=.030, z=1.4840, lift=.0105, rise=.17):
    """(middle, direction) of something long tucked between ear and head."""
    c = A(*on_side(y, z, lift))
    n = grad(base.skull, c[None], .004)[0]
    d = np.cross(n, A(0, 0, 1))
    d = d / norm(d[None])[0] * (1 if d[1] < 0 else -1) + A(0, 0, -rise)
    d = d - n * (d @ n)
    d = d / norm(d[None])[0]
    s = A(side, 1, 1)
    return c * s, d * s


def rod(P, c, d):
    """(length along d from c, distance from the axis, side vector) of points near a rod."""
    q = P - c
    t = q @ d
    r = q - t[:, None] * d
    return t, norm(r), r


def extra_cigear():
    """A cigarette behind his right ear."""
    av = Gear("Extra_CigEar", "Kulak Arkası Sigara", tex=512)
    C, D = behind_ear(-1, z=1.4950, lift=.0125)
    C = C + D * F(.012)

    def cig(P):
        t, r, _ = rod(P, C, D)
        return smax(r - .0094 - .0004 * vnoise(P, 90, 3), np.abs(t) - .0660, .0012)

    def paint(c):
        t, r, _ = rod(c.P, C, D)
        col = mix(hexc("#F1ECE0"), hexc("#D9D0BC"), fbm(c.P, 60, 2, 3) * .6)
        col = mix(col, hexc("#C9BFA8"), bell((t / .010) % 1, .5, .06) * .15)
        f = step(-.0265, -.0275, t)
        fl = mix(hexc("#D08A3C"), hexc("#E8B87A"), step(.55, .75, vnoise(c.P, 420, 5)))
        col = mix(mix(col, fl, f), hexc("#B8862E"), bell(t, -.0255, .0011))
        end = step(.0645, .0655, t)
        return dict(col=mix(col, mix(hexc("#7A4A22"), hexc("#A8743A"), vnoise(c.P, 900, 3)), end), rough=.8)
    e = np.abs(D) * F(.07) + F(.014)
    av.add(Part("cig", cig, (tuple(C - e), tuple(C + e)), paint, 300, None, "Head", .0018, uv=1., cast=False, hide=False))
    return av


def extra_match():
    """Guard 1's match in the right corner of the mouth."""
    av = Gear("Extra_Match", "Ağızda Kibrit", follow=("MouthWide", "MouthCurve"), tex=512)
    x = -.050
    y = float(front(base.skull, x, float(MZ(abs(x))))[0][1])
    P0, P1 = A(x + .012, y + .018, float(MZ(abs(x))) + .001), A(x - .034, y - .070, float(MZ(abs(x))) - .010)
    match = lambda P: smax(cone(P, P0, P1, .0046, .0044), -9 - P[:, 0], .001)
    head_ = lambda P: ell(P, P1, (.0072, .0088, .0072))
    wood_ = lambda c: dict(col=mix(hexc("#E6C894"), hexc("#B98E54"), step(.4, .8, vnoise(c.P, (300, 60, 300), 3)) * .7 + .3 * step(.03, .0, norm(c.P - P0))), rough=.8)
    red = lambda c: dict(col=mix(hexc("#B8322A"), hexc("#7E1C18"), step(.4, .7, vnoise(c.P, 260, 4)) * .6), rough=.85)
    T.many(av, "match", [(match, wood_), (head_, red)], (tuple(np.minimum(P0, P1) - .014), tuple(np.maximum(P0, P1) + .014)), 230, "Head", .0016, cast=False, hide=False, uv=1.)
    return av


# ---- things round the neck lie on `lay`: 3 cm outside the bare trunk and a wide collar, so any top fits under them
def lay(P):
    return smin(base.torso(P), cone(P, (0, .098, 1.02), (0, .076, 1.26), .104, .101), .045) - F(.030)


def w_overcoat(P):
    """OverCoat: lifts what hangs round the neck 26 mm further out, over collars, hoods and lapels that are thicker than the 3 cm it lies on by itself."""
    g = grad(lay, P, .018)
    return g / (norm(g)[:, None] + F(1e-6)) * F(.026)


OWN_SHAPES = dict(OverCoat=w_overcoat)                                                              # not in the kit: only the neck pieces have it, the game sets it by the top that is worn


def neck_loop(rows, n, lift=0.):
    """A closed line on `lay` round the neck. rows: (degrees from the front, height); mirrored. Returns n points at even distances."""
    a = np.radians(np.linspace(-180, 180, 241))
    z = np.interp(np.degrees(np.abs(a)), [r[0] for r in rows], [r[1] for r in rows])
    z = np.convolve(np.concatenate([z[-13:-1], z, z[1:13]]), np.hanning(27)[1:-1] / np.hanning(27).sum(), "same")[12:-12]
    o = []
    r = np.linspace(.06, .36, 400)
    for i in range(len(a)):
        p = np.stack([np.sin(a[i]) * r, .085 - np.cos(a[i]) * r, np.full(400, z[i])], 1).astype(F)
        o.append(p[np.where(lay(p) < lift)[0][-1]])
    o = np.array(o, F)
    s = np.concatenate([[0], np.cumsum(norm(np.diff(o, axis=0)))])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, o[:, k]) for k in range(3)], 1).astype(F), float(s[-1])


def extra_chain():
    """Koca's chain with a padlock round the neck. A: chain. B: lock."""
    av = Gear("Extra_Chain", "Kilitli Zincir", ("#C9C6C0", "#D9A544"), follow=("OverCoat",))
    ROW = [(0, .990), (18, 1.012), (40, 1.085), (62, 1.140), (90, 1.172), (130, 1.176), (180, 1.166)]
    _, L = neck_loop(ROW, 10)
    n = int(round(L / .0225 / 2)) * 2
    LK, L = neck_loop(ROW, n, .0085)

    def links(P):
        d = np.full(len(P), 9, F)
        for i, c in enumerate(LK):
            m = np.where(norm(P - c) < .036)[0]
            if len(m):
                t = LK[(i + 1) % n] - LK[i - 1]
                B = basis(grad(lay, c[None], .01)[0], t)
                if i % 2:
                    B = np.stack([B[:, 1], -B[:, 0], B[:, 2]], 1)
                q = (P[m] - c) @ B
                q = np.stack([q[:, 0], np.clip(np.abs(q[:, 2]) - .0062, 0, None) * np.sign(q[:, 2]), q[:, 1]], 1)
                a = np.hypot(q[:, 0], q[:, 1]) - F(.0092)
                d[m] = np.minimum(d[m], np.hypot(a, q[:, 2]) - F(.0042))
        return d
    KC, KN = front(lay, 0, .938)
    KB = basis(KN) @ rotm(0, 7, 0)
    kq = lambda P: (P - KC - KN * F(.018)) @ KB

    def padlock(P):
        q = kq(P)
        d = box(q, (0, 0, 0), (.032, .0135, .028), .007)
        return np.minimum(d, np.maximum(torus(np.stack([q[:, 0], np.where(q[:, 2] > .036, q[:, 2] - .036, 0), q[:, 1]], 1), (0, 0, 0), .0195, .0054), .010 - q[:, 2]))

    def lock_p(c):
        q = kq(c.P)
        m = tint_metal(c, 1, 5, .34)
        k = np.minimum(np.hypot(q[:, 0], q[:, 2] - .003) - .0055, np.maximum(np.abs(q[:, 0]) - .0024, np.abs(q[:, 2] + .006) - .0092))
        ed = bell(np.maximum(np.abs(q[:, 0]) - .0255, np.abs(q[:, 2]) - .0215), 0, .0014) * .6
        o = dict(m, col=mix(m["col"], m["col"] * .45, ed))
        o = over(o, dict(col=hexc("#17110B"), rough=.8), step(.0008, -.0005, k) * (q[:, 1] > 0))
        return over(o, T.metal(c, *STEEL_M), (q[:, 2] > .0285).astype(F))
    rust = lambda c: over(tint_metal(c, 0, 3, .30), dict(col=hexc("#7A4A2A"), rough=.8, metal=.2), step(.58, .78, fbm(c.P, 40, 3, 5)) * .45)
    T.many(av, "chain", [(links, rust), (padlock, lock_p)], ((-.22, -.24, .88), (.22, .30, 1.22)), 2200, None, .0028, cast=False, hide=False, uv=1.1, smooth=6)
    return av


def extra_towel():
    """A towel round the neck, both ends on the chest. A: cloth. B: stripes."""
    av = Gear("Extra_Towel", "Havlu", (dye("#E6E1D6", 1.17), dye("#2F5E8C")), follow=("OverCoat",))
    half = [(0, .235, 1.176), (.062, .222, 1.182), (.112, .172, 1.186), (.134, .100, 1.180), (.132, .030, 1.150), (.124, -.040, 1.090), (.117, -.080, 1.020), (.113, -.110, .940), (.111, -.115, .850)]
    pts = []
    for p in curve(half, 5):                                                                        # laid on the body
        p = snap(lambda P: lay(P) - F(.011), p[None], 12, .03)[0]
        pts.append(p)
    C = np.array(pts, F)
    END = {1: .938, -1: .905}
    W = .056

    def uv(P):
        q = mx(P)
        d, al, _, _ = T.tube3(q, C)
        i = np.argmin(np.stack([norm(q - c) for c in C[::3]]), 0)
        T_ = np.gradient(C, axis=0)[::3][i]
        n = grad(lay, q, .006)
        sd = np.cross(n, T_)
        sd = sd / (norm(sd)[:, None] + F(1e-6))
        return ((q - C[::3][i]) * sd).sum(1), al, q

    def low(P):
        return np.where(P[:, 0] > 0, END[1], END[-1]) + .006 * np.sin(P[:, 0] * 45)

    def towel(P):
        u, al, q = uv(P)
        fold_ = .0085 * np.cos(u * F(TAU / .060) + 1.1 * np.sin(al * 11) + .8) + .0040 * np.cos(u * F(TAU / .026) + 2 * vnoise(P, 14, 5))
        lift = .0125 + fold_ * step(W + .004, W - .02, np.abs(u)) + .004 * vnoise(P, 11, 4)
        w = W + .006 * np.sin(al * 23) + .004 * np.sin(al * 51 + 1)
        k = np.abs((u / .0095) % 1 - .5) * 2                                                         # the fringe
        e = low(P) - P[:, 2] + .0050 * step(.30, .65, k) * (P[:, 1] < .05)
        return smax(np.abs(lay(P) - lift) - F(.0068), np.maximum(np.abs(u) - w, np.where(P[:, 1] < .05, e, -9)), .005)

    def paint(c):
        P = c.P
        u, al, q = uv(P)
        col = weft(c, 4, .05, 1.17)[0] * (.88 + .20 * vnoise(P, 520, 5))[:, None]
        v = np.where(P[:, 1] < .05, P[:, 2] - low(P), 9)
        s = np.zeros(len(P), F)
        for a_, t in ((.052, .0110), (.074, .0040), (.030, .0040)):
            s = np.maximum(s, step(t, t - .0014, np.abs(v - a_)))
        col = mix(col, GREY * (.90 + .2 * vnoise(P, 420, 3))[:, None], s)
        col = mix(col, col * .72, bell(v, .0165, .0014) * .8)
        col = mix(stains(col, c, 23, .16, hexc("#A08A62")), hexc("#8F7E64"), step(.5, .1, c.ao) * .2)
        return tinted(col, 1 - s, s, rough=.95)
    det = lambda P: .0011 * vnoise(P, 480, 5) + .0006 * vnoise(P, 230, 6)
    av.add(Part("towel", towel, ((-.24, -.25, .83), (.24, .32, 1.27)), paint, 2200, det, None, .0044, uv=1.05, hide=False, smooth=5))
    return av


def extra_scarf():
    """The black market trader's scarf round the neck, knotted on his left. A: cloth. B: pattern."""
    av = Gear("Extra_Scarf", "Boyun Fuları", (dye("#A8322C"), dye("#F0DDB6", 1.15)), follow=("OverCoat",))
    C0 = A(0, .084, 1.166)

    def ring(P):
        q = P - C0
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0], q[:, 1])
        fr = .5 + .5 * np.cos(a)
        zz = q[:, 2] + .030 * fr ** 2 - .010 * (1 - fr)
        R = .137 + .014 * fr
        d = np.hypot((r - R) / 1.12, zz * .82) - .0300
        t = np.arctan2(zz, r - R)
        d = d - .0080 * np.abs(np.sin(t * 2 + a * 1.5 + 1.2 * vnoise(P, 10, 5))) ** 1.4 - .0020 * np.sin(t * 9 + a * 4)
        return d, a, t

    def body_d(P):
        return smax(ring(P)[0], -(lay(P) + F(.034)), .006)
    KA = math.radians(24)
    KP = C0 + A(math.sin(KA) * .176, -math.cos(KA) * .176, -.030)
    KB = basis((math.sin(KA), -math.cos(KA), .15))
    kq = lambda P: (P - KP) @ KB

    def knot(P):
        q = kq(P)
        return ell(q, (0, 0, 0), (.030, .024, .028)) - .0045 * np.abs(np.sin(q[:, 0] * 120 + q[:, 2] * 70)) ** 1.5
    pol = [[(KP[0] - .020, 1.128), (KP[0] + .012, 1.128), (KP[0] + .026, .985), (KP[0] - .040, .975)], [(KP[0] - .002, 1.128), (KP[0] + .026, 1.128), (KP[0] + .078, 1.020), (KP[0] + .020, .998)]]
    pd = lambda P, i: polygon(P[:, [0, 2]], pol[i])

    def ends(P):
        o = []
        for i in (0, 1):
            t = np.clip((1.13 - P[:, 2]) / .15, 0, 1)
            x = P[:, 0] - KP[0]
            lo = pol[i][3][1]
            fr = step(.026, .016, P[:, 2] - lo) * (np.abs(((P[:, 0] / .0085) % 1) - .5) > .28) * .005                                          # fringe
            sh = np.abs(lay(P) - .012 - .014 * i - .020 * (1 - t) - .0050 * np.sin(x * 110 / (1 + t) + i * 2)) - .0062
            o.append(np.where(P[:, 1] < .06, smax(sh, pd(P, i) + fr, .004), 9))
        return np.minimum(*o)

    def paint(c):
        _, a, t = ring(c.P)
        col, k = printed(c, a * .150, t * .036, 2, .034)
        return tinted(T.grime(col, c, np.full(len(a), .06, F), hexc("#6A4A3A")), 1 - k, k, rough=.92)

    def ends_p(c):
        P = c.P
        d = np.minimum(pd(P, 0), pd(P, 1))
        col, k = printed(c, P[:, 0], P[:, 2], 2, .034)
        s = stitches(d + .006, P[:, 2], .0085, .0011) * .85
        lo = np.minimum(np.abs(P[:, 2] - pol[0][3][1] - .030), np.abs(P[:, 2] - pol[1][3][1] - .030))
        b = step(.0030, .0020, lo)
        col, k = mix(col, weft(c, 3, .04, 1.15)[0], b), np.maximum(k, b)
        return tinted(mix(T.grime(col, c, np.full(len(d), .06, F), hexc("#6A4A3A")), LT, s), (1 - k) * (1 - s), k * (1 - s), rough=.92)
    det = lambda P: .0005 * cloth_weave(P, 1300) + .0010 * (fbm(P, 60, 2, 4) - .5)
    av.add(Part("ring", body_d, ((-.23, -.18, 1.06), (.23, .32, 1.25)), paint, 1350, det, None, .0044, uv=1.1, hide=False, smooth=5))
    T.many(av, "ends", [(knot, paint), (ends, ends_p)], ((-.03, -.24, .95), (.20, .0, 1.18)), 900, None, .0034, detail=det, uv=1.1, hide=False, smooth=5)
    return av


def extra_headphones():
    """The club trader's headphones, hung round the neck. A: shell. B: pads."""
    av = Gear("Extra_Headphones", "Kulaklık", (dye("#F4F1EA", 1.17), dye("#E8359A")), follow=("OverCoat",))
    HP, HN = front(lay, .132, 1.088)
    HN = HN * A(1, 1, 1)
    HB = basis(HN)
    HC = HP + HN * .016

    def cup(P):
        q = (mx(P) - HC) @ HB
        r = np.hypot(q[:, 0], q[:, 2])
        return np.minimum(smax(r - .058 + .012 * step(.0, .022, q[:, 1]), np.abs(q[:, 1] - .004) - .022, .008), smax(np.abs(r - .0350) - .0016, np.abs(q[:, 1] - .024) - .0035, .001))

    def cushion(P):
        q = (mx(P) - HC) @ HB
        return np.sqrt((np.hypot(q[:, 0], q[:, 2]) - .044) ** 2 + (q[:, 1] + .014) ** 2) - .0180
    S0 = HC + HB @ A(.030, .004, .046)
    BAND = curve([tuple(S0), (.180, -.010, 1.176), (.186, .070, 1.196), (.152, .180, 1.200), (.080, .246, 1.196), (0, .262, 1.194)], 5)
    band = lambda P: chain(mx(P), BAND, [.0105] * len(BAND))
    padb = lambda P: smax(chain(mx(P), BAND, [.0170] * len(BAND)) - .0012 * np.abs(np.sin(mx(P)[:, 0] * 130)), .120 - P[:, 1], .006)
    yoke = lambda P: (lambda q: np.minimum(ell(q, (.030, .006, .046), (.016, .014, .018)), ell(q, (.034, .010, .056), (.011, .012, .020))))((mx(P) - HC) @ HB)

    def cup_p(c):
        q = (mx(c.P) - HC) @ HB
        r = np.hypot(q[:, 0], q[:, 2])
        col = mix(GREY * 1.17, GREY * .95, step(.6, .3, fbm(c.P, 40, 2, 3)) * .4)
        o = tinted(col, 1, rough=.28)
        o = over(o, dict(col=hexc("#F2C22E"), rough=.3), step(.0340, .0325, r) * (q[:, 1] > .005))
        o = over(o, dict(col=hexc("#1C1822"), rough=.4), step(.0008, -.0008, star(q[:, [0, 2]], .025)) * (q[:, 1] > .005))
        o = over(o, tinted(GREY[None].repeat(len(r), 0), 0, 1, rough=.3), bell(r, .0460, .0026) * (q[:, 1] > 0))
        o = over(o, dict(col=hexc("#6A665F"), rough=.6), np.maximum(bell(r, .0350, .0008) * 0, bell(q[:, 1], .012, .0008) * (r > .05)) * .8)      # joint of the shell
        a = np.arctan2(q[:, 0], q[:, 2])
        for a0 in (.8, 2.9, 5.0):
            sc = np.hypot(q[:, 0] - .0530 * math.sin(a0) * .97, q[:, 2] - .0530 * math.cos(a0) * .97)
            o = over(o, dict(col=hexc("#4A4650"), rough=.4), step(.0032, .0024, sc) * (q[:, 1] > 0))
        scr = step(.84, .95, vnoise(c.P @ rotm(20, 35, 15), (260, 26, 40), 3)) * (q[:, 1] > .005)
        return over(o, dict(col=hexc("#7A746A"), rough=.5), scr * .4)
    pad_p = lambda c: tinted(mix(GREY * (.85 + .25 * fbm(c.P, 40, 3, 4))[:, None], LT, np.clip(c.edge, 0, 1) * .5), 0, 1, rough=.5)
    T.many(av, "phones", [(cup, cup_p), (cushion, lambda c: dict(col=T.leather(c, hexc("#1E1A24"), hexc("#5A5664")), rough=.6)), (band, lambda c: T.metal(c, hexc("#C8C6C2"), hexc("#6A6764"), hexc("#FFFFFF"), 3, .25)), (padb, pad_p),
                          (yoke, lambda c: dict(col=mix(hexc("#1E1A24"), hexc("#6A6472"), c.edge * .6), rough=.4))], ((-.26, -.24, 1.00), (.26, .30, 1.24)), 2250, "Spine2", .0034, cast=False, hide=False, uv=1.15)
    return av


ITEMS = dict(
    Hat_Striped=hat_striped, Hat_Beanie=hat_beanie, Hat_Baseball=hat_baseball, Hat_Bandana=hat_bandana, Hat_Bucket=hat_bucket, Hat_Straw=hat_straw, Hat_Ushanka=hat_ushanka, Hat_HardHat=hat_hardhat,
    Hat_Fedora=hat_fedora, Hat_Captain=hat_captain, Hat_Boonie=hat_boonie, Hat_Rasta=hat_rasta, Hat_Visor=hat_visor, Hat_Paper=hat_paper,
    Hat_GuardRanger=hat_guardranger, Hat_GuardCap=hat_guardcap, Hat_GuardOfficer=hat_guardofficer,
    Glasses_Round=glasses_round, Glasses_Square=glasses_square, Glasses_Aviator=glasses_aviator, Glasses_Shades=glasses_shades, Glasses_Hippie=glasses_hippie, Glasses_Reading=glasses_reading, Glasses_Taped=glasses_taped,
    Glasses_Eyepatch=glasses_eyepatch, Glasses_Goggles=glasses_goggles,
    Extra_Plaster=extra_plaster, Extra_Earring=extra_earring, Extra_CigEar=extra_cigear, Extra_Match=extra_match, Extra_Chain=extra_chain, Extra_Towel=extra_towel, Extra_Scarf=extra_scarf, Extra_Headphones=extra_headphones,
)

if __name__ == "__main__":
    run(ITEMS)
