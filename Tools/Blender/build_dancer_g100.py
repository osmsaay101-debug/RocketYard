"""
G-100: the stage dancer of the club ship, fully dressed: high-collared silk blouse, closed velvet vest, sash, coin scarf over a long
baggy salvar, slippers. Tools and method: build_traders_g50.py and character_kit_g50.py (only imported), bones: the prisoner V3 skeleton.

  blender -b --factory-startup -P Tools/Blender/build_dancer_g100.py -- [clay|paint|mesh] [anim | Dance Bored Walk Thanks Huff] [pics] [sheets] [tex=4096] [tile=520] [small=300]
    clay   shape only, grey, into the preview folder (only=head,hair,.. for single parts)       mesh   shape, weights, UVs, textures       paint  textures again, shape and UVs kept
    anim   all five clips (or name them), each with its numbers and a contact sheet; sheets: only those, from the files that exist
    pics   front / side / back / face pictures

Writes SourceArt/Art/Characters/G50/SK_Club_Dancer.fbx, Anim_Club_Dancer_<Clip>.fbx, Textures/T_Club_Dancer_BC/N/ORM.png;
pictures go to Saved/G50/char (or the folder in G50_PREVIEW).
The clips stay at the origin, 30 frames a second. Dance is 16 s for music at 120 BPM: a beat is 15 frames, a bar 60.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403
from build_guards_g54 import Arms, Mane, folded, rumple  # noqa: E402
from build_traders_b_g50 import wisps  # noqa: E402

NAME = "Club_Dancer"
SK = hexc("#D79C72")
TEAL, TEAL_LT, TEAL_DK = hexc("#12898C"), hexc("#4FC9C4"), hexc("#08484F")
ROSE, ROSE_LT, ROSE_DK = hexc("#C02A5C"), hexc("#F2799A"), hexc("#6A1030")
PLUM, PLUM_LT, PLUM_DK = hexc("#3B1E5E"), hexc("#7E55AE"), hexc("#1E0E34")
HAIR, HAIR_LT = hexc("#24130F"), hexc("#7A4327")
CREAM = hexc("#F0E4CE")


# ================================================================================================ small things in large numbers
class Coins:
    """Many round coins as one volume. at: (n, 3) middles, out: (n, 3) where their faces look, r: radius."""
    def __init__(self, at, out, r, half=.0021):
        self.C, self.r, self.half = np.array(at, F), np.broadcast_to(np.array(r, F), (len(at),)), F(half)
        self.B = np.stack([basis(o) for o in out])

    def loc(self, P):
        k = np.empty(len(P), np.int64)
        for i in range(0, len(P), 20000):
            q = P[i:i + 20000]
            k[i:i + 20000] = (((q[:, None] - self.C[None]) ** 2).sum(2) - self.r[None] ** 2).argmin(1)
        return np.einsum("ni,nij->nj", P - self.C[k], self.B[k]), self.r[k], k

    def sdf(self, P):
        q, r, _ = self.loc(P)
        rr = np.hypot(q[:, 0], q[:, 2])
        rim = np.hypot(rr - r + .0016, q[:, 1]) - self.half * F(1.25)
        return np.minimum(smax(rr - r, np.abs(q[:, 1]) - self.half, .001), rim)

    def relief(self, P):
        q, r, k = self.loc(P)
        rr = np.hypot(q[:, 0], q[:, 2])
        a = np.arctan2(q[:, 2], q[:, 0])
        h = .0006 * step(.0008, -.0008, rr - r * (.36 + .13 * np.cos(a * 6)))
        return h + .0005 * bell(rr, r * .72, r * .06) + .0003 * (np.sin(a * 22) > 0) * bell(rr, r * .86, r * .07)

    def paint(self, c):
        q, r, k = self.loc(c.P)
        m = metal(c, seed=4, rough=.22)
        rr = np.hypot(q[:, 0], q[:, 2]) / r
        tone = (.90 + .22 * vnoise(np.stack([k * 3.7, k * 0., k * 0.], 1).astype(F), 1., 5))[:, None]
        m["col"] = mix(m["col"] * tone, GOLD_DK, np.clip(bell(rr, .60, .06) + .8 * bell(rr, .84, .05), 0, 1) * .55)
        return m


def around(sdf, a, z, y0=.080, far=.42):
    """Point and normal of an upright volume seen from its middle axis: a degrees, 0 = front, + = his left."""
    ds = A(math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)
    t = np.linspace(far, .02, 500)
    p = (ds[None] * t[:, None] + A(0, y0, z)).astype(F)
    p = p[np.argmax(sdf(p) < 0)]
    n = grad(sdf, p[None], .006)[0]
    return p, n


def flat_charts(ch, rounds=6):
    """unfold() of the guards for a body with much loose hair: charts full of holes cannot be unwrapped, those are simply looked at from
    straight above. Faces that still land on others get charts of their own."""
    seams = ch._seams

    def f(me, nf, pid):
        seams(me, nf, pid)
        get = lambda what, d, t: (lambda a: (what.foreach_get(d, a), a)[1])(t)
        T_ = get(me.loops, "vertex_index", np.empty(len(me.loops), np.int32)).reshape(-1, 3)[:nf]
        fe = get(me.loops, "edge_index", np.empty(len(me.loops), np.int32)).reshape(-1, 3)[:nf]
        co = get(me.vertices, "co", np.empty(len(me.vertices) * 3, F)).reshape(-1, 3)
        n = np.cross(co[T_[:, 1]] - co[T_[:, 0]], co[T_[:, 2]] - co[T_[:, 0]])
        uv = lambda: me.uv_layers["UVMap"].data
        rest = get(uv(), "uv", np.empty(len(me.loops) * 2, F)).reshape(-1, 3, 2)

        def charts():
            seam = get(me.edges, "use_seam", np.zeros(len(me.edges), bool))
            lab = np.arange(nf)
            while True:
                m = np.full(len(me.edges), 1 << 30)
                np.minimum.at(m, fe.ravel(), np.repeat(lab, 3))
                new = np.minimum(lab, np.where(seam[fe], 1 << 30, m[fe]).min(1))
                if (new == lab).all():
                    return seam, lab
                lab = new

        def from_above(lab):
            mean = np.zeros((nf, 3), F)
            np.add.at(mean, lab, n)
            z = np.where(norm(mean[lab])[:, None] > 1e-12, mean[lab], A(0, 0, 1))                       # a chart without any area still needs a side to be seen from
            z = z / norm(z)[:, None]
            x = np.cross(np.where(np.abs(z[:, 2:]) < .9, A(0, 0, 1), A(1, 0, 0)), z)
            x /= norm(x)[:, None]
            y = np.cross(z, x)
            P = co[T_]
            U = rest.copy()
            U[:nf] = np.stack([np.einsum("nij,nj->ni", P, x), np.einsum("nij,nj->ni", P, y)], -1)
            U[:nf, :, 0] += (np.unique(lab, return_inverse=True)[1] % 97 * F(.01))[:, None]          # two charts never share a point
            assert np.isfinite(U).all()
            uv().foreach_set("uv", U.ravel())
            return (n * z).sum(1) / (norm(n) + F(1e-20))
        for k in range(rounds):
            seam, lab = charts()
            off = from_above(lab)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
            U = get(uv(), "uv", np.empty(len(me.loops) * 2, F)).reshape(-1, 3, 2)
            bad = [(a, b) for a, b in folded(U[:nf], lab) if lab[a] == lab[b]]
            print("[DANCER] folded pairs, round %d: %d in %d charts" % (k, len(bad), len(np.unique(lab))), flush=True)
            if not bad:
                break
            cut = np.zeros(nf, bool)
            for a, b in bad:
                if not (cut[a] or cut[b]):
                    cut[a if off[a] < off[b] else b] = True
            c0, c1 = np.zeros(len(me.edges), bool), np.zeros(len(me.edges), bool)
            c1[fe[cut].ravel()] = True
            c0[fe[~cut].ravel()] = True
            me.edges.foreach_set("use_seam", seam | (c0 & c1))
        from_above(charts()[1])
    ch._seams = f


def quick_pack(isl, fixed, G=512, small=26):
    """The kit's packing for a sheet with very many little charts (coins, locks): large charts search by their outline, small ones by their box."""
    raster = Character._raster
    occ0 = raster(fixed * G, G) if fixed is not None else np.zeros((G, G), bool)
    occ0[0] = occ0[-1] = True
    occ0[:, 0] = occ0[:, -1] = True
    order = sorted(range(len(isl)), key=lambda i: -np.prod(np.ptp(isl[i][1].reshape(-1, 2), 0)))
    area = sum(np.abs(np.linalg.det(np.stack([q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]], 1).astype(np.float64))).sum() / 2 for _, q in isl)
    s = math.sqrt((1 - occ0.mean()) * .74 / area)
    own = []                                             # a chart that came out as a sliver would ask for metres of sheet: it gets its own small scale
    for _, q in isl:
        e = np.ptp(q.reshape(-1, 2), 0)
        a = np.abs(np.linalg.det(np.stack([q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]], 1).astype(np.float64))).sum() / 2
        own.append(F(min(1., math.sqrt(400 * max(a, 1e-9)) / max(float(e.max()), 1e-6))) if a < .03 * e.max() ** 2 else F(1))
    print("[DANCER] %d charts, %d slivers, longest %.2f m" % (len(isl), sum(o < 1 for o in own), max(float(np.ptp(q.reshape(-1, 2), 0).max()) * float(o) for (_, q), o in zip(isl, own))), flush=True)
    while True:
        print("[DANCER] packing at %.0f px/m of 4096" % (s * 4096), flush=True)
        occ, place, Fo = occ0.copy(), [None] * len(isl), None
        for i in order:
            q, best = isl[i][1] * own[i], None
            for turned in (0, 1):
                R = np.array([[0, 1], [-1, 0]] if turned else [[1, 0], [0, 1]], F)
                r = q @ R
                lo = r.reshape(-1, 2).min(0)
                r = (r - lo) * s * G + 1
                sz = np.ceil(r.reshape(-1, 2).max(0)).astype(int) + 2
                if sz.max() >= G:
                    continue
                m = raster(r[None] if r.ndim == 2 else r, G)
                if sz.max() < small:
                    y1, x1 = np.where(m.any(1))[0].max() + 2, np.where(m.any(0))[0].max() + 2
                    S = np.zeros((G + 1, G + 1), np.int32)
                    S[1:, 1:] = occ.cumsum(0, dtype=np.int32).cumsum(1)
                    hit = S[y1:, x1:] - S[:-y1, x1:] - S[y1:, :-x1] + S[:-y1, :-x1]
                else:
                    if Fo is None:
                        Fo = np.fft.rfft2(occ.astype(F))
                    hit = np.fft.irfft2(Fo * np.conj(np.fft.rfft2(m.astype(F))), (G, G))[:G - sz[1], :G - sz[0]]
                ys, xs = np.where(hit < .5)
                if len(ys):
                    j = np.argmin(np.maximum(ys + sz[1], xs + sz[0]) + .3 * np.minimum(ys, xs))
                    sc = max(ys[j] + sz[1], xs[j] + sz[0])
                    if best is None or sc < best[0]:
                        best = (sc, xs[j], ys[j], R, lo, m)
            if best is None:
                break
            _, x, y, R, lo, m = best
            occ |= np.roll(np.roll(m, y, 0), x, 1)
            Fo = None
            place[i] = (lambda q, R=R, lo=lo, x=x, y=y, s=s, k=own[i]: (q * k @ R - lo) * F(s) + A((x + 1) / G, (y + 1) / G))
        if all(p is not None for p in place):
            print("[DANCER] packed %d charts, %.0f%% of the sheet" % (len(isl), occ.mean() * 100), flush=True)
            return G, place, s
        s *= .965


# ================================================================================================ the body and her clothes
def build():
    ch = Character(NAME)
    b = body(ch, belly=((0, .060, .850), (.134, .108, .190)), chest=((0, .090, 1.005), (.156, .114, .165)), hips=((0, .082, .670), (.176, .138, .130)),
             sh=(.060, .054), slope=(.056, .047), neck=.053, leg=(.092, .074, .064), pec=.05)
    skin_ = lambda P: smin(b.torso(P), b.neck(P), .04)
    SL = Arms(ch, (.060, .070, .076, .070, .076, .088, .090, .054), (-.02, .25, .60, .95, 1.25, 1.52, 1.72, 1.90))
    CU = Arms(ch, (.0505, .0485), (1.5, 2.2))
    arm_u = lambda P: Arms.both(P, lambda q, s, k: SL.u(q, k))

    # ---- blouse: silk, gathered at the shoulder, full over the forearm
    def solid(P):
        u, z = arm_u(P), P[:, 2]
        d = smin(skin_(P) - F(.010), SL.tube(P), .045)
        a = np.arctan2(P[:, 1] - .1, z - 1.06)
        g = (.5 + .5 * np.sin(a * 12 + 4 * vnoise(P, 9, 2) + (P[:, 0] > 0) * 3)) ** 1.6
        d = d - .0095 * g * step(1.40, 1.74, u) * (u < 2.2) - .0075 * g * bell(u, .20, .16)
        d = d - .0085 * rumple(P @ rotm(0, 0, 24), (17, 8, 8), 6) * bell(u, 1.05, .22) - .0060 * rumple(P, (9, 6, 6), 9) * bell(u, 1.45, .22)
        return d

    CZ = lambda P: 1.232 - .020 * step(.030, .0, np.abs(P[:, 0])) * (P[:, 1] < .05) + .010 * step(.02, .12, P[:, 1])                     # collar's upper edge, a notch in front
    collar = lambda P: smax(np.abs(b.neck(P) - F(.0080) - .10 * np.clip(P[:, 2] - 1.17, 0, 1)) - F(.0050), np.maximum(P[:, 2] - CZ(P), 1.150 - P[:, 2]), .004)

    def blouse(P):
        d = smax(solid(P), P[:, 2] - 1.208, .006)
        end = arm_u(P) * .20 + .9 * np.maximum(CU.tube(P), 0)              # the full sleeve closes round towards the cuff
        d = np.maximum(smax(d, end * step(.2, .3, np.abs(P[:, 0])) - 1.90 * .20, .018), .74 - P[:, 2])
        return np.maximum(d, -skin_(P) - F(.004))
    cuff = lambda P: smax(CU.tube(P), np.abs(arm_u(P) - 1.905) * .205 - .0215, .005)

    # ---- vest: closed from the sash to the collar bones
    vedge = lambda z: np.interp(z, [.70, 1.078, 1.110, 1.150, 1.19], [-.02, .0, .036, .066, .078]).astype(F)

    def vest_region(P):
        q, z = mx(P), P[:, 2]
        r = np.where(P[:, 1] < .07, vedge(z) - q[:, 0], -.05)
        r = np.maximum(r, np.where(q[:, 0] > .125 + .60 * np.maximum(P[:, 1] - .115, 0), .084 - np.hypot(P[:, 1] - .110, z - 1.075), -.05))
        r = np.maximum(r, np.where(z > 1.10, .092 - np.hypot(P[:, 0], P[:, 1] - .100), -.05))                                                         # round the neck
        return np.maximum(np.maximum(r, .780 - z), np.maximum(z - 1.200, q[:, 0] - .186))
    vb = lambda P: solid(P) - .0040 * rumple(P, (6, 6, 15), 44) * step(.02, .07, np.abs(P[:, 0])) * step(.95, .85, P[:, 2])
    vest = sheet(vb, vest_region, .0070, .0065)
    piping = lambda P: np.hypot(vb(P) - F(.0110), vest_region(P) + F(.0010)) - F(.0052)

    # the embroidery: one half, mirrored; (x from the middle, z), in front and on the back alike
    STEM = curve([(.022, .885), (.052, .905), (.070, .945), (.060, .990), (.034, 1.012)], 6)
    CURLS = [curve(c, 5) for c in ([(.068, .930), (.092, .925), (.104, .945), (.094, .962), (.083, .950)], [(.064, .975), (.088, .992), (.098, 1.018), (.084, 1.030), (.075, 1.016)],
                                   [(.052, .905), (.076, .890), (.092, .892), (.092, .908)], [(.034, 1.012), (.020, 1.030), (.024, 1.050), (.038, 1.048), (.036, 1.036)])]
    LEAVES = [(.040, .940, .0075, .0145, 40), (.078, .965, .006, .012, -70), (.046, .975, .006, .0115, 60), (.030, .908, .005, .010, -40), (.100, .985, .005, .010, 10)]

    def tulip(U, c, s, a):
        R = math.radians(a)
        q = (U - A(*c)) @ A((math.cos(R), -math.sin(R)), (math.sin(R), math.cos(R))) / F(s)
        x = np.abs(q[:, 0])
        cup = np.maximum(np.hypot(q[:, 0], q[:, 1] + .1) - .62, q[:, 1] - .25)
        side = np.maximum(np.hypot(x - .02, q[:, 1] - .1) - .66, .34 - x + .25 * q[:, 1])
        tip = np.hypot(q[:, 0] / .24, (q[:, 1] - .32) / .55) - 1
        return np.minimum(np.minimum(cup, side), tip * .24) * F(s)

    def stitchwork(P):
        """(gold lines, rose petals, teal leaves), 0..1 each"""
        U = np.stack([np.abs(P[:, 0]), P[:, 2]], 1)
        ln = np.minimum.reduce([polyline(U, STEM)[0]] + [polyline(U, c)[0] for c in CURLS])
        g = step(.0021, .0012, ln)
        t1, t2 = tulip(U, (.028, .862), .024, -8), tulip(U, (.092, 1.052), .017, 20)
        tl = np.minimum(t1, t2)
        lf = np.full(len(P), 9, F)
        for x, z, w, l, a in LEAVES:
            R = math.radians(a)
            q = (U - A(x, z)) @ A((math.cos(R), -math.sin(R)), (math.sin(R), math.cos(R)))
            lf = np.minimum(lf, np.maximum(np.abs(q[:, 0]) - w * (1 - (q[:, 1] / l) ** 2), np.abs(q[:, 1]) - l))
        on = ((np.abs(P[:, 0]) < .15) & (P[:, 2] < 1.09)).astype(F)
        g = np.maximum(g, np.maximum(step(.0016, .0008, np.abs(tl + .0008)), step(.0014, .0006, np.abs(lf + .0004)))) * on
        dots = np.hypot((U[:, 0] / .026) % 1 - .5, (U[:, 1] / .026 + .5 * (np.floor(U[:, 0] / .026) % 2)) % 1 - .5) * .026
        g = np.maximum(g, step(.0026, .0016, dots) * step(.006, .010, np.minimum(np.minimum(ln, tl), lf)) * .8)
        return g, step(-.0010, -.0022, tl) * on, step(-.0006, -.0016, lf) * on

    def vest_p(c):
        P = c.P
        r = vest_region(P)
        g, pt, lf = stitchwork(P)
        v = fbm(P, (30, 30, 14), 2, 3)
        col = mix(cloth(c, PLUM, PLUM_LT, PLUM_DK, 3), PLUM_LT, np.clip(1 - np.abs((c.N * norm(c.S)[:, None])[:, 1]), 0, 1) * .22 * v)                # velvet is lighter where it turns away
        br = step(-.0175, -.0155, r) * step(-.0060, -.0075, r)                                                                                       # a woven border inside the piping
        zz = np.abs((((P[:, 0] + P[:, 2]) / .012) % 1) - .5) * 2
        col = mix(col, ROSE, br * .85)
        col = mix(col, GOLD_LT, br * step(.0022, .0010, np.abs(r + .0116 + .0028 * (zz - .5))) * .9)
        col = mix(col, GOLD, np.clip(bell(r, -.0180, .0009) + bell(r, -.0052, .0009), 0, 1) * .85)
        thread = .82 + .30 * np.sin((P[:, 0] * .8 + P[:, 2]) * 2600)[:, None]
        col = mix(col, ROSE_LT * thread, pt * .92)
        col = mix(col, TEAL_LT * .9 * thread, lf * .92)
        col = mix(col, mix(GOLD, GOLD_LT, .5 + .5 * np.sin((P[:, 0] - P[:, 2]) * 2200)), g * .95)
        mid = step(.0026, .0008, np.abs(P[:, 0])) * (P[:, 1] < .05) * (P[:, 2] < 1.08)
        col = mix(col, PLUM_DK * .6, mid * .9)
        return dict(col=col, rough=.82 - .36 * np.maximum(g, np.maximum(pt, lf)), metal=.35 * g)

    def vest_d(P):
        g, pt, lf = stitchwork(P)
        r = vest_region(P)
        return .0011 * np.maximum(g, .7 * np.maximum(pt, lf)) + .0004 * vnoise(P, 900, 2) + .0009 * step(-.0175, -.0155, r) - .0015 * step(.0035, .001, np.abs(P[:, 0])) * (P[:, 1] < .05)

    # ---- salvar: wide legs that hang over an ankle band, one low crotch between them
    LEG = curve([(.108, .080, .660, .112), (.136, .074, .520, .128), (.150, .072, .390, .131), (.160, .080, .280, .127), (.166, .092, .195, .106), (.168, .100, .128, .058)], 4)

    def sal(P):
        q, z = mx(P), P[:, 2]
        o = q * A(-1, 1, 1)
        d = smin(chain(q, LEG[:, :3], LEG[:, 3]), chain(o, LEG[:, :3], LEG[:, 3]), .05)
        d = smin(d, smin(b.torso(P), ell(P, (0, .084, .660), (.192, .150, .110)), .04) - F(.008), .07)
        a = np.arctan2(q[:, 0] - .155, -(P[:, 1] - .080))
        w = 3.0 * vnoise(P, (7, 7, 3), 5) + 2.5 * np.sin(z * 7)
        f1 = (.5 + .5 * np.sin(a * 9 + w)) ** 1.7
        f2 = (.5 + .5 * np.sin(a * 17 + 2 * w + 1)) ** 2.
        d = d - .0135 * f1 * step(.70, .50, z) * step(.10, .20, z) - .0065 * f2 * step(.32, .19, z)
        d = d - .012 * step(.17, .24, z) * step(.36, .27, z) * rumple(P, (7, 7, 16), 21)                                                            # sags over the band
        return smax(smax(d, .124 - z, .008), z - .800, .006)

    def low(V, W, ix):
        """Weights below the waist: loose cloth follows both legs near the middle and its own leg outside."""
        x, z = V[:, 0], V[:, 2]
        t = step(.72, .58, z)[:, None]
        k = step(.21, .45, z)
        wd = .012 + .120 * step(.24, .52, z)
        l = step(-1, 1, x / wd)
        h = .60 * step(.40, .68, z)
        N = np.zeros_like(W)
        N[:, ix["Hips"]] = h
        N[:, ix["LeftUpLeg"]], N[:, ix["RightUpLeg"]] = (1 - h) * l * k, (1 - h) * (1 - l) * k
        N[:, ix["LeftLeg"]], N[:, ix["RightLeg"]] = (1 - h) * l * (1 - k), (1 - h) * (1 - l) * (1 - k)
        return W * (1 - t) + N * t

    def sal_p(c):
        P, z, q = c.P, c.P[:, 2], mx(c.P)
        a = np.arctan2(q[:, 0] - .155, -(P[:, 1] - .080))
        col = cloth(c, TEAL, TEAL_LT, TEAL_DK, 4, .9)
        col = mix(col, TEAL_LT, step(.35, .85, vnoise(P @ rotm(20, 30, 0), (26, 26, 5), 6)) * .30)                                                  # the sheen of silk
        u, w = a * .13, z
        k = np.floor(w / .062)
        U = np.stack([((u / .066 + .5 * (k % 2)) % 1 - .5) * .066, ((w / .062) % 1 - .5) * .062], 1)                                                 # small gold sprigs
        r, th = np.hypot(U[:, 0], U[:, 1]), np.arctan2(U[:, 1], U[:, 0])
        g = step(.0008, -.0008, r - .0072 * (.45 + .55 * np.abs(np.cos(th * 2)))) * step(.15, .19, z)
        col = mix(col, GOLD_LT, g * .85)
        sd = np.where(q[:, 0] > .12, np.abs(P[:, 1] - .080), 9)                                                                                       # a braid down the side
        br = step(.0135, .0120, sd)
        col = mix(col, ROSE, br)
        ch_ = np.abs(((z / .022) % 1) - .5) * .022 + sd * .55
        col = mix(col, GOLD_LT, br * np.maximum(step(.0016, .0008, np.abs(ch_ - .0068)), step(.0020, .0008, np.abs(sd - .0110))) * .95)
        return dict(col=grime(col, c, .02 + .10 * step(.20, .12, z), TEAL_DK), rough=.44 - .10 * g, metal=.4 * g)
    sal_d = lambda P: .0003 * cloth_weave(P, 1500) + .0010 * (fbm(P, (30, 30, 8), 3, 5) - .5)
    ank = lambda P: (lambda q: smax(np.abs(np.hypot((q[:, 0] - .168) / .98, q[:, 1] - .102) - .0545) - .0085, np.abs(q[:, 2] - .112) - .0185, .006))(mx(P))

    def band_p(c, z0, h, along):
        """Rose band with a gold zigzag and gold edges: cuffs and ankles."""
        t = z0(c.P) / h
        col = cloth(c, ROSE, ROSE_LT, ROSE_DK, 6)
        zz = np.abs(((along(c.P) / .017) % 1) - .5) * 2
        g = np.maximum(step(.15, .07, np.abs(t - (zz - .5) * .9)), step(.72, .80, np.abs(t)))
        g = np.maximum(g, step(.22, .12, np.hypot((zz - .5) * .6, t - np.where(zz > .5, -.55, .55))) * .8)
        return dict(col=mix(col, mix(GOLD, GOLD_LT, .5 + .5 * np.sin(along(c.P) * 2600)), g * .95), rough=.6 - .25 * g, metal=.45 * g)
    ank_p = lambda c: band_p(c, lambda P: P[:, 2] - .112, .0185, lambda P: np.arctan2(np.abs(P[:, 0]) - .168, P[:, 1] - .102) * .055)
    cuff_p = lambda c: band_p(c, lambda P: (arm_u(P) - 1.905) * .205, .0215, lambda P: np.arctan2(P[:, 1] - .09, P[:, 2] - 1.048) * .050)

    # ---- sash and coin scarf
    sbase = lambda P: smin(solid(P), sal(P), .03)
    sash = lambda P: smax(sbase(P) - F(.0150) - .0075 * (.5 + .5 * np.sin((P[:, 2] + .012 * np.sin(np.arctan2(P[:, 0], -(P[:, 1] - .08)) * 2 + 1)) * 260 + 3 * vnoise(P, 9, 8))) ** 1.4 * (.5 + .7 * vnoise(P, 14, 2)),
                          np.abs(P[:, 2] - .806 - .006 * np.sin(np.arctan2(P[:, 0], -(P[:, 1] - .08)))) - .044, .012)
    az = lambda P: np.degrees(np.arctan2(P[:, 0], -(P[:, 1] - .080)))
    wrap = lambda d: np.abs((d + 180) % 360 - 180)
    HEM = lambda a: .640 - .118 * np.exp(-(wrap(a - 34) / 40) ** 2) - .100 * np.exp(-(wrap(a - 205) / 46) ** 2)                                     # two points: front left, back right
    scb = lambda P: sal(P) - F(.0100)
    scarf = lambda P: smax(np.abs(scb(P)) - F(.0060) - .0030 * rumple(P, (9, 9, 6), 31), np.maximum(HEM(az(P)) - P[:, 2], P[:, 2] - .800), .005)

    def scarf_p(c):
        P = c.P
        t = P[:, 2] - HEM(az(P))
        col = cloth(c, ROSE, ROSE_LT, ROSE_DK, 8, 1.1)
        u = np.radians(az(P)) * .19
        U = np.stack([((u / .050) % 1 - .5) * .050, ((t / .050) % 1 - .5) * .050], 1)
        r, th = np.hypot(U[:, 0], U[:, 1]), np.arctan2(U[:, 1], U[:, 0])
        fl = np.maximum(step(.0008, -.0008, r - .0100 * (.55 + .45 * np.cos(th * 5))), step(.0016, .0008, np.abs(r - .0160 - .0012 * np.cos(th * 10))) * .8) * step(.030, .036, t)
        col = mix(col, GOLD_LT, fl * .80)
        e = np.maximum(step(.0016, .0008, np.abs(t - .0055)), step(.0016, .0008, np.abs(t - .0265)))
        return dict(col=mix(col, GOLD, e * .9), rough=.62 - .2 * np.maximum(fl, e), metal=.4 * np.maximum(fl, e))
    at, out, rad = [], [], []
    for row, (dz, n, r, ph) in enumerate(((-.007, 34, .0165, 0.), (.016, 34, .0125, .5))):
        for i in range(n):
            a = (i + ph) * 360 / n
            p, nn = around(lambda P: scb(P) - F(.006), a, float(HEM(np.array([a], F))[0]) + dz)
            nn = nn * A(1, 1, .35)
            nn = nn / norm(nn[None])[0]
            at.append(p + nn * F(.0065 + .002 * row))
            out.append(nn)
            rad.append(r)
    HC = Coins(at, out, rad)
    # the knot over his left hip and its two ends
    kp, kn = around(lambda P: scb(P) - F(.006), 78, .768)
    KB = basis(kn * A(1, 1, 0))
    kq = lambda P: (P - kp - kn * F(.012)) @ KB
    knot = lambda P: (lambda q: smin(smin(ell(q, (0, .010, 0), (.026, .022, .024)), ell(q, (.018, .004, .016), (.024, .014, .012), rotm(0, -30, 0)), .008), ell(q, (-.020, .004, .012), (.024, .013, .012), rotm(0, 30, 0)), .008) - .0022 * np.sin(q[:, 0] * 420 + q[:, 2] * 200))(kq(P))

    def tails(P):
        q, d = kq(P), None
        for x, L, a in ((-.012, .150, -8), (.016, .120, 10)):
            r = (q - A(x, .006, -.008)) @ rotm(0, a, 0)
            t = np.clip(-r[:, 2] / L, 0, 1)
            w = .010 + .020 * t
            e = smax(np.maximum(np.abs(r[:, 0]) - w, np.abs(r[:, 1] - .006 * np.sin(r[:, 0] * 260 + 1) * t - .010 * t) - .0050), np.maximum(-r[:, 2] - L - .5 * r[:, 0], r[:, 2]), .004)
            d = e if d is None else np.minimum(d, e)
        return d

    # ---- slippers with a curled tip
    fq = lambda P: mx(P) - A(.170, .020, 0)

    def slipper(P):
        q = fq(P)
        ry = np.clip(np.abs(q[:, 1]) - .086, 0, None)
        o = np.sqrt((q[:, 0] / (1 - .12 * bell(q[:, 1], .02, .05))) ** 2 + ry * ry) - .055
        sole = smax(o, np.abs(q[:, 2] - .0105) - .0105, .006)
        up = smin(ell(q, (0, -.066, .024), (.057, .080, .044)), ell(q, (0, .084, .036), (.050, .056, .052)), .035)
        up = np.maximum(smax(up, -smin(ell(q, (0, .036, .088), (.040, .078, .050)), cone(q, (0, .085, .06), (0, .085, .2), .041, .041), .02), .005), .012 - q[:, 2])
        curl_ = chain(q, curve([(0, -.122, .026), (0, -.152, .030), (0, -.176, .046), (0, -.180, .070), (0, -.166, .084), (0, -.154, .076)], 4), curve([(.026,), (.018,), (.0125,), (.0095,), (.0080,), (.0070,)], 4)[:, 0])
        return np.minimum(smin(up, curl_, .018), sole)

    def slipper_p(c):
        q = fq(c.P)
        z = q[:, 2]
        col = cloth(c, PLUM, PLUM_LT, PLUM_DK, 5)
        op = np.abs(smin(ell(q, (0, .036, .088), (.040, .078, .050)), cone(q, (0, .085, .06), (0, .085, .2), .041, .041), .02))
        g = np.maximum(step(.0070, .0055, op) * (z > .02), step(.0016, .0008, np.abs(np.hypot(q[:, 0], q[:, 1] + .062) - .026 - .004 * np.cos(np.arctan2(q[:, 0], q[:, 1] + .062) * 5))) * (z > .04))
        g = np.maximum(g, step(.0130, .0110, np.abs(np.hypot(q[:, 0], q[:, 1] + .062))) * (z > .04) * (.5 + .5 * np.cos(np.arctan2(q[:, 0], q[:, 1] + .062) * 5)))
        g = np.maximum(g, step(-.128, -.134, q[:, 1]) * (np.abs((q[:, 1] + z) / .012 % 1 - .5) < .22) * .9)
        s = step(.0215, .0195, z)
        col = mix(mix(col, GOLD, g * .92), hexc("#5A3622"), s)
        return dict(col=grime(col, c, .05 + .15 * s, hexc("#4A3828")), rough=mix(.75 - .3 * g, F(.85), s), metal=.5 * g * (1 - s))
    sock = lambda P: (lambda q: smin(chain(q, [(0, .084, .150), (0, .082, .066), (0, .076, .046)], [.041, .040, .044]), cone(q, (0, .06, .046), (0, -.075, .036), .041, .040), .03))(fq(P))
    tip_ = lambda P: sphere(fq(P), (0, -.150, .0745), .0130) - .0018 * np.sin(P[:, 0] * 900) * np.sin(P[:, 2] * 900) * np.sin(P[:, 1] * 900)

    # ================================================================================================ head
    LID = .0288

    def under_eye(P, q, d):
        """Fills the hollow between the lower lid and the cheek, so nothing looks like a bag."""
        return smin(d, chain(q, [(.030, -.142, 1.452), (.064, -.150, 1.446), (.100, -.128, 1.454)], [.016, .021, .017], .012), .022)
    f = face(skull=((0, .018, 1.565), (.170, .182, .180)), jaw=((0, -.014, 1.426), (.140, .143, .112)), chin=((0, -.108, 1.346), (.050, .038, .030)), cheek=((.088, -.112, 1.432), (.048, .041, .038)),
             eye=(.0655, -.1440, 1.503), er=.0440, lid=(LID, -.02), low=.0262, bag=0, ear=.84, ridge=.007, folds=.0, nose=big_nose(.030, .58, ((0, -.213, 1.462), (.0215, .0185, .0185)), .0150, r=(.008, .010, .0135)), extra=under_eye,
             mouth=NS(z=1.376, w=.058, c=2.05, skew=.0, open=.0145, up=.0062, lo=.0088))
    E = f.E

    def teeth(P):
        """One even row, only just parted."""
        y0 = -(f.LP[5][1] + .105) * .9 - .010
        r = np.hypot(P[:, 0], (P[:, 1] + .105) * .9)
        u = np.arctan2(P[:, 0], -(P[:, 1] + .105)) * y0
        d = np.maximum(np.abs(r - y0) - .006, np.abs(P[:, 2] - f.MZ(P[:, 0]) - .0050) - .0072)
        return np.maximum(smax(d, np.abs((u / .0135) % 1 - .5) * .0135 - .0135 * .5 + .0002, .0016), P[:, 1] + .115)

    def teeth_p(c):
        y0 = -(f.LP[5][1] + .105) * .9 - .010
        u = np.arctan2(c.P[:, 0], -(c.P[:, 1] + .105)) * y0 / .0135
        return dict(col=mix(hexc("#F7F0E0"), hexc("#C9B79A"), step(.88, 1.0, np.abs(u % 1 - .5) * 2) * .5), rough=.22)

    def lashes(P):
        q = mx(P)
        t = np.linspace(-.036, .040, 9)
        z = np.minimum(LID - .02 * t - 3.0 * t * t, .036)
        R_ = f.ER + .0085
        c = np.stack([E[0] + t, E[1] - np.sqrt(np.clip(R_ * R_ - t * t - z * z, 1e-6, 1)), E[2] + z], 1)
        d = chain(q, c, [.0014, .0020, .0024, .0026, .0028, .0030, .0032, .0030, .0016])
        for i in range(2, 9):
            k = (i - 2) / 6
            tp = c[i] + A(.003 + .010 * k, -.008 - .002 * k, .010 + .003 * k)
            d = np.minimum(d, chain(q, [tuple(c[i]), tuple((c[i] + tp) / 2 + A(.001, -.002, -.0012)), tuple(tp)], [.0022, .0016, .0006]))
        return d

    def makeup(c, r):
        P, q = c.P, mx(c.P)
        fr = P[:, 1] < -.05
        e = np.hypot((q[:, 0] - .068) / 1.25, q[:, 2] - 1.512)
        up = step(1.500, 1.516, q[:, 2]) * fr
        r["col"] = mix(r["col"], hexc("#2E8F96"), step(.050, .034, e) * up * .55)
        r["col"] = mix(r["col"], hexc("#F0C878"), bell(e, .052, .008) * up * step(1.53, 1.545, q[:, 2]) * .35)
        r["col"] = mix(r["col"], hexc("#1C1014"), bell(e, .0385, .0030) * step(1.500, 1.515, q[:, 2]) * fr * .80)
        wing = polyline(q[:, [0, 2]], [(.098, 1.503), (.113, 1.512), (.122, 1.521)])[0]
        r["col"] = mix(r["col"], hexc("#1C1014"), step(.0028, .0012, wing) * fr * .85)
        lp = bell(np.abs(P[:, 0] - .012), 0, .010) * bell(q[:, 2] - f.MZ(P[:, 0]), -.0135, .0026) * (P[:, 1] < -.10)
        r["col"] = mix(r["col"], hexc("#FFE0DA"), lp * .45)
        r["rough"] = np.where((np.abs(q[:, 2] - f.MZ(P[:, 0])) < .017) & (q[:, 0] < .058), .26, r["rough"]).astype(F)
        return r

    # ---- hair: long waves from a middle parting, down her back
    X = lambda z: np.interp(z, [.86, 1.00, 1.18, 1.32, 1.46], [.085, .125, .150, .186, .208])
    YC, YR = lambda z: np.interp(z, [.86, 1.00, 1.18, 1.32, 1.46], [.245, .240, .205, .120, .036]), lambda z: np.interp(z, [.86, 1.00, 1.18, 1.32, 1.46], [.030, .046, .068, .118, .186])
    zs = np.array([.86, .93, 1.00, 1.09, 1.18, 1.25, 1.32, 1.39, 1.46, 1.54], F)
    CAPC, CAPR = A(0, .024, 1.565), A(.194, .204, .196)

    def under(P):
        q, z = mx(P), P[:, 2]
        d = ell(q, tuple(CAPC), tuple(CAPR))
        cur = loft(P, zs, X(zs) - .014, YR(zs) - .012 + .004, YC(zs))
        cur = smax(smax(cur, .935 + 1.1 * P[:, 0] ** 2 - z, .02), z - 1.56, .03)
        d = smin(d, cur, .05)
        hollow = np.maximum(ell(q, (0, -.01, 1.40), (.168, .170, .20)), z - 1.56)                                                                    # the face, and room for the neck
        d = smax(d, -hollow, .012)
        d = smax(d, -np.maximum(loft(P, [.8, 1.10, 1.22, 1.36], [.30, .30, .10, .10], [.20, .118, .10, .10], [.10, .090, .075, .05]), z - 1.38), .010)                       # nothing inside the body
        win = np.maximum(np.maximum(np.sqrt((q[:, 0] / .150) ** 2 + ((z - 1.462) / .172) ** 2) - 1, -9) * .15, P[:, 1] + .045)
        return smax(d, -win, .010)
    rnd, L = random.Random(5), []

    def cap(a, e, lift):
        """Point on the cap: a degrees round from the nose, e degrees up."""
        a, e = math.radians(a), math.radians(e)
        v = A(math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
        return CAPC + v * (CAPR + F(lift))

    def lock(a, z1, r, lift, sd, amp=1.0, a1=None):
        """One wavy lock from the parting, over the side of the head at azimuth a, down to the height z1."""
        y = -.115 + .200 * min(max((a - 40) / 130, 0), 1)
        top = A(sd * .006, y, 0)
        top[2] = CAPC[2] + CAPR[2] * math.sqrt(max(0, 1 - ((y - CAPC[1]) / CAPR[1]) ** 2)) + lift * .6
        pts, ph, lam = [tuple(top)], rnd.uniform(0, TAU), rnd.uniform(.115, .145)
        a1 = a if a1 is None else a1
        for e in (62, 40, 18):
            pts.append(tuple(cap(sd * (a * .55 + .45 * a * (1 - e / 90)), e, lift)))
        z, k = CAPC[2] - .020, 0
        while z > z1:
            t = min(max((1.50 - z) / .25, 0), 1)
            aa = math.radians(a + (a1 - a) * t)
            zz = max(z, .86)
            g = amp * (.004 + .013 * min(1, (1.56 - z) / .25))
            w, w2 = math.sin(TAU * (z / lam) + ph) * g, math.cos(TAU * (z / lam) + ph) * g * .55
            ds = A(sd * math.sin(aa), -math.cos(aa), 0)
            x, y = float(X(zz)) + lift, float(YR(zz)) + lift
            p = A(ds[0] * (x + w2) + sd * math.cos(aa) * w, float(YC(zz)) + ds[1] * (y + w2) + math.sin(aa) * w, z)
            pts.append(tuple(p))
            z -= .030
        L.append((pts, r, (sd * math.sin(math.radians(a)), -math.cos(math.radians(a)), .1)))
    for sd in (1, -1):
        for i, a in enumerate(np.linspace(74, 178, 11)):                                                                                              # the long ones
            lock(a + rnd.uniform(-3, 3), .90 + .10 * abs(math.sin(math.radians(a))) ** 3 + rnd.uniform(-.02, .05), rnd.uniform(.021, .027), .002, sd, a1=a + (100 - a) * (.45 if a < 100 else 0) + (14 if a < 100 else 0))
        for i, a in enumerate(np.linspace(84, 170, 8)):                                                                                                # shorter ones over them
            lock(a + rnd.uniform(-4, 4), rnd.uniform(1.02, 1.20), rnd.uniform(.019, .024), .012, sd, 1.15, a1=max(a, 100))
        for a, z1, r, li in ((56, 1.265, .0215, .004), (64, 1.235, .0225, .010), (72, 1.215, .0215, .006), (50, 1.315, .0165, .010)):                   # round the face
            lock(a, z1, r, li, sd, .95, a1=a + 6)
        for a0, a1, k in ((10, 60, 0), (24, 72, 1), (38, 82, 2)):                                                                                       # combed from the parting to the sides, close to the head
            pts = [(sd * .004, -.150 + .030 * k, CAPC[2] + CAPR[2] * math.sqrt(1 - ((-.150 + .030 * k - CAPC[1]) / CAPR[1]) ** 2))]
            pts += [tuple(cap(sd * (a0 + (a1 - a0) * u ** 1.3), 62 - 66 * u, .001)) for u in (.12, .36, .62, .84, 1.)]
            L.append((pts, .030, (sd * .4, -.8, .5)))
        for a0, a1, y in ((96, 158, .100), (118, 170, .122), (150, 177, .142)):                                                                        # the same behind the crown
            top = (sd * .004, y, CAPC[2] + CAPR[2] * math.sqrt(1 - ((y - CAPC[1]) / CAPR[1]) ** 2))
            L.append(([top] + [tuple(cap(sd * (a0 + (a1 - a0) * u ** .8), 62 - 70 * u, .001)) for u in (.10, .34, .60, .82, 1.)], .031, (sd * .2, .8, .5)))
    M = Mane(L, 1.45, 330, 3)
    hair = lambda P: smin(under(P), M.sdf(P), .004)

    def hair_mix(V, W, ix):
        """On the head as far as the jaw, then more and more on the back, so it lies on the shoulders when she looks round."""
        z, y = V[:, 2], V[:, 1]
        t = step(1.36, 1.16, z) * step(.02, .12, y)
        N = np.zeros_like(W)
        N[:, ix["Head"]], N[:, ix["Spine2"]] = 1 - t, t * .9
        N[:, ix["Neck"]] = t * .1
        return N
    FLY = []
    for i in range(18):
        a, z0 = math.radians(rnd.uniform(70, 290)), rnd.uniform(1.15, 1.70)
        ds, sw = A(math.sin(a), -math.cos(a), 0), rnd.uniform(-.014, .014)
        zc = min(z0, 1.46)
        p0 = A(ds[0] * float(X(zc)), float(YC(zc)) + ds[1] * float(YR(zc)), z0) if z0 < 1.5 else cap(math.degrees(a), 35, 0)
        FLY.append([tuple(p0), tuple(p0 + ds * F(.016) - A(sw * .4, 0, .03)), tuple(p0 + ds * F(.020) - A(sw, 0, .075))])

    # ---- band of coins round the head: it finds its own way over the hair and the forehead
    ga = np.linspace(-180, 180, 73)
    bz = lambda a: 1.648 + .030 * (1 - np.cos(np.radians(a))) / 2 - .010 * np.exp(-(a / 24) ** 2)
    shell = lambda P: np.minimum(hair(P), f.base(P))
    br_ = np.array([(lambda p: math.hypot(p[0], p[1] - .02))(around(shell, a, float(bz(a)), .02, .34)[0]) for a in ga])
    br_ = np.array([max(br_[(i + k) % 72] for k in (-1, 0, 1)) for i in range(73)])
    br_ = np.convolve(np.concatenate([br_[-6:-1], br_, br_[1:6]]), np.ones(5) / 5, "same")[5:-5]

    def bandq(P):
        a = np.degrees(np.arctan2(P[:, 0], -(P[:, 1] - .02)))
        return np.hypot(P[:, 0], P[:, 1] - .02) - np.interp(a, ga, br_), P[:, 2] - bz(a), a
    hband = lambda P: (lambda q: smax(np.abs(q[0] + .0005) - .0055, np.abs(q[1]) - .0095, .003))(bandq(P))

    def hband_p(c):
        r, z, a = bandq(c.P)
        zz = np.abs(((a / 6.0) % 1) - .5) * 2
        col = cloth(c, ROSE, ROSE_LT, ROSE_DK, 6)
        g = np.maximum(step(.0056, .0066, np.abs(z)), step(.0016, .0008, np.abs(z - (zz - .5) * .008)))
        return dict(col=mix(col, mix(GOLD, GOLD_LT, .5 + .5 * np.sin(a * 9)), g * .95), rough=.5 - .2 * g, metal=.6 * g)
    ha, ho, hr = [], [], []
    for i in range(-7, 8):
        a = i * 9.6
        ds = A(math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)
        r = np.interp(a, ga, br_)
        z = float(bz(a)) - .0185
        s = max(math.hypot(q[0], q[1] - .02) for q in (around(shell, a + d, z + h, .02, .34)[0] for d in (-4, 0, 4) for h in (-.009, .007)))    # clear of the hair beside it
        r2 = max(s + .003, r - .012)
        n = ds + A(0, 0, .15)
        ha.append(ds * F(r2) + A(0, .02, z))
        ho.append(n / norm(n[None])[0])
        hr.append(.0125 if i else .0165)
    HB_ = Coins(ha, ho, hr, .0019)
    gem_at = ha[7] + ho[7] * F(.003) - A(0, 0, .0010)

    # ---- earrings: a hoop with three coins
    EC = A(.181, -.010, 1.372)
    hoop = lambda P: np.minimum(torus(mx(P), tuple(EC), .0260, .0026, rotm(0, 90, 0) @ rotm(20, 0, 0)), cone(mx(P), (.181, -.010, 1.396), (.186, -.004, 1.418), .0022, .0022))
    ec = []
    for k in (-38, 0, 38):
        v = A(0, math.sin(math.radians(k)), -math.cos(math.radians(k)))
        ec.append(EC + v * F(.0370))
    EO = Coins([e * A(s, 1, 1) for e in ec for s in (1, -1)], [A(s, -.35, 0) for e in ec for s in (1, -1)], .0098, .0016)

    # ================================================================================================ parts
    ch.carrier(b.solid, ((-.66, -.26, .10), (.66, .36, 1.38)), 8)
    f.parts(ch, f.paint(SK, nred=.10, nc=(0, -.196, 1.462), blush=.42, red=hexc("#DE6A58"), lip=hexc("#C43A50"), lid_a=.06, extra=makeup), hexc("#6A3A1C"),
            f.brows([(.034, 1.597, .0042), (.062, 1.605, .0056), (.094, 1.598, .0044), (.122, 1.575, .0013)], .0065, .006), hair_paint(HAIR, HAIR_LT, 3), (.0, -1, .10), 4400, veins=.0, teeth_p=teeth_p, pupil=11.0)
    for p in ch.parts:
        if p.name == "teeth":
            p.sdf = teeth
    ch.add(Part("lashes", lashes, ((-.14, -.23, 1.48), (.14, -.09, 1.57)), flat(hexc("#120C0E"), .5), 620, None, "Head", .0016, uv=.7, cast=False, hide=False))
    ch.add(Part("hair", hair, ((-.27, -.24, .84), (.27, .34, 1.81)), M.paint(HAIR, HAIR_LT, .50, .55), 5000, M.relief, None, .0044, uv=1.0, shade=.8, bone_mix=hair_mix, carry=False, smooth=1, hide=False))
    ch.add(Part("fly", lambda P: wisps(P, FLY), ((-.30, -.28, 1.00), (.30, .36, 1.82)), hair_paint(HAIR, HAIR_LT, 5), 420, None, None, .0021, uv=.6, shade=.3, cast=False, hide=False, bone_mix=hair_mix, carry=False, smooth=1))
    ch.add(Part("hband", hband, ((-.26, -.24, 1.61), (.26, .28, 1.71)), hband_p, 700, lambda P: (lambda q: .0010 * step(.0056, .0066, np.abs(q[1])))(bandq(P)), "Head", .0030, uv=1.3, cast=False, hide=False))
    gem = lambda P: ell(P, tuple(gem_at), (.0088, .0060, .0100))
    ch.add(Part("hcoins", lambda P: np.minimum(HB_.sdf(P), gem(P)), ((-.25, -.26, 1.58), (.25, .02, 1.70)), lambda c: by_part(c, [(HB_.sdf, HB_.paint), (gem, flat(hexc("#1FB6B0"), .06))]), 900, HB_.relief, "Head", .0019, uv=1.4, cast=False, hide=False))
    many(ch, "earrings", [(hoop, metal), (EO.sdf, EO.paint)], ((-.22, -.06, 1.31), (.22, .05, 1.43)), 560, "Head", .0018, cast=False, hide=False, uv=1.2)
    neck_part(ch, b, SK, z=(1.13, 1.34))

    def blouse_p(c):
        P = c.P
        u = arm_u(P)
        col = cloth(c, ROSE, ROSE_LT, ROSE_DK, 4, .9)
        col = mix(col, ROSE_LT, step(.40, .85, vnoise(P @ rotm(10, 40, 20), (8, 30, 30), 6)) * .32)
        a = np.arctan2(P[:, 1] - .1, P[:, 2] - 1.06) * .075
        U = np.stack([((a / .044 + .5 * (np.floor(u / .20) % 2)) % 1 - .5) * .044, ((u / .20) % 1 - .5) * .042], 1)
        r = np.hypot(U[:, 0], U[:, 1])
        g = step(.0030, .0018, r) * (u < 1.8) * (u > .05)
        return dict(col=mix(col, GOLD_LT, g * .85), rough=.42)
    silk = lambda P: .0003 * cloth_weave(P, 1500) + .0010 * rumple(P, (20, 9, 9), 34, 4) * (np.abs(P[:, 0]) > .2)
    ch.add(Part("blouse", blouse, ((-.70, -.16, .72), (.66, .32, 1.225)), blouse_p, 3500, silk, None, .0050, smooth=4))
    col_p = lambda c: band_p(c, lambda P: P[:, 2] - CZ(P) + .017, .0195, lambda P: np.arctan2(P[:, 0], P[:, 1] - .08) * .07)
    many(ch, "trims", [(collar, col_p), (cuff, cuff_p)], ((-.70, -.04, .96), (.66, .21, 1.26)), 1250, vox=.0034, cast=False, hide=False, uv=1.2)
    ch.add(Part("vest", vest, ((-.21, -.17, .75), (.21, .30, 1.22)), vest_p, 1900, vest_d, None, .0042, smooth=4, uv=1.45))
    ch.add(Part("piping", piping, ((-.22, -.18, .85), (.22, .31, 1.23)), lambda c: dict(col=mix(GOLD_DK, GOLD_LT, .5 + .5 * np.sin((c.P[:, 0] + c.P[:, 2] + c.P[:, 1]) * 1300)), rough=.38, metal=.6), 1050, None, None, .0032, cast=False, hide=False, uv=.75))
    frogs = []
    for z in (.878, .925, .972, 1.019, 1.062):                                                                                                         # braided loops and knots down the front
        w = .036 if z < 1.05 else .026
        c0 = on_front(vb, [(x, z + .0035 * math.sin(x * 160)) for x in np.linspace(-w, w, 9)], .0165)
        e = [on_front(vb, [(s * (w + .004 + .0062 * math.cos(t)), z + .0062 * math.sin(t) * 1.1) for t in np.linspace(math.pi, 3 * math.pi, 9)], .0165) for s in (1, -1)]
        m = on_front(vb, [(0, z)], .0200)[0]
        frogs.append((lambda P, c0=c0, e=e: np.minimum.reduce([chain(P, k, [.0027] * len(k)) for k in (c0, *e)]), lambda c: dict(col=mix(GOLD_DK, GOLD_LT, .5 + .5 * np.sin((c.P[:, 0] * 1.4 + c.P[:, 2]) * 1700)), rough=.35, metal=.7)))
        frogs.append((lambda P, m=m: sphere(P, m, .0072), metal))
    many(ch, "frogs", frogs, ((-.06, -.17, .85), (.06, .0, 1.09)), 760, vox=.0019, cast=False, hide=False, uv=1.2)
    ch.add(Part("salvar", sal, ((-.33, -.13, .10), (.33, .29, .81)), sal_p, 3300, sal_d, None, .0056, bone_mix=low, carry=False, smooth=6, uv=.95))
    ch.add(Part("ankles", ank, ((-.25, .02, .085), (.25, .18, .14)), ank_p, 420, None, None, .0036, bone_mix=low, carry=False, smooth=2, hide=False, cast=False, uv=1.1))
    ch.add(Part("sash", sash, ((-.22, -.13, .74), (.22, .29, .87)), lambda c: dict(col=mix(cloth(c, GOLD * .92, GOLD_LT, GOLD_DK, 5, 1.1), ROSE, step(.55, .75, np.sin((c.P[:, 2] + .012 * np.sin(np.radians(az(c.P)) * 2 + 1)) * 85)) * .75), rough=.55), 1300, silk, None, .0044, smooth=4))
    ch.add(Part("scarf", scarf, ((-.33, -.15, .48), (.33, .31, .81)), scarf_p, 2100, lambda P: .0003 * cloth_weave(P, 1300), None, .0050, bone_mix=low, carry=False, smooth=6, uv=1.05))
    ch.add(Part("coins", HC.sdf, ((-.36, -.18, .47), (.36, .34, .70)), HC.paint, 2250, HC.relief, None, .0024, bone_mix=low, carry=False, smooth=0, uv=1.05, cast=False, hide=False))
    ko = [(knot, lambda c: dict(col=cloth(c, ROSE, ROSE_LT, ROSE_DK, 9, 1.3), rough=.6)), (tails, lambda c: (lambda t: dict(col=mix(cloth(c, ROSE, ROSE_LT, ROSE_DK, 9, 1.3), GOLD, step(.45, .6, np.sin(t * 160)) * step(-.095, -.105, t) * .9), rough=.55))(kq(c.P)[:, 2]))]
    many(ch, "knot", ko, (tuple(kp - A(.07, .07, .19)), tuple(kp + A(.08, .07, .06))), 700, vox=.0030, cast=False, hide=False, bone_mix=low, carry=False, smooth=3)
    ch.add(Part("socks", sock, ((-.24, -.12, .02), (.24, .17, .17)), lambda c: dict(col=cloth(c, CREAM, hexc("#FFFBF0"), hexc("#B8A68C"), 3), rough=.8), 420, None, None, .0044, smooth=3, carry=False, uv=.6, hide=False))
    many(ch, "slippers", [(slipper, slipper_p), (tip_, lambda c: dict(col=cloth(c, ROSE, ROSE_LT, ROSE_DK, 3), rough=.8))], ((-.25, -.20, -.01), (.25, .19, .12)), 1500, vox=.0032, smooth=2, carry=False, uv=1.0)

    # ---- finger cymbals: one on each thumb, one on each middle finger
    J, zil, zp = ch.J, [], []
    for s in ("Left", "Right"):
        for fg in ("Thumb", "Middle"):
            j2, j3 = J["%sHand%s2" % (s, fg)], J["%sHand%s3" % (s, fg)]
            d = (j3 - j2) / norm((j3 - j2)[None])[0]
            n = A(0, 0, -1) if fg == "Middle" else A((.35 if s == "Left" else -.35), .55, -.75)
            n = n - d * F(n @ d)
            n = n / norm(n[None])[0]
            c = j3 + d * F(.012) + n * F(.0165)
            Bz = basis(n, tuple(d))
            zf = lambda P, c=c, Bz=Bz: (lambda q: (lambda r: np.minimum(smax(np.abs(q[:, 1] - .0060 * np.clip(1 - (r / .012) ** 2, 0, 1)) - .0014, r - .0235, .001), np.hypot(r - .0235, q[:, 1]) - .0017))(np.hypot(q[:, 0], q[:, 2])))((P - c) @ Bz)
            ch.add(Part("zil%s%s" % (s, fg), zf, (tuple(c - .03), tuple(c + .03)), lambda c_: metal(c_, rough=.2), 130, None, "%sHand%s3" % (s, fg), .0019, uv=1.0, cast=False, hide=False))
    hands(ch, SK, nail=hexc("#C43A50"), red=.14, puff=-.0040, tris=3300)
    flat_charts(ch)
    ch._pack = quick_pack
    return ch


# ================================================================================================ pictures
def stage(tex, clay=False, fbx=None):
    """Loads the exported body into an empty scene with the studio light. -> scene, armature, mesh, shot(dir, target, height, w, h)"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=fbx or os.path.join(PREV if clay else OUT, "SK_%s.fbx" % NAME))
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    ob = next(o for o in sc.objects if o.type == "MESH")
    textured(ob.data.materials[0], None if clay else tex)
    studio(sc)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens = cam, 70

    def shot(d, tg, h, w=520, hh=520, samples=40):
        sc.cycles.samples = samples
        sc.render.resolution_x, sc.render.resolution_y = w, hh
        cam.data.sensor_fit = "VERTICAL"
        cam.data.sensor_height = 36
        d = Vector(d).normalized()
        cam.location = Vector(tg) + Vector((CX, 0, 0)) + d * h * 70 / 36
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(PREV, "_%s_shot.png" % NAME)
        bpy.ops.render.render(write_still=True)
        a = load_png(sc.render.filepath)
        os.remove(sc.render.filepath)
        return a
    return sc, arm, ob, shot


def pictures(tex, tile, clay=False):
    sc, arm, ob, shot = stage(tex, clay)
    if not clay:
        player = Clip(sc, arm, "Dance") if os.path.exists(os.path.join(OUT, "Anim_%s_Dance.fbx" % NAME)) else None
        rest_pose(arm)
    with heavy():
        k = "clay_" if clay else ""
        rows = [[shot((.0, -1, .06), (0, 0, .90), 1.92, tile, tile), shot((.7, -1, .10), (0, 0, .90), 1.92, tile, tile), shot((1, 0, .06), (0, 0, .90), 1.92, tile, tile), shot((-.5, 1, .20), (0, 0, .90), 1.92, tile, tile)],
                [shot((.0, -1, .0), (0, -.05, 1.50), .60, tile, tile), shot((.55, -1, .04), (0, -.05, 1.50), .60, tile, tile), shot((-1, -.10, .05), (0, .02, 1.47), .66, tile, tile), shot((.3, -1, -.1), (0, .0, .72), .70, tile, tile)]]
        save_png(np.concatenate([np.concatenate(r, 1) for r in rows][::-1], 0), os.path.join(PREV, k + "sheet.png"))
        if not clay:
            if player:
                player.at(165)
            save_png(shot((.25, -1, .10), (0, 0, .92), 1.98, 900, 1100, 90), os.path.join(PREV, "dancer_front.png"))
            if player:
                player.at(60)
            save_png(shot((.30, -1, .03), tuple(np.array(ob_head(arm)) + np.array((0, 0, .20))), .62, 900, 900, 90), os.path.join(PREV, "dancer_face.png"))
    print("[DANCER] pictures in", PREV, flush=True)


def ob_head(arm):
    h = arm.pose.bones[PRE + "Head"].head
    return h.x - CX, h.y, h.z


# ================================================================================================ clips
# Every clip is a table of numbers per frame first (keys, eased; then a little smoothing), and only then posed bone by bone:
#   feet   in stage space: (x, y, lift, yaw, pitch) from the rest pose; + pitch = heel up over the ball, - = toes up over the heel. A foot on the floor never slides.
#   turn   the way the body faces, degrees; feet do not turn with it, they step round
#   hands  in the space of the chest, given for his left side and mirrored for the right: wrist, elbow hint, where fingers and palm look, finger numbers
BEAT = 15
PY = .085                                                                      # she turns about the axis (0, PY)
smooth = lambda t: t * t * (3 - 2 * t)


def keyed(keys, n, unit=BEAT):
    """keys [(time, number or tuple)] in order -> (n + 1, d), eased from key to key, held outside."""
    out = np.zeros((n + 1, np.atleast_1d(np.array(keys[0][1], float)).size))
    ks = [(k[0] * unit, np.atleast_1d(np.array(k[1], float))) for k in keys]
    for f in range(n + 1):
        i = sum(1 for k in ks if k[0] <= f + 1e-6) - 1
        if i < 0 or i == len(ks) - 1:
            out[f] = ks[max(i, 0)][1]
        else:
            (t0, a), (t1, b) = ks[i], ks[i + 1]
            out[f] = a + (b - a) * smooth((f - t0) / (t1 - t0))
    return out


def soften(a, s, loop=True):
    """Gaussian over s frames; a loop closes on itself (first frame = last frame), a one-shot keeps its ends."""
    k = np.arange(-int(4 * s), int(4 * s) + 1)
    w = np.exp(-.5 * (k / s) ** 2)
    w /= w.sum()
    n = len(a) - 1
    if loop:
        out = sum(w[i] * a[(np.arange(n) + d) % n] for i, d in enumerate(k))
        return np.concatenate([out, out[:1]])
    ext = lambda j: np.where((j < 0)[:, None], 2 * a[0] - a[np.clip(-j, 0, n)], np.where((j > n)[:, None], 2 * a[n] - a[np.clip(2 * n - j, 0, n)], a[np.clip(j, 0, n)]))
    return sum(w[i] * ext(np.arange(n + 1) + d) for i, d in enumerate(k))


# hand poses, left side: wrist, elbow hint, fingers, palm, (curl, thumb across, thumb along, index, middle)
HAND = dict(
    up=((.412, -.020, 1.352), (1, .35, -.5), (-.06, -.14, 1), (-1, -.20, 0), (14, 24, 8, 8, 26)),
    high=((.352, -.060, 1.392), (1, .30, -.3), (-.20, -.12, 1), (-.95, -.30, 0), (14, 24, 8, 8, 26)),
    low_up=((.452, -.050, 1.300), (.9, .35, -.8), (.18, -.15, 1), (-.55, -.85, .1), (14, 24, 8, 8, 26)),
    side=((.565, .010, 1.085), (.2, .4, -1), (1, -.18, .28), (.05, -.45, -1), (10, 14, 4, 6, 14)),
    offer=((.500, -.130, 1.000), (.3, .5, -1), (.75, -.65, .12), (-.10, -.25, 1), (8, 6, 0, 4, 10)),
    hip=((.272, .108, .840), (1, .60, .10), (-.12, -.86, -.50), (-.96, .08, -.20), (14, 12, 6, 12, 14)),
    down=((.335, .035, .738), (.7, .8, 0), (.12, -.20, -1), (-1, -.10, -.05), (20, 14, 6, 16, 22)),
    clap=((.034, -.185, 1.105), (1, .1, -.8), (0, -.72, .70), (-1, 0, 0), (4, 4, 2, 4, 4)),
    ready=((.150, -.175, 1.080), (1, .1, -.8), (-.10, -.75, .66), (-1, -.05, 0), (6, 6, 2, 6, 6)),
    heart=((.112, -.128, .985), (1, .25, -.5), (-.93, -.12, .34), (-.05, 1, .10), (8, 14, 0, 8, 8)),
    fold_top=((-.015, -.178, .990), (.9, -.1, -.7), (-1, .28, .10), (.10, .85, -.40), (24, 10, 0, 22, 24)),
    fold_low=((.010, -.200, .925), (.9, -.1, -.7), (-1, .42, .16), (.15, .80, .35), (24, 10, 0, 22, 24)),
    watch=((.045, -.225, 1.115), (1, -.1, -.6), (-1, -.10, .02), (.02, .55, -.95), (24, 14, 4, 22, 24)),
    yawn=((.112, -.200, 1.262), (1, -.05, -.7), (-.62, -.10, .78), (-.18, 1, .16), (14, 6, 0, 12, 14)),
    wave=((.415, -.090, 1.335), (.9, .30, -.9), (.10, -.10, 1), (-.10, -1, .05), (4, 0, 0, 2, 4)),
    fling=((.440, -.090, 1.315), (.9, .35, -.8), (.35, -.10, 1), (-.25, -1, .25), (6, 0, 0, 4, 6)),
    shrug=((.430, -.150, .985), (.5, .8, -.8), (.80, -.60, .22), (-.10, -.10, 1), (12, 4, 0, 8, 14)),
)
hand = lambda name, **k: np.concatenate([np.array(k.get(p, v), float) for p, v in zip(("w", "e", "f", "p", "g"), HAND[name])])


class Moves:
    """The table of one clip."""
    def __init__(self, n, loop=True):
        self.n, self.loop = n, loop
        z = lambda d: np.zeros((n + 1, d))
        self.hips, self.pel, self.spine, self.chest, self.head = z(3), z(3), z(3), z(3), z(3)
        self.turn, self.shrug = z(1), z(1)
        self.L, self.R = z(5), z(5)
        self.HL, self.HR = np.tile(hand("down"), (n + 1, 1)), np.tile(hand("down"), (n + 1, 1))

    def settle(self, follow=.62, soft=5., arms=1.6, bend=-.012):
        """Hips over the foot that carries, low enough for both legs; then everything gets its bit of softness."""
        l, r = self.L, self.R
        up = lambda f: np.clip(1 - f[:, 2] / .030 - np.abs(f[:, 4]) / 60, .06, 1)
        wl, wr = up(l), up(r)
        a = np.radians(self.turn[:, 0])
        rot = lambda x, y: np.stack([x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)], 1)
        ank = {s: np.stack([ankle(f[i], s) for i in range(self.n + 1)]) for f, s in ((l, 1), (r, -1))}
        flat_ = {s: np.stack([ankle((*f[i, :2], 0, f[i, 3], 0), s) for i in range(self.n + 1)])[:, :2] for f, s in ((l, 1), (r, -1))}
        c = (flat_[1] * wl[:, None] + flat_[-1] * wr[:, None]) / (wl + wr)[:, None] - [0, PY] - rot(0, .107 - PY)
        self.hips[:, :2] += soften(c * follow, soft, self.loop)
        dz = np.full(self.n + 1, 9.)
        for f, s in ((l, 1), (r, -1)):
            hj = self.hips[:, :2] + [0, PY] + rot(s * .148, .070 - PY)
            q = ((ank[s][:, :2] - hj) ** 2).sum(1)
            dz = np.minimum(dz, np.sqrt(np.clip(.5440 ** 2 - q, .16, None)) + ank[s][:, 2] - .636)
        want = np.minimum(self.hips[:, 2] + bend, dz)
        self.hips[:, 2] = np.minimum(soften(want[:, None], 1.6, self.loop)[:, 0], dz)
        for k in ("pel", "spine", "chest", "head", "shrug"):
            setattr(self, k, soften(getattr(self, k), 1.5, self.loop))
        self.HL, self.HR = soften(self.HL, arms, self.loop), soften(self.HR, arms, self.loop)
        return self


REST = {1: np.array([.170, .107, .083]), -1: np.array([-.170, .107, .083])}
BALL, HEEL = np.array([0, -.206, .036]), np.array([0, .045, .004])


def ankle(f, s):
    """Ankle in stage space for a foot row (x, y, lift, yaw, pitch); s = 1 left, -1 right. The foot turns about the point under the ankle."""
    x, y, z, yaw, p = f
    a, b = math.radians(p), math.radians(yaw)
    piv = BALL if p > 0 else HEEL
    q = np.array([0, 0, .083]) - piv
    v = piv + np.array([0, q[1] * math.cos(a) - q[2] * math.sin(a), q[1] * math.sin(a) + q[2] * math.cos(a)])
    v = np.array([v[0] * math.cos(b) - v[1] * math.sin(b), v[0] * math.sin(b) + v[1] * math.cos(b), v[2]])
    return np.array([REST[s][0] + x, REST[s][1] + y, z]) + v


def pose(arm, m, i):
    """Puts frame i of the table on the bones."""
    reset(arm)
    turn = float(m.turn[i, 0])
    back, ax = Matrix.Rotation(-math.radians(turn), 3, "Z"), Vector((0, PY, 0))
    h = back @ Vector((m.hips[i, 0], m.hips[i, 1], 0))
    base.move_hips(arm, (h.x, h.y, float(m.hips[i, 2])))
    hd = m.head[i]
    for n, (p, y, r) in (("Hips", m.pel[i]), ("Spine", m.spine[i]), ("Spine2", m.chest[i]), ("Neck", hd * .35), ("Head", hd * .65)):
        pb = bone(arm, n)
        d = Matrix.Rotation(math.radians(y), 3, "Z") @ Matrix.Rotation(math.radians(r), 3, "Y") @ Matrix.Rotation(math.radians(p), 3, "X")
        set_world_rot(arm, pb, d @ pb.matrix.to_3x3().normalized())
    for side, s, f in (("Left", 1, m.L[i]), ("Right", -1, m.R[i])):
        foot, toe = bone(arm, side + "Foot"), bone(arm, side + "ToeBase")
        rest, toer = foot.bone.matrix_local.to_3x3().normalized(), toe.bone.matrix_local.to_3x3().normalized()
        yaw = (float(f[3]) - turn + 180) % 360 - 180
        solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", back @ (Vector(ankle(f, s)) - ax) + ax + Vector((CX, 0, 0)), Matrix.Rotation(math.radians(yaw * .6 + s * 7), 3, "Z") @ Vector((0, -1, 0)), Vector((0, 1, 0)))
        Y = Matrix.Rotation(math.radians(yaw), 3, "Z")
        set_world_rot(arm, foot, Y @ Matrix.Rotation(math.radians(float(f[4])), 3, "X") @ rest)
        if f[4] > 0:                                                # the toes stay on the floor, and stretch again as the foot leaves it
            set_world_rot(arm, toe, Y @ Matrix.Rotation(math.radians(float(f[4]) * min(1, float(f[2]) / .06)), 3, "X") @ toer)
    ch = bone(arm, "Spine2")
    C = ch.matrix @ ch.bone.matrix_local.inverted()
    R = C.to_3x3().normalized()
    for side, s, hv in (("Left", 1, m.HL[i]), ("Right", -1, m.HR[i])):
        if abs(m.shrug[i, 0]) > .01:
            sh = bone(arm, side + "Shoulder")
            set_world_rot(arm, sh, R @ Matrix.Rotation(-s * math.radians(float(m.shrug[i, 0])), 3, "Y") @ R.transposed() @ sh.matrix.to_3x3().normalized())
        fl = lambda v: Vector((float(v[0]) * s, float(v[1]), float(v[2])))
        w = C @ (fl(hv[:3]) + Vector((CX, 0, 0))) - Vector((CX, 0, 0))
        g = hv[12:]
        T.reach(arm, side, w, R @ fl(hv[3:6]), R @ fl(hv[6:9]), R @ fl(hv[9:12]), curl=float(g[0]), thumb=(float(g[1]), float(g[2])), Index=float(g[3]), Middle=float(g[4]))
    hp = bone(arm, "Hips")
    if abs(turn) > 1e-3:
        c = Vector((CX, PY, 0))
        hp.matrix = Matrix.Translation(c) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Translation(-c) @ hp.matrix
        bpy.context.view_layer.update()


def write_clip(name, m):
    arm = base.load_armature()
    for o in list(bpy.context.scene.objects):
        if o.type != "ARMATURE":
            bpy.data.objects.remove(o)
    poses = []
    for i in range(m.n if m.loop else m.n + 1):
        pose(arm, m, i)
        poses.append(snapshot(arm))
    if m.loop:
        poses.append(poses[0])
    reset(arm)
    for i, p in enumerate(poses):
        key_pose(arm, p, i)
    base.RIG_DIR = OUT
    base.export(arm, "Anim_%s_%s" % (NAME, name), m.n)


def steps(keys, n, unit=BEAT):
    """keys [(time it leaves, time it lands, x, y, yaw, height, pitch at the end)] from a foot at rest: planted in between, no sliding."""
    out = np.zeros((n + 1, 5))
    cur = np.zeros(5)
    for f in range(n + 1):
        t, cur = f / unit, np.zeros(5)
        for t0, t1, x, y, yaw, hgt, pit in keys:
            new = np.array([x, y, 0, yaw, pit], float)
            if t >= t1:
                cur = new
            elif t > t0:
                u = (t - t0) / (t1 - t0)
                cur = cur + (new - cur) * smooth(u)
                cur[2] += hgt * math.sin(math.pi * u) ** 1.0
                cur[4] += 16 * math.sin(math.pi * min(1, u * 1.6)) * (hgt > .02)
                break
            else:
                break
        out[f] = cur
    return out


def pulses(n, at, w=2.2, unit=BEAT, loop=True):
    """1 at every given beat, fading within w frames."""
    f = np.arange(n + 1)[:, None] - np.array(at, float)[None] * unit
    if loop:
        f = (f + n / 2) % n - n / 2
    return np.exp(-.5 * (f / w) ** 2).max(1)


def cymbals(h, p):
    """Thumb and middle finger meet at the pulses."""
    h[:, 13] += p * 26
    h[:, 14] += p * 10
    h[:, 16] += p * 26
    h[:, 15] += p * 5


def start_pose():
    return hand("up")


def turning(b, sgn, y0):
    """A whole turn on the spot during the 4 beats from b: 8 small steps. -> turn keys, left steps, right steps (sgn + = to his left)."""
    th = lambda t: y0 + sgn * 360 * (lambda u: .45 * u + .55 * smooth(u))(min(max((t - b) / 4, 0), 1))
    L, R = [], []
    for k in range(8):
        t0, t1 = b + k * .5, b + k * .5 + .5
        yaw = th(t1 + .25) if k < 6 else y0 + sgn * 360
        left = (k % 2 == 0) == (sgn > 0)
        s = 1 if left else -1
        a = math.radians(yaw)
        st = .135 if k < 6 else .170
        x, y = s * st * math.cos(a) - (.107 - PY) * math.sin(a) - s * .170, PY + s * st * math.sin(a) + (.107 - PY) * math.cos(a) - .107
        (L if left else R).append((t0 + .04, t1 - .02, x, y, yaw, .035, 0))
    return th, L, R


def dance():
    """8 bars: sway with snaps | shoulders | arm waves | turn left | heels and claps | little kicks | turn right | flourish."""
    n = 480
    m = Moves(n)
    b = np.arange(n + 1) / BEAT
    th1, L4, R4 = turning(12, 1, 0)
    th2, L7, R7 = turning(24, -1, 360)
    H = .040
    Lk, Rk = [], []
    # bars 1, 2: step, touch
    for bar in (0, 4):
        Rk += [(bar + .55, bar + 1., -.100, 0, 0, H, 0), (bar + 2.55, bar + 3., -.015, .0, 0, H, 26)]
        Lk += [(bar + 1.55, bar + 2., .100 if bar else .100, 0, 0, H, 0)]
        Rk += [(bar + 3.55, bar + 3.98, 0, 0, 0, H * .8, 0)]
        Lk += [(bar + 3.05, bar + 3.5, 0, 0, 0, H * .6, 0)]
    # bar 3: marks time
    Lk += [(8.05, 8.5, 0, -.02, 6, .035, 0), (10.05, 10.5, 0, .0, 0, .035, 0)]
    Rk += [(9.05, 9.5, 0, -.02, -6, .035, 0), (11.05, 11.5, 0, .0, 0, .035, 0)]
    Lk, Rk = Lk + L4, Rk + R4
    # bar 5: heel in front, back again
    F0 = 360
    Rk += [(16.05, 16.55, .015, -.170, F0 - 8, .045, -24), (17.10, 17.60, 0, 0, F0, .045, 0)]
    Lk += [(18.05, 18.55, -.015, -.170, F0 + 8, .045, -24), (19.10, 19.60, 0, 0, F0, .045, 0)]
    # bar 6: step and kick
    Rk += [(20.45, 21.0, .055, -.250, F0 - 4, .070, 14), (21.05, 21.6, 0, 0, F0, .050, 0)]
    Lk += [(22.45, 23.0, -.055, -.250, F0 + 4, .070, 14), (23.05, 23.6, 0, 0, F0, .050, 0)]
    Lk, Rk = Lk + L7, Rk + R7
    # bar 8: a step out to each side, home
    Lk += [(28.05, 28.55, .090, -.045, 12, H, 0), (30.55, 31.0, 0, 0, 0, H, 0)]
    Rk += [(29.45, 29.95, -.090, -.045, -12, H, 0), (31.15, 31.6, 0, 0, 0, H * .8, 0)]
    Lk.sort()
    Rk.sort()
    m.L, m.R = steps(Lk, n), steps(Rk, n)
    kick = lambda t: np.clip(1 - np.abs(b - t) / .42, 0, 1) ** .7
    m.R[:, 2] += .115 * kick(21.02)
    m.L[:, 2] += .115 * kick(23.02)
    m.turn[:, 0] = [th1(t) if t < 20 else th2(t) for t in b]
    # body: a light bounce on every beat, the shoulders answer the feet
    bounce = np.cos(TAU * b)
    m.hips[:, 2] = -.012 - .009 * bounce
    w = lambda a, c, e=.35: np.clip(np.minimum((b - a) / e, (c - b) / e), 0, 1) ** 1
    sw = np.sin(TAU * (b - .25) / 4 + math.pi)                                    # to the right on beat 1, to the left on beat 3
    A12, A3, A4, A5, A6, A7, A8 = w(0, 8), w(8, 12), w(12, 16), w(16, 20), w(20, 24), w(24, 28), w(28, 32)
    m.pel[:, 2] = 2.0 * sw * A12
    m.spine[:, 2] = 5.0 * sw * A12 + 2.5 * np.sin(TAU * (b - 8) / 2) * A3
    m.chest[:, 2] = 4.0 * sw * w(0, 4)
    m.head[:, 2] = -5.0 * sw * A12 + 6 * np.sin(TAU * (b - 16) / 4) * A5
    m.head[:, 1] = 9.0 * sw * w(0, 4)
    sh = np.sign(np.cos(math.pi * (b + .0))) * np.abs(np.cos(math.pi * b)) ** .5   # bar 2: left, right, left, right shoulder to the front
    m.chest[:, 1] += 11 * sh * w(4, 8)
    m.head[:, 1] -= 9 * sh * w(4, 8)
    m.chest[:, 0] += -2 + 2.2 * bounce
    m.spine[:, 0] += -1.5
    m.head[:, 0] += 2.5 * bounce
    m.head[:, 1] += 14 * np.sin(TAU * (b - 8) / 4) * A3                             # looks after the wave
    m.head[:, 1] += 12 * A4 - 12 * A7
    m.spine[:, 0] += 5 * A5 + 2 * A6
    m.chest[:, 1] += (-8 * kick(21) + 8 * kick(23))
    m.pel[:, 0] += -3 * (kick(21) + kick(23))
    m.shrug[:, 0] = 5 * np.maximum(0, bounce) * w(4, 8)
    fl = keyed([(28, (0, 0, 0)), (28.8, (6, 16, 5)), (29.4, (4, 14, 4)), (30.2, (6, -16, -5)), (30.8, (4, -14, -4)), (31.7, (0, 0, 0))], n)
    m.chest += fl
    m.head += fl * [1.2, .9, .6]
    # arms
    up, high, low, side = hand("up"), hand("high"), hand("low_up"), hand("side")
    out, inn = hand("low_up", w=(.470, -.040, 1.275)), hand("high", w=(.345, -.080, 1.392))
    bow = hand("offer", w=(.300, -.170, .930), f=(-.35, -.9, .1), p=(-.3, .2, .95))
    cl, rd, hip = hand("clap"), hand("ready"), hand("hip")
    LK = [(0, up), (1, inn), (3, out), (4, up), (4.5, side), (7.6, side), (8, side), (12, side), (12.7, high), (15.5, high), (16, rd)]
    RK = [(0, up), (1, out), (3, inn), (4, up), (4.5, side), (7.6, side), (8, side), (12, side), (12.7, hip), (15.4, hip), (16, rd)]
    for t in (17, 18, 19, 19.5):
        LK += [(t, cl), (t + .25, rd)]
        RK += [(t, cl), (t + .25, rd)]
    LK += [(20.4, hip), (23.6, hip), (24.6, side), (27.0, low), (28.0, up), (28.8, hand("offer", w=(.520, -.120, 1.060))), (29.5, hand("offer", w=(.500, -.120, 1.040))), (30.2, bow), (30.9, bow), (31.5, hand("side", w=(.52, -.06, 1.20), f=(.7, -.2, .7), p=(-.2, -.8, -.5))), (32, up)]
    RK += [(20.4, hip), (23.6, hip), (24.6, side), (27.0, low), (28.0, up), (28.8, bow), (29.5, bow), (30.2, hand("offer", w=(.520, -.120, 1.060))), (30.9, hand("offer", w=(.500, -.120, 1.040))), (31.5, hand("side", w=(.52, -.06, 1.20), f=(.7, -.2, .7), p=(-.2, -.8, -.5))), (32, up)]
    m.HL, m.HR = keyed(LK, n), keyed(RK, n)
    # the wave of bar 3: runs from the right fingers over the shoulders to the left ones and back
    for h, s in ((m.HL, 1), (m.HR, -1)):
        ph = TAU * (b - 8) / 2
        a3 = A3 * 1.
        h[:, 2] += .085 * a3 * np.sin(ph - s * .9)
        h[:, 0] -= .020 * a3 * (1 - np.cos(ph * 2)) * .5
        h[:, 5] += .9 * a3 * np.sin(ph - s * .3)
        h[:, 8] += -.62 * a3 * np.cos(ph - s * 1.3)
        h[:, 12] += 9 * a3 * np.cos(ph - s * 1.9)
        a7 = w(24.4, 28)                                                              # turning right: hands roll at the wrist
        h[:, 8] += .28 * a7 * np.sin(TAU * b)
        a2 = w(4, 8)
        h[:, 2] += .030 * a2 * s * -sh
        h[:, 8] += .25 * a2 * bounce
    snaps = [0, 1, 2, 3, 3.5, 4, 5, 6, 7, 7.5, 12, 13, 14, 15, 24, 25, 26, 27, 27.5, 31, 31.5]
    p = pulses(n, snaps)
    cymbals(m.HL, p)
    cymbals(m.HR, p * (1 - A4))
    return m.settle(arms=1.3)


def bored():
    """4 s: arms folded and a tapping foot, a look at the wrist, a yawn behind the hand."""
    n = 120
    m = Moves(n)
    t = np.arange(n + 1) / n
    top, lowf, wat, yaw_, down = hand("fold_top"), hand("fold_low"), hand("watch"), hand("yawn"), hand("down")
    k = lambda keys: keyed([(a * 30, v) for a, v in keys], n, 1)
    m.HL = k([(0, top), (.75, top), (1.15, wat), (2.0, wat), (2.45, lowf), (3.35, lowf), (3.75, top), (4, top)])
    m.HR = k([(0, lowf), (.75, lowf), (1.15, hand("hip")), (2.0, hand("hip")), (2.5, yaw_), (3.2, yaw_), (3.70, lowf), (4, lowf)])
    m.head = k([(0, (2, -16, -5)), (.7, (2, -16, -5)), (1.15, (15, 4, 4)), (1.95, (17, 5, 5)), (2.5, (-9, 0, 0)), (2.85, (-14, 2, -3)), (3.2, (-8, 0, 0)), (3.7, (2, -16, -5)), (4, (2, -16, -5))])
    m.chest = k([(0, (1, 0, 0)), (.8, (1, 0, 0)), (1.2, (4, 0, 0)), (2.0, (4, 0, 0)), (2.55, (-6, 0, 0)), (2.9, (-8, 0, 0)), (3.3, (4, 0, 0)), (3.8, (1, 0, 0)), (4, (1, 0, 0))])
    m.spine = k([(0, (-2, 0, 3)), (2, (-1, 0, 3)), (2.8, (-4, 0, 2)), (3.4, (3, 0, 3)), (4, (-2, 0, 3))])
    m.shrug = k([(0, 0.), (2.2, 0.), (2.8, 9.), (3.3, -2.), (3.8, 0.), (4, 0.)])
    m.hips = np.tile([.030, .010, 0.], (n + 1, 1)) + np.stack([0 * t, 0 * t, -.004 + .003 * np.sin(TAU * t * 2)], 1)
    m.R[:] = [-.015, -.055, 0, -14, 0]
    tap = pulses(n, [.0, .5, 1., 1.5, 2., 3., 3.5], 2.6, 30)
    m.R[:, 4] = -13 * (1 - tap) * np.interp(t * 4, [0, 1.95, 2.3, 2.75, 3.0, 4], [1, 1, .3, .3, 1, 1])
    m.L[:] = [.0, .010, 0, 5, 0]
    m.settle(follow=.35)
    return m


def walk():
    """1 s, two steps of 55 cm: 110 cm/s. The ball of a foot on the floor runs back at exactly that speed."""
    n = 30
    m = Moves(n)
    t = np.arange(n + 1) / n
    SPEED, DUTY, Y0 = 1.10, .52, -.245
    for f, ph, s in ((m.L, 0., 1), (m.R, .5, -1)):
        u = (t + ph) % 1
        st = u < DUTY
        y1 = Y0 + SPEED * DUTY
        q = (u - DUTY) / (1 - DUTY)
        # leaves and lands with the speed of the floor
        c = SPEED * (1 - DUTY)
        herm = (2 * q ** 3 - 3 * q ** 2 + 1) * y1 + (q ** 3 - 2 * q ** 2 + q) * c * .6 + (-2 * q ** 3 + 3 * q ** 2) * Y0 + (q ** 3 - q ** 2) * c * .6
        f[:, 1] = np.where(st, Y0 + SPEED * u, herm)
        f[:, 0] = -s * .040
        f[:, 2] = np.where(st, 0, .050 * np.sin(math.pi * np.clip(q, 0, 1)) ** 1.2)
        f[:, 3] = s * 5
        roll = np.interp(u, [0, .07, .27, .40, DUTY, .62, .80, .93, 1], [-17, 0, 0, 13, 46, 38, 4, -15, -17])
        f[:, 4] = roll
    a = TAU * t
    m.pel[:, 1] = -9 * np.cos(a - .15)                                              # left foot in front at 0: left hip goes with it
    m.pel[:, 2] = 1.8 * np.sin(a)
    m.spine[:, 1], m.chest[:, 1] = 8 * np.cos(a - .15), 9 * np.cos(a - .30)
    m.head[:, 1] = -8 * np.cos(a - .25)
    m.spine[:, 0], m.chest[:, 0], m.head[:, 0] = 1.5, -3.5 + 1.0 * np.cos(2 * a), 1.0 - 1.2 * np.cos(2 * a - .6)
    m.spine[:, 2] = -1.5 * np.sin(a)
    m.hips[:, 0] = .016 * np.sin(a)
    m.hips[:, 2] = -.004 * np.cos(2 * a - .3)
    dn = hand("down", w=(.350, .030, .765), f=(.10, -.42, -1), g=(24, 14, 6, 18, 26))
    for h, s in ((m.HL, 1), (m.HR, -1)):
        h[:] = dn
        g = -s * np.cos(a - .25)                                                      # + = this arm in front
        h[:, 1] -= .155 * g - .01
        h[:, 2] += .050 * np.clip(g, 0, 1) ** 1.5 + .012 * np.clip(-g, 0, 1)
        h[:, 7] -= .45 * (-s * np.cos(a - .85))
    m.settle(follow=0., arms=.8, bend=0.)
    return m


def join(m, w=9):
    """First and last frame become exactly the first frame of the dance; the difference fades within w frames."""
    d = dance()
    f = np.arange(m.n + 1)
    a, z = smooth(np.clip(1 - f / w, 0, 1))[:, None], smooth(np.clip(1 - (m.n - f) / w, 0, 1))[:, None]
    for k in ("hips", "pel", "spine", "chest", "head", "shrug", "L", "R", "HL", "HR"):
        t = getattr(m, k)
        setattr(m, k, t + (getattr(d, k)[0] - t[0]) * a + (getattr(d, k)[0] - t[-1]) * z)
    return m


def thanks():
    """2 s: the hand on the heart, a bow, a friendly wave."""
    n = 60
    m = Moves(n, False)
    k = lambda keys: keyed(keys, n, 1)
    up, heart, offer = start_pose(), hand("heart"), hand("offer", w=(.490, -.050, .990), f=(.85, -.45, .05))
    m.HR = k([(0, up), (11, heart), (32, heart), (39, hand("wave")), (51, hand("wave")), (60, up)])
    m.HL = k([(0, up), (12, offer), (32, offer), (41, hand("hip")), (50, hand("hip")), (60, up)])
    wv = np.sin(TAU * (np.arange(n + 1) - 38) / 7.0) * np.interp(np.arange(n + 1), [37, 41, 49, 53], [0, 1, 1, 0])
    m.HR[:, 6] += .55 * wv
    m.HR[:, 0] += .030 * wv
    bowk = k([(0, 0.), (9, .05), (20, 1.), (25, 1.), (35, 0.)])[:, 0]
    m.pel[:, 0], m.spine[:, 0], m.chest[:, 0], m.head[:, 0] = 12 * bowk, 15 * bowk, 10 * bowk, 9 * bowk
    m.hips[:, 1] = .045 * bowk
    m.hips[:, 2] = -.022 * bowk
    m.head[:, 2] = k([(0, 0.), (34, 0.), (42, 8.), (50, 6.), (60, 0.)])[:, 0]
    m.head[:, 1] = k([(0, 0.), (34, 0.), (42, -8.), (50, -6.), (60, 0.)])[:, 0]
    m.R = steps([(2, 9, -.015, .085, -10, .035, 0), (36, 44, 0, 0, 0, .035, 0)], n, 1)
    return join(m.settle(arms=1.4))


def huff():
    """1.6 s: throws up the hands, an offended shrug, the nose in the air."""
    n = 48
    m = Moves(n, False)
    k = lambda keys: keyed(keys, n, 1)
    up, fling, shr = start_pose(), hand("fling"), hand("shrug")
    drop = hand("down", w=(.400, -.020, .800), f=(.35, -.35, -.8), p=(-.6, -.6, .2))
    m.HL = k([(0, up), (3, hand("low_up", w=(.43, -.13, 1.24))), (8, fling), (12, fling), (19, drop), (25, shr), (34, shr), (48, up)])
    m.HR = m.HL.copy()
    m.shrug = k([(0, 0.), (8, 8.), (13, 6.), (19, -3.), (25, 15.), (33, 13.), (39, 0.), (48, 0.)])
    m.head = k([(0, (0, 0, 0)), (4, (6, 0, 0)), (9, (-10, 0, 4)), (18, (6, 4, 0)), (26, (-9, 40, -7)), (36, (-10, 44, -8)), (48, (0, 0, 0))])
    m.chest = k([(0, (0, 0, 0)), (4, (5, 0, 0)), (9, (-8, 0, 0)), (18, (7, 0, 0)), (26, (-3, 10, 0)), (36, (-4, 11, 0)), (48, (0, 0, 0))])
    m.spine = k([(0, (0, 0, 0)), (9, (-4, 0, 0)), (18, (5, 0, 0)), (27, (-1, 6, 2)), (36, (-1, 6, 2)), (48, (0, 0, 0))])
    m.L = steps([(12, 19, .010, -.030, 6, .075, 0), (38, 45, 0, 0, 0, .035, 0)], n, 1)       # stamps
    m.hips[:, 2] = k([(0, 0.), (4, -.018), (9, .0), (18, -.030), (25, -.004), (48, 0.)])[:, 0]
    return join(m.settle(arms=1.0))


CLIPS = dict(Dance=dance, Bored=bored, Walk=walk, Thanks=thanks, Huff=huff)


class Clip:
    """Plays an exported clip on the exported body: bone places are read from the clip's own skeleton, whose rest pose is another one."""
    def __init__(self, sc, arm, name):
        old = set(sc.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "Anim_%s_%s.fbx" % (NAME, name)))
        sc.render.fps, sc.render.fps_base = 30, 1.
        self.sc, self.arm, self.src = sc, arm, next(o for o in sc.objects if o not in old and o.type == "ARMATURE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        self.f0, self.f1 = self.src.animation_data.action.frame_range
        self.at(5)
        self.off = max((arm.matrix_world @ a.head - self.src.matrix_world @ self.src.pose.bones[a.name].head).length for a in arm.pose.bones)

    def at(self, f):
        """Frame f, counted from the clip's first."""
        self.sc.frame_set(int(round(self.f0 + f)))
        bpy.context.view_layer.update()
        to = self.arm.matrix_world.inverted() @ self.src.matrix_world
        want = {pb.name: to @ pb.matrix for pb in self.src.pose.bones}
        for pb in self.arm.pose.bones:
            b, q = pb.bone, pb.parent
            k = dict(parent_matrix=want[q.name], parent_matrix_local=q.bone.matrix_local) if q else {}
            pb.matrix_basis = b.convert_local_to_pose(want[pb.name], b.matrix_local, invert=True, **k)
        bpy.context.view_layer.update()

    def drop(self):
        bpy.data.objects.remove(self.src)
        rest_pose(self.arm)


def rest_pose(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def verts(ob):
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3, F)
    me.vertices.foreach_get("co", co)
    e.to_mesh_clear()
    M = np.array(ob.matrix_world, float)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3] - A(CX, 0, 0)


def check(name, c, ob):
    """Numbers of one clip: loop, floor, distance from the middle, sliding of a foot that carries."""
    W = lambda b: np.array(c.arm.matrix_world @ c.arm.pose.bones[PRE + b].head) - A(CX, 0, 0)
    n = int(round(c.f1 - c.f0))
    lo, hi, far, slide, elbow = 9, -9, 0, 0, 180
    P, prev = [], None
    for f in range(0, n + 1):
        c.at(f)
        P.append({b.name: np.array(b.matrix) for b in c.arm.pose.bones})
        toes = {s: W(s + "ToeBase") for s in ("Left", "Right")}
        far = max(far, *[math.hypot(*W(s + b)[:2]) for s in ("Left", "Right") for b in ("Foot", "Toe_End")])
        if prev is not None:
            for s in toes:
                if toes[s][2] < .0425 and prev[s][2] < .0425:
                    slide = max(slide, float(np.hypot(*(toes[s] - prev[s])[:2])) * 30)
        prev = toes
        for s in ("Left", "Right"):
            a, b, d = W(s + "Arm"), W(s + "ForeArm"), W(s + "Hand")
            u, v = a - b, d - b
            elbow = min(elbow, math.degrees(math.acos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))))
        if f % 4 == 0 or f == n:
            z = verts(ob)[:, 2]
            lo, hi = min(lo, float(z.min())), max(hi, float(z.min()))
    gap = max(float(np.abs(P[0][k] - P[-1][k]).max()) for k in P[0])
    print("[DANCER] %-6s %d frames, first-last gap %.4f, lowest point %.3f .. %.3f m, feet up to %.2f m out, fastest floor contact %.2f m/s, tightest elbow %.0f deg, body fit %.4f m"
          % (name, n, gap, lo, hi, far, slide, elbow, c.off), flush=True)


SHOTS = dict(Dance=[0, 15, 30, 45, 60, 68, 75, 90, 120, 135, 150, 165, 188, 200, 212, 225, 240, 255, 278, 292, 300, 315, 330, 345, 372, 385, 397, 410, 432, 440, 452, 466],
             Bored=[0, 15, 30, 38, 50, 66, 78, 84, 96, 104, 112, 118], Walk=[0, 3, 6, 9, 12, 15, 18, 21, 24, 27], Thanks=[0, 6, 12, 18, 23, 30, 36, 41, 45, 49, 54, 60], Huff=[0, 4, 8, 12, 16, 19, 23, 27, 32, 37, 42, 48])


def clip_sheets(tex, names, tile):
    sc, arm, ob, shot = stage(tex)
    bpy.ops.mesh.primitive_plane_add(size=6, location=(CX, 0, 0))
    for nm in names:
        c = Clip(sc, arm, nm)
        check(nm, c, ob)
        with heavy():
            out = []
            for i, f in enumerate(SHOTS[nm]):
                c.at(f)
                out.append(shot((-1, -.25, .12) if nm == "Walk" else (.30, -1, .16), (0, 0, .88), 2.0, tile, tile, 12))
        w = 8 if nm == "Dance" else 5 if nm == "Walk" else 6
        while len(out) % w:
            out.append(out[-1] * 0)
        save_png(np.concatenate([np.concatenate(out[i:i + w], 1) for i in range(0, len(out), w)][::-1], 0), os.path.join(PREV, "dancer_%s.png" % nm.lower()))
        c.drop()


if __name__ == "__main__":
    opt = {a.split("=")[0]: a.split("=")[1] for a in ARGS if "=" in a}
    tex = {k: os.path.join(TEX, "T_%s_%s.png" % (NAME, k)) for k in ("BC", "N", "ORM")}
    tile = int(opt.get("tile", 520))
    clay = "clay" in ARGS
    if clay or "mesh" in ARGS or "paint" in ARGS:
        ch = build()
        if "only" in opt:                                      # quick look: only these parts (use with clay)
            ch.parts = [p for p in ch.parts if p.name in opt["only"].split(",")]
        ch.build(tex=int(opt.get("tex", 4096)), clay=clay, reuse="paint" in ARGS)
        print("[DANCER] %d tris" % ch.tris, flush=True)
    names = [k for k in CLIPS if k in ARGS] or (list(CLIPS) if "anim" in ARGS else [])
    for k in names:
        write_clip(k, CLIPS[k]())
    if clay or "pics" in ARGS:
        pictures(tex, tile, clay)
    if names or "sheets" in ARGS:
        clip_sheets(tex, names or list(CLIPS), int(opt.get("small", 300)))
