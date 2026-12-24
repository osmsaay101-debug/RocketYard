"""
G-125: the man who runs the dorm's canteen, on the prisoner V3 skeleton (65 bones). Method: character_kit_g50.py, helpers:
build_traders_g50.py, build_traders_b_g50.py, build_guards_g54.py, build_dayi_g100.py (all only imported).

  blender -b --factory-startup -P Tools/Blender/build_keeper_g125.py -- clay       shape only, grey (tile=500)
  ... -- mesh tex=1024       mesh and textures          ... -- paint       keep shape and UVs, paint again
  ... -- anim [idle wipe]    the clips                  ... -- check       numbers of the clips (counter, feet, loops, hands)
  ... -- sheet               pictures of the mesh       ... -- strip       pictures of the clips behind a stand-in counter

Writes SourceArt/Art/Characters/G50/SK_Trader_Canteen.fbx, SM_Trader_Canteen_Rag.fbx, Anim_Trader_Canteen_<Clip>.fbx and
Textures/T_Trader_Canteen_BC/N/ORM.png. Pictures and the UV cache go to G50_PREVIEW (default Saved/G50/char).

The rag he wipes with is modelled under his right palm, painted on his sheet and then taken out of the body into a mesh of its own,
so the game can leave it on the counter or hang it on the hand; it costs no texture. The cloth on his shoulder is part of him.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403
from build_traders_b_g50 import front_hit_r, slacks as pleated  # noqa: E402
from build_guards_g54 import Mane, brow_locks, folded, lid_corners, rumple, stubble, tash  # noqa: E402
from build_dayi_g100 import blend, drawn_hairs, grip, ray_in, s01, shots, turn  # noqa: E402

NAME = "Trader_Canteen"
SK = hexc("#DBA47E")
HAIR, HAIR_LT = hexc("#3F3129"), hexc("#B8A896")
RED, RED_LT, RED_DK = hexc("#A93A2C"), hexc("#DC7A60"), hexc("#54130F")
CREAM, PINE = hexc("#F0E2C4"), hexc("#23382F")
CAN, CAN_LT, CAN_DK = hexc("#D8CAAA"), hexc("#F5ECD8"), hexc("#8F7F5E")      # the apron's canvas
LINEN, LINEN_LT, LINEN_DK = hexc("#E9E4D6"), hexc("#FFFDF4"), hexc("#A39C8B")
STR = hexc("#2C5C9E")                                                       # stripes of the cloth
TRO = (hexc("#5C4A34"), hexc("#96805F"), hexc("#2C2116"), hexc("#B59C74"))
KC = (0, .06)                                                               # axis of the belly, for things that go round it
both = lambda *a: tuple(a) + tuple(-x for x in a)


def even(ch, rounds=16):
    """unfold() of the guards, and one thing more: a chart like his nose, a ball with a small opening, does not fold, but its far side
    shrinks to nothing and gets one flat colour. Such charts are cut in two across their longest side."""
    seams = ch._seams

    def f(me, nf, pid):
        seams(me, nf, pid)
        get = lambda what, name, n, t: (lambda a: (what.foreach_get(name, a), a)[1])(np.empty(n, t))
        T_ = get(me.loops, "vertex_index", len(me.loops), np.int32).reshape(-1, 3)[:nf]
        fe = get(me.loops, "edge_index", len(me.loops), np.int32).reshape(-1, 3)[:nf]
        co = get(me.vertices, "co", len(me.vertices) * 3, F).reshape(-1, 3)
        n = np.cross(co[T_[:, 1]] - co[T_[:, 0]], co[T_[:, 2]] - co[T_[:, 0]])
        a3, mid = np.maximum(norm(n) / 2, 1e-12), co[T_].mean(1)
        U0 = get(me.uv_layers["UVMap"].data, "uv", len(me.loops) * 2, F)
        for r in range(rounds):
            seam = get(me.edges, "use_seam", len(me.edges), bool)
            lab = np.arange(nf)
            while True:
                m = np.full(len(me.edges), 1 << 30)
                np.minimum.at(m, fe.ravel(), np.repeat(lab, 3))
                new = np.minimum(lab, np.where(seam[fe], 1 << 30, m[fe]).min(1))
                if (new == lab).all():
                    break
                lab = new
            me.uv_layers["UVMap"].data.foreach_set("uv", U0)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
            U = get(me.uv_layers["UVMap"].data, "uv", len(me.loops) * 2, F).reshape(-1, 3, 2)[:nf]
            e1, e2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
            a2 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2
            s3, s2 = np.bincount(lab, a3, nf), np.bincount(lab, a2, nf)
            den = np.sqrt(a2 / a3) / np.sqrt(np.maximum(s2[lab], 1e-20) / s3[lab])                   # 1 = as fine as the chart's mean
            small = np.bincount(lab, a3 * (den < .42), nf)
            thin = [c for c in np.where(small > np.maximum(.03 * s3, 1.5e-4))[0]]
            bad = [(a, b) for a, b in folded(U, lab) if lab[a] == lab[b]]
            print("[KEEPER] charts, round %d: %d, folded pairs %d, shrunk charts %d (%.0f cm2)" % (r, len(np.unique(lab)), len(bad), len(thin), 1e4 * small[thin].sum()), flush=True)
            if not bad and not thin:
                break
            mark = np.zeros(len(me.edges), bool)
            for c in thin:
                i = np.where(lab == c)[0]
                q = mid[i] - mid[i].mean(0)
                ax = np.linalg.eigh((q * a3[i][:, None]).T @ q)[1][:, 2]
                sd = q @ ax > np.median(q @ ax)
                c0, c1 = np.zeros(len(me.edges), bool), np.zeros(len(me.edges), bool)
                c0[fe[i[sd]].ravel()], c1[fe[i[~sd]].ravel()] = True, True
                mark |= c0 & c1
            mean = np.zeros((nf, 3), F)
            np.add.at(mean, lab, n)
            off = (n * mean[lab]).sum(1) / (norm(n) * norm(mean[lab]) + F(1e-20))
            cut = np.zeros(nf, bool)
            for a, b in bad:
                if not (cut[a] or cut[b]):
                    cut[a if off[a] < off[b] else b] = True
            c0, c1 = np.zeros(len(me.edges), bool), np.zeros(len(me.edges), bool)
            c1[fe[cut].ravel()] = True
            c0[fe[~cut].ravel()] = True
            me.edges.foreach_set("use_seam", seam | (c0 & c1) | mark)
        me.uv_layers["UVMap"].data.foreach_set("uv", U0)
    ch._seams = f


def stick(sdf, p, lift=0., n=5, soft=.01):
    """The point of a surface nearest to p, `lift` above it."""
    p = A(*p)
    for _ in range(n):
        p = p - grad(sdf, p[None], soft)[0] * sdf(p[None])[0]
    return p + grad(sdf, p[None], soft)[0] * F(lift)


def blot(U, x0, z0, r, seed, k=.35):
    """Signed distance to a stain with an uneven edge. U: 2D points."""
    V = U - A(x0, z0)
    a = np.arctan2(V[:, 1], V[:, 0])
    w = vnoise(np.stack([np.cos(a) * 1.6, np.sin(a) * 1.6, a * 0 + seed], 1).astype(F), 1., seed)
    return (np.hypot(V[:, 0], V[:, 1]) - r * (1 - k + 2 * k * w)).astype(F)


def waves(base_, rows, seed=1):
    """Thick wavy locks combed back. rows: (azimuths in degrees, 0 = nose, z at the root, length, radius, how far they stand off, degrees they run back, how far the tip turns out)."""
    rnd, out = random.Random(seed), []
    for az, z0, L, r, lift, back, flip in rows:
        for a in az:
            sg = 1 if a > 0 else -1
            a0, l, z = a + rnd.uniform(-4, 4), L * rnd.uniform(.85, 1.20), z0 + rnd.uniform(-.008, .008)
            sw = back * rnd.uniform(.8, 1.2) * min(1., max(0., (176 - abs(a)) / 50))
            ph, amp = rnd.uniform(-.5, .5), rnd.uniform(5.0, 8.5)
            pts = []
            for p in np.linspace(0, 1, 7):
                b = math.radians(a0 + sg * (sw * p + amp * math.sin(ph + TAU * .85 * p) * min(1, p * 3)))
                ds = A(math.sin(b), -math.cos(b), 0)
                h = z - l * p + flip * .55 * p ** 4
                x = ds * F(float(front_hit_r(base_, ds, h)) + .004 + lift * math.sin(math.pi * (.18 + .74 * p)) + flip * p ** 3) + A(0, 0, h)
                pts.append(tuple(float(v) for v in x))
                if len(pts) == 4:
                    mid = tuple(float(v) for v in ds)
            out.append((pts, r * rnd.uniform(.85, 1.15), mid))
    return out


def tartan(col, u, v, P):
    """Woven check: dark bands both ways, cream and green lines."""
    p = F(.066)
    tw = (.5 + .5 * np.sin((u + v) * F(TAU / .0044)))
    fu, fv = (u / p) % 1, (v / p) % 1
    bu, bv = step(.235, .215, np.abs(fu - .5)), step(.235, .215, np.abs(fv - .5))
    col = mix(col, RED_DK, bu * (.42 + .22 * tw))
    col = mix(col, RED_DK, bv * (.42 + .22 * (1 - tw)))
    for c_, at, w, a in ((CREAM, .0, .030, .80), (PINE, .43, .034, .80), (PINE, .57, .034, .80)):
        lu, lv = (np.abs((f_ - at + .5) % 1 - .5) for f_ in (fu, fv))
        col = mix(col, c_, step(w, w * .72, lu) * a * (.62 + .38 * tw))
        col = mix(col, c_, step(w, w * .72, lv) * a * (.62 + .38 * (1 - tw)))
    return col * (1 + .10 * (vnoise(P, 700, 3) - .5))[:, None]


def keeper():
    ch = Character(NAME)
    J = ch.J
    b = body(ch, belly=((0, .000, .812), (.262, .222, .222)), chest=((0, .084, 1.005), (.202, .142, .170)), hips=((0, .088, .660), (.216, .174, .138)),
             sh=(.080, .074), slope=(.088, .070), neck=.100, leg=(.114, .092, .080), seat=.108, pec=.045)
    SR = (.086, .090, .090, .087, .083, .070, .060)                         # sleeves
    BARE = (.080, .080, .074, .066, .075, .067, .046)

    # ================================================================ skin: neck, what the open collar shows, forearms
    skin_ = lambda P: smin(smin(b.torso(P), b.neck(P), .05), b.arms(P, BARE), .045)
    UNDER = lambda P: 1.140 + 1.8 * P[:, 0] ** 2                            # edge of the undershirt

    def chest(P):
        z = P[:, 2]
        d = skin_(P) - F(.0045) * step(.0012, -.0012, z - UNDER(P)) * (np.abs(P[:, 0]) < .2)
        return smax(d, np.maximum(np.maximum(1.055 - z, z - 1.345), np.maximum(np.abs(P[:, 0]) - .165, P[:, 1] - .27)), .003)

    def chest_paint(c):
        P, z = c.P, c.P[:, 2]
        e = z - UNDER(P)
        col = T.skin(c, SK, 5, .20 * bell(z, 1.19, .05) + .0 * z)
        h = np.maximum(drawn_hairs(P[:, 0], z, .0092, .016, .00085, 3, 0, .9), drawn_hairs(P[:, 0] + z * .3, z, .0125, .020, .00095, 5, 0, .7))
        col = mix(col, hexc("#3A2A20"), h * bell(P[:, 0], 0, .050) * step(1.205, 1.165, z) * (P[:, 1] < .05) * .8)
        vest = cloth(c, LINEN, LINEN_LT, LINEN_DK, 2) * (.90 + .12 * (.5 + .5 * np.cos(P[:, 0] * F(TAU / .0052))))[:, None]
        on = step(.0008, -.0008, e) * (P[:, 1] < .12)
        col = mix(mix(col, vest, on), LINEN_DK, bell(e, -.010, .0014) * on * .6)
        return dict(col=col, rough=.52 + .33 * on)

    def arm_hairs(P):
        u, v = np.arctan2(P[:, 1] - .095, P[:, 2] - 1.055) * F(.066), np.abs(P[:, 0])
        sd = np.where(P[:, 0] > 0, F(1.3), F(0))
        return np.maximum(drawn_hairs(u + sd, v, .0098, .0175, .00075, 11, .55, .20), .8 * drawn_hairs(u + sd, v, .0135, .0140, .00070, 12, .25, .30))

    def arm_paint(c):
        P = c.P
        col = T.skin(c, SK, 5, .10 * vnoise(P, 14, 3))
        col = mix(col, hexc("#3A2A20"), arm_hairs(P) * step(-.75, -.2, c.S[:, 2]) * .72)
        return dict(col=grime(col, c, np.full(len(P), .06, F), SK * .5, 30), rough=.50)

    # ================================================================ shirt
    END, RX_ = .455, .447
    G = garment(b, hole=(.216, .28, 1.10, .955), front_r=[(.6, .24), (.82, .27), (.95, .24), (1.05, .20), (1.2, .2)])
    calm = lambda P: smin(smin(b.torso(P), b.neck(P), .05) - F(.0125), b.arms(P, SR), .045)          # the shirt without folds
    taut = lambda P: smin(calm(P), ell(P, (0, .002, .962), (.140, .104, .085)), .06)                  # cloth pulled over the dip between chest and belly

    def solid(P):
        q, z = mx(P), P[:, 2]
        x = q[:, 0]
        d = calm(P) - sleeve_folds(b, P, 1.7, 3, .455)
        d = d - .0120 * rumple(P, (12, 6, 6), 9) * bell(x, .262, .034) - .0070 * rumple(P @ rotm(0, 0, 22), (18, 8, 8), 6) * bell(x, .335, .030)
        d = d - .0085 * rumple(P @ rotm(0, 26, 0), (7, 7, 15), 21) * bell(z, .91, .08) * step(.10, .18, x) * (x < .30)              # pushed out of the apron at the sides
        d = d - .0070 * rumple(P, (6, 6, 15), 27) * step(.10, .18, P[:, 1]) * bell(z, .92, .09) * (x < .30)
        return d - .0105 * rumple(P, (4, 4, 17), 8) * bell(z, .800, .035) * step(-.02, .08, P[:, 1])                                 # bloused over the waistband behind

    VC = [(-.001, 1.098), (.024, 1.150), (.056, 1.232), (.075, 1.32), (-.001, 1.32)]                 # the open collar

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P), -cone(P, (0, .085, 1.17), (0, .035, 1.42), .100, .140), .006)
        d = np.maximum(smax(d, np.abs(P[:, 0]) - END, .008), .745 + .008 * vnoise(P, 14, 3) - z)
        return smax(d, -np.maximum(polygon(mx(P)[:, [0, 2]], VC), P[:, 1] - .05), .003)
    # rolled up over the forearm: three turns, each a little further back and thicker
    turn_ = lambda P, r, x0, h: smax(b.arms(P, tuple(q + r for q in SR)) - .0065 * vnoise(P, (30, 14, 14), 3) - .0045 * rumple(P, (22, 9, 9), int(x0 * 1000)), np.abs(np.abs(P[:, 0]) - x0 - .010 * (vnoise(P, 9, 6) - .5)) - h, .010)
    roll = lambda P: np.maximum(np.minimum(np.minimum(turn_(P, .0045, RX_ + .008, .034), turn_(P, .0125, RX_ - .002, .026)), turn_(P, .0185, RX_ - .012, .015)), -(b.arms(P, BARE) - F(.003)))
    CP = [(.020, 1.150), (.040, 1.232), (.070, 1.280), (.20, 1.285), (.20, 1.19), (.112, 1.118), (.078, 1.092)]
    neck2 = lambda P: smin(b.neck(P) - F(.004), calm(P), .030)
    colr = lambda P: smax(np.abs(neck2(P) - F(.0185) - .004 * vnoise(P, 12, 4)) - F(.0052), np.where(P[:, 1] < .07, polygon(mx(P)[:, [0, 2]], CP), np.abs(P[:, 2] - 1.214) - .034), .005)
    cold = lambda P: np.where(P[:, 1] < .07, polygon(mx(P)[:, [0, 2]], CP), np.abs(P[:, 2] - 1.214) - .034).astype(F)

    def shirt_paint(c):
        P = c.P
        u, v, armd, sl = G.uv(P)
        col = tartan(cloth(c, RED, RED_LT, RED_DK, 3, 1.1), u, v, P)
        d, al = G.seams(P)
        col = mix(col, RED_DK, step(.0050, .001, np.abs(d)) * .65)
        col = mix(col, CREAM, stitches(np.abs(d) - .0062, al, .0090, .0010) * .45)
        x, z = np.abs(P[:, 0]), P[:, 2]
        sw = bell(np.hypot(x - .235, z - .965), 0, .050) * .9 + bell(P[:, 0], 0, .075) * bell(z, 1.0, .11) * (P[:, 1] > .1) * .7
        col = mix(col, RED_DK, np.clip(sw * step(.22, .45, fbm(P, 16, 3, 7) + .10), 0, 1) * .45)
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#6E5C50")), rough=.84)

    def shirt_d(P):
        d, al = G.seams(P)
        h = .0004 * cloth_weave(P, 1300) + .0011 * (fbm(P, 26, 3, 5) - .5) + .0012 * rumple(P, (9, 9, 30), 33, 4)
        return h - .0014 * step(.0042, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .0062, al, .0090)

    def roll_paint(c):
        P = c.P
        a, x = arm_a(b, P) * F(.095), np.abs(P[:, 0])
        inside = step(.30, .55, vnoise(P, (90, 5, 5), 8)) * .25                                                                    # the pale wrong side of the cloth
        col = tartan(cloth(c, RED * 1.05, RED_LT, RED_DK, 6, 1.4), a + F(.02), x * F(1.) + .018, P)
        col = mix(col, RED_LT * A(1.02, .95, .9), inside + .10)
        col = mix(col, CREAM, stitches(x - RX_ - .024, a, .0085, .0010) * .55)
        return dict(col=grime(col, c, np.full(len(P), .07, F), hexc("#6E5C50")), rough=.86)

    def collar_paint(c):
        P = c.P
        d = cold(P)
        t = P[:, 2] * .5 + np.abs(P[:, 0]) * .86
        col = tartan(cloth(c, RED * 1.04, RED_LT, RED_DK, 5, 1.6), P[:, 0] + .02, P[:, 2] + .5 * P[:, 1], P)
        col = mix(col, CREAM, stitches(d + .0068, t, .0085, .0010) * .6)
        return dict(col=grime(mix(col, RED_DK, step(-.0026, -.0004, d) * .45), c, np.full(len(P), .06, F)), rough=.84)

    # ================================================================ apron: bib, skirt that falls straight from the belly
    WR = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - KC[1])).astype(F)
    drop = lambda P: loft(P, [.28, .50, .66, .78, .86, .95], [.268, .274, .280, .280, .270, .24], [.220, .234, .252, .266, .262, .22], [.030, .030, .032, .034, .034, .04])
    hull = lambda P: smin(taut(P), smax(drop(P), P[:, 2] - .800, .10), .05)

    def skirt_folds(P):
        a, z = WR(P), P[:, 2]
        k = step(.84, .46, z)
        w = np.cos(a * 8.5 + 3.0 * vnoise(np.stack([a * 1.3, z * 1.6, a * 0], 1), 1., 4)) * .5 + .5
        h = k * (.0400 * w ** 1.6 * (.45 + .8 * vnoise(P, 6, 2)) * np.maximum(step(.18, .70, np.abs(a)), .85 * step(.59, .47, z)) + .0070 * w)
        h = h + .0065 * rumple(P @ rotm(0, 24, 0), (6, 6, 13), 15) * bell(z, .905, .045) * step(.55, 1.2, np.abs(a))                   # drawn in by the strings
        h = h + .0050 * rumple(P, (5, 5, 22), 19) * bell(z, .945, .030) * step(.9, .3, np.abs(a))                                      # breaks over the top of the belly
        u_ = F(.44) - np.abs(a) * F(.27)
        h = h + .0085 * (.5 + .5 * np.cos(np.arctan2(z - .896, u_) * 8 + 4 * vnoise(P, 9, 12))) ** 2.5 * bell(np.hypot(u_, z - .896), .085, .055)      # pulled towards the knots at the sides
        h = h + .0060 * rumple(np.stack([P[:, 0], P[:, 1], z + 2.2 * P[:, 0] ** 2], 1), (5, 5, 20), 14) * step(1.09, 1.05, z) * step(.96, 1.0, z)       # the bib sags between the straps
        return h + .0045 * rumple(P @ rotm(0, -32, 0), (8, 8, 10), 23) * bell(z, 1.03, .05) * bell(np.abs(P[:, 0]), .09, .05)
    BIB = [(-.01, 1.104), (.104, 1.100), (.112, 1.092), (.120, 1.048), (.146, .990), (.196, .938), (.262, .908), (.34, .900), (.34, .70), (-.01, .70)]
    HEM = lambda P: .352 + .006 * np.sin(WR(P) * 3 + .6) - .010 * np.abs(WR(P))

    def ap_reg(P):
        z, a = P[:, 2], np.abs(WR(P))
        bib = np.maximum(polygon(mx(P)[:, [0, 2]], BIB), P[:, 1] - .055)
        low = HEM(P) - z
        w = (a - 1.86 - .10 * step(.9, .4, z)) * .27
        cor = np.hypot(np.maximum(w + .030, 0), np.maximum(low + .030, 0)) - .030                                                      # round corners
        return np.minimum(bib, np.maximum(cor, np.maximum(np.maximum(w, low), z - .908))).astype(F)
    AL = F(.0100)                                                                                                                      # how far the canvas lies off the shirt

    def apron(P):
        r = ap_reg(P)
        s = hull(P) - AL - skirt_folds(P)
        rim = step(-.0165, -.0145, r)
        return smax(np.abs(s) - F(.0036) - F(.0014) * rim, r, .003)
    ap_top = lambda P: hull(P) - AL - skirt_folds(P) - F(.0036)                                                                        # its outside, without edges
    au = lambda P: np.where(P[:, 2] > .93, P[:, 0], WR(P) * F(.27)).astype(F)                                                         # metres across the cloth
    PT = [((.150, .455), [(-.036, .034), (.034, .037), (.038, -.034), (-.034, -.037)], "#3E5670", "#6F8AA6", "plain")]                 # a patch near the hem
    PK = (.128, .560, .712)                                                                                                            # the big pocket: half width, bottom, top

    def pk_reg(P, d=0.):
        u, z = au(P), P[:, 2]
        x, y = np.abs(u) - PK[0] - d, np.maximum(PK[1] - d - z, z - PK[2] - .010 * np.cos(u / PK[0] * 4.71) - d)
        cor = np.hypot(np.maximum(x + .026, 0), np.maximum(PK[1] - z + .026, 0)) - .026
        return np.maximum(np.maximum(np.maximum(x, y), cor), P[:, 1] - .02).astype(F)
    pocket = lambda P: smax(np.abs(ap_top(P) - F(.0050) - .0060 * step(.60, .71, P[:, 2]) * bell(np.abs(au(P)), .064, .045)) - F(.0032), pk_reg(P), .003)
    BP = [(-.106, .972), (-.106, 1.052), (-.022, 1.056), (-.020, .974), (-.063, .962)]                                                 # small one on the bib
    bp_reg = lambda P: np.maximum(polygon(P[:, [0, 2]], BP), P[:, 1]).astype(F)
    bpocket = lambda P: smax(np.abs(ap_top(P) - F(.0050) - .0055 * step(1.0, 1.05, P[:, 2]) * bell(P[:, 0], -.063, .030)) - F(.0030), bp_reg(P), .003)

    def stains(col, P, rough):
        u, z = au(P), P[:, 2]
        U = np.stack([u, z], 1)
        fr = P[:, 1] < .05
        on = lambda d: np.where(fr, d, F(9))
        yel = fbm(P, (5, 5, 4), 3, 12)
        col = mix(col, hexc("#C7AC74"), step(.50, .78, yel) * .42)                                                                      # years of washing
        for x0, z0, r, s in ((.062, .905, .042, 3), (-.120, .800, .050, 5), (.020, .655, .060, 7), (-.060, .440, .055, 8), (.165, .620, .040, 9)):        # grease: darker, smoother
            d = on(blot(U, x0, z0, r, s, .45))
            col = mix(col, col * A(.80, .74, .60), step(.003, -.010, d) * .70 + bell(d, 0, .0024) * .25)
            rough = rough - .20 * step(.004, -.004, d)
        tea = on(blot(U, .058, 1.012, .021, 9, .22))
        col = mix(col, hexc("#8E5C2C"), step(.001, -.002, tea) * .24 + bell(tea, 0, .0018) * .62)
        run = np.maximum(np.abs(u - .055 - .003 * np.sin(z * 80)) - .0030 * step(.925, .96, z) - .0006, np.abs(z - .958) - .036)
        col = mix(col, hexc("#8E5C2C"), step(.0012, -.0012, on(run)) * .42)
        tom = np.minimum.reduce([blot(U, -.012, .968, .0145, 21, .5), blot(U, .016, .945, .0062, 22), blot(U, -.034, .945, .0050, 23), blot(U, .004, .995, .0042, 24), blot(U, .030, .972, .0034, 25), blot(U, -.022, .928, .0070, 26),
                                 blot(U, .090, .742, .0120, 27, .5), blot(U, .112, .728, .0060, 28), blot(U, .076, .722, .0040, 29)])
        col = mix(col, hexc("#B83A1C"), step(.0012, -.0012, on(tom)) * .74)
        col = mix(col, hexc("#7A2412"), bell(on(tom), 0, .0015) * .40)
        col = mix(col, hexc("#E09A56"), step(.010, 0, on(tom)) * step(-.001, .001, tom) * .30)
        for sd in (1, -1):                                                                                                              # where he wipes his fingers
            q = (U - A(.205 * sd, .800)) @ np.array([[math.cos(.5 * sd), -math.sin(.5 * sd)], [math.sin(.5 * sd), math.cos(.5 * sd)]], F)
            k = np.floor(q[:, 0] / .0195)
            f_ = np.abs((q[:, 0] / .0195) % 1 - .5) * .0195
            ln = .058 - .008 * np.abs(k + .5) + .012 * vnoise(np.stack([k, k * 0, k * 0], 1).astype(F), 1., 4)
            m = step(.0085, .0045, f_) * step(ln, ln * .5, np.abs(q[:, 1])) * (np.abs(k + .5) < 2.4) * step(.30, .60, vnoise(np.stack([q[:, 0], q[:, 1], q[:, 0] * 0], 1), (300, 26, 1), 6 + sd))
            col = mix(col, hexc("#6B4526") if sd > 0 else hexc("#7C3A20"), m * .55 * (P[:, 1] < .12))
        return col, rough

    def apron_paint(c):
        P, z = c.P, c.P[:, 2]
        u, r = au(P), ap_reg(P)
        col = cloth(c, CAN, CAN_LT, CAN_DK, 2, 1.0)
        slub = vnoise(np.stack([u, z, u * 0], 1), (330, 34, 1), 5) + vnoise(np.stack([u, z, u * 0], 1), (34, 330, 1), 6)
        col = col * (.89 + .12 * slub)[:, None]                                                                                         # uneven yarn
        for d in (np.where(z < .9, np.abs(u), 9), np.abs(z - .700), np.abs(z - .930)):                                                  # creases of the folded canvas
            col = mix(col, CAN_LT, bell(d, 0, .0016) * .45)
            col = mix(col, CAN_DK, bell(d, .0045, .0022) * .22)
        h = z - HEM(P)
        low = z < .60
        for a_, w in ((.040, .0062), (.056, .0026)):
            col = mix(col, RED * 1.02, step(w, w - .0012, np.abs(h - a_)) * low * (.74 + .16 * np.sin(u * 1500)))
        col = mix(col, RED * 1.02, step(.0024, .0014, np.abs(polygon(mx(P)[:, [0, 2]], BIB) + .0235)) * (z > .945) * (P[:, 1] < .05) * .78)      # one line follows the bib
        rough = np.full(len(P), .88, F)
        col, rough = stains(col, P, rough)
        col = mix(col, CAN_LT, stitches(r + .0135, u + z, .0088, .0012) * .9)
        col = mix(col, CAN_DK, bell(r, -.0168, .0012) * .55 + step(-.0026, -.0004, r) * .35)
        U = np.where((P[:, 1] < .15)[:, None], np.stack([u, z], 1), F(9))
        col = patch_over(P, col, U, PT, CREAM, CAN_DK * .6)
        hole = np.where(P[:, 1] < .05, blot(np.stack([u, z], 1), -.176, .520, .0062, 31, .3), 9)                                        # a cigarette's burn
        col = mix(col, hexc("#3A2618"), bell(hole, .0004, .0020) * .9 + step(0, -.001, hole) * .92)
        ins = np.einsum("ij,ij->i", c.S, grad(hull, P, .004)) < 0                                                                       # the inside of the canvas
        col = np.where(ins[:, None], col * A(.80, .78, .74), col)
        return dict(col=grime(col, c, .05 + .24 * step(.50, .35, z), hexc("#6E604C")), rough=np.clip(rough, .3, 1))

    def apron_d(P):
        u, z, r = au(P), P[:, 2], ap_reg(P)
        h = .00045 * np.sin(u * F(TAU / .0046)) * np.sin(z * F(TAU / .0046)) + .0012 * (fbm(P, 24, 3, 5) - .5) + .0012 * rumple(P, (9, 9, 24), 31, 4)
        for d in (np.where(z < .9, np.abs(u), 9), np.abs(z - .700), np.abs(z - .930)):
            h = h + .0008 * bell(d, 0, .0022)
        h = h - .0010 * bell(r, -.0168, .0011) + .0007 * stitches(r + .0135, u + z, .0088)
        return h + patch_h(np.where((P[:, 1] < .15)[:, None], np.stack([u, z], 1), F(9)), PT, .0020)

    def pocket_paint(reg, thread=CAN_LT):
        def f(c):
            P, z = c.P, c.P[:, 2]
            r, u = reg(P), au(P)
            col = cloth(c, CAN * .97, CAN_LT, CAN_DK, 5, 1.4)
            col, rough = stains(col, P, np.full(len(P), .88, F))
            col = mix(col, thread, stitches(r + .0070, u + z, .0088, .0012) * .9)
            col = mix(col, CAN_DK, step(-.0026, -.0004, r) * .5)
            if reg is pk_reg:
                col = mix(col, CAN_LT, (stitches(u - .010, z, .0088, .0012) + stitches(u - .016, z + .004, .0088, .0012)) * .9)
                col = mix(col, CAN_DK, bell(u, .013, .0012) * .7)
                col = mix(col, RED, step(.0052, .0040, np.abs(z - PK[2] - .010 * np.cos(u / PK[0] * 4.71) + .0165)) * .74)
            return dict(col=grime(col, c, np.full(len(P), .10, F), hexc("#6E604C")), rough=np.clip(rough, .3, 1))
        return f

    # ---- tapes: round the neck and the waist, tied behind
    def tape(C, on, lift, w=.0115, th=.0032):
        C = np.array(C, F)

        def f(P):
            d = tube3(P, C)[0]
            return smax(np.abs(on(P) - F(lift)) - F(th), d - F(w), .002)
        return f
    NS_ = [stick(calm, p, .008) for p in curve([(.094, -.120, 1.090), (.098, -.050, 1.130), (.104, .030, 1.168), (.104, .100, 1.186), (.070, .175, 1.196), (0, .205, 1.200)], 4)]
    strap = tape(NS_, calm, .0080)
    strap2 = lambda P: strap(mx(P))
    ZT = .896
    BK = ray_in(solid, (0, KC[1], ZT), (0, 1, 0))
    band_ = lambda P: np.maximum(smax(np.abs(solid(P) - F(.0070)) - F(.0030), np.abs(P[:, 2] - ZT + .004 * np.cos(WR(P) * 5)) - .0105, .002), 1.72 - np.abs(WR(P)))
    bq = lambda P: (P - BK - A(0, .010, 0))

    def bow(P):
        """Two loops and two ends, flat tape."""
        q = bq(P)
        d = ell(q, (0, .006, 0), (.0135, .0120, .0125))
        for s, dz, L in ((1, .0, .105), (-1, -.004, .135)):
            lp = curve([(.004 * s, .006, 0), (.032 * s, .016, .024 + dz), (.066 * s, .017, .012 + dz), (.064 * s, .012, -.014 + dz), (.034 * s, .006, -.012), (.004 * s, .004, 0)], 4)
            for i in range(len(lp) - 1):
                e = cone(q * A(1, .55, 1), tuple(lp[i] * A(1, .55, 1)), tuple(lp[i + 1] * A(1, .55, 1)), .0030, .0030)
                d = np.minimum(d, e)
            tl = curve([(.004 * s, .006, -.004), (.022 * s, .012, -.040), (.030 * s, .008, -.080), (.026 * s + .008, .010, -L)], 4)
            al_ = np.clip(-q[:, 2] / F(L), 0, 1)
            cx, cy = np.interp(-q[:, 2], -tl[:, 2], tl[:, 0]).astype(F), np.interp(-q[:, 2], -tl[:, 2], tl[:, 1]).astype(F)
            e = np.maximum(np.maximum(np.abs(q[:, 0] - cx) - .0105, np.abs(q[:, 1] - cy - .003 * np.sin(q[:, 2] * 70 + s)) - .0028), np.maximum(-q[:, 2] - L, q[:, 2] + .006))
            d = np.minimum(d, e + 0 * al_)
        return d

    def tape_paint(c):
        P = c.P
        col = cloth(c, CAN * 1.02, CAN_LT, CAN_DK, 8, 1.6)
        k = .5 + .5 * np.sin((P[:, 0] + P[:, 2]) * F(TAU / .0042)) * np.sin((P[:, 1] - P[:, 2]) * F(TAU / .0042))
        return dict(col=grime(col * (.88 + .16 * k)[:, None], c, np.full(len(P), .10, F), hexc("#6E604C")), rough=.88)

    # ================================================================ cloth over his left shoulder
    X0 = lambda P: .150 + .010 * np.sin(P[:, 2] * 22 + 1) * step(1.12, 1.02, P[:, 2]) + .018 * step(.06, .16, P[:, 1])
    lay = lambda P: smin(calm(P), np.maximum(hull(P) - AL, P[:, 1]), .004)
    cu = lambda P: (P[:, 0] - X0(P)).astype(F)

    def cl_end(P):
        """Metres to the cloth's lower end, front and back."""
        z = P[:, 2]
        fr = .908 + .10 * cu(P) - z
        bk = .985 - .12 * cu(P) - z
        return np.where(P[:, 1] < .10, fr, bk).astype(F)

    def cl_lift(P):
        u = cu(P)
        f_ = .0075 * np.cos(u * F(TAU / .046) + 1.2 * np.sin(P[:, 2] * 17) + .6) + .0040 * np.cos(u * F(TAU / .021) + 2 * vnoise(P, 14, 5))      # gathered lengthwise
        return F(.0160) + f_ * step(.0, .03, -np.abs(u) + .060) + .0050 * bell(P[:, 2], 1.10, .05) * (P[:, 1] < 0)

    def towel(P):
        u, e = cu(P), cl_end(P)
        w = .0530 + .006 * np.sin(P[:, 2] * 40 + P[:, 1] * 30)
        k = np.abs((u / .0088) % 1 - .5) * 2                                                                                            # the fringe
        e = e - .0130 * step(.30, .65, k)
        return smax(np.abs(lay(P) - cl_lift(P)) - F(.0062), np.maximum(np.maximum(np.abs(u) - w, e), .80 - P[:, 2]), .004)

    def linen(c, u, v, seed=0, dirt=.05):
        """Striped kitchen cloth. u across, v metres from its end."""
        col = cloth(c, LINEN, LINEN_LT, LINEN_DK, 4 + seed, 1.2)
        yarn_ = .90 + .10 * np.sin(u * 1400) * np.sin(v * 1400)
        w = np.abs(u)
        for a_, t in ((.0400, .0050), (.0290, .0020), (.0200, .0011)):
            col = mix(col, STR, step(t, t - .0011, np.abs(w - a_)) * .86 * yarn_)
        for a_, t in ((.0300, .0060), (.0440, .0022), (.0540, .0012)):
            col = mix(col, STR, step(t, t - .0011, np.abs(v - a_)) * .80 * yarn_)
        col = mix(col, hexc("#BFA36A"), step(.55, .80, fbm(c.P, 13, 3, 4 + seed)) * .35)
        return dict(col=grime(col, c, np.full(len(u), dirt, F), hexc("#6E604C")), rough=.92)

    def towel_paint(c):
        P = c.P
        r = linen(c, cu(P), -cl_end(P))
        d = blot(P[:, [0, 2]], .165, .985, .016, 5, .4)
        r["col"] = mix(r["col"], hexc("#A8562A"), np.where(P[:, 1] < 0, step(.002, -.003, d) * .42 + bell(d, 0, .0018) * .30, 0))
        return r
    towel_d = lambda P: .0007 * np.sin(cu(P) * F(TAU / .0044)) * np.sin(P[:, 2] * F(TAU / .0044)) + .0008 * (fbm(P, 40, 2, 3) - .5)

    # ================================================================ trousers and shoes
    trs, trs_d0, trs_p0 = pleated(b, TRO, .014, .142, .800, .0, 5)

    def cordu(P):
        a, r = leg_a(P)
        return np.where(P[:, 2] < .60, a * F(.105), np.arctan2(P[:, 0], -(P[:, 1] - .08)) * F(.22)).astype(F)
    trs_d = lambda P: trs_d0(P) + .0008 * np.abs(np.sin(cordu(P) * F(math.pi / .0066)))

    def trs_p(c):
        r = trs_p0(c)
        rib = np.abs(np.sin(cordu(c.P) * F(math.pi / .0066)))
        r["col"] = r["col"] * (.80 + .28 * rib)[:, None]
        q = mx(c.P)
        flour = step(.55, .75, fbm(c.P, 22, 3, 8)) * step(.45, .30, c.P[:, 2]) * step(.06, -.02, c.P[:, 1])
        r["col"] = mix(r["col"], hexc("#CFC3A8"), flour * .28 + .20 * bell(np.hypot(q[:, 0] - .155, (c.P[:, 2] - .335)), 0, .03) * (c.P[:, 1] < .05))
        return r

    # ================================================================ head: broad and round, heavy lids, the inner ends of the brows a little up
    E = (.0665, -.1520, 1.502)
    ER = .0405
    NOSE = big_nose(-.002, 1.15, ((0, -.250, 1.446), (.050, .048, .043)), .044, top=1.545, r=(.021, .026, .036))
    KW = dict(skull=((0, .018, 1.558), (.174, .186, .180)), jaw=((0, -.010, 1.420), (.190, .166, .132)), chin=((0, -.138, 1.316), (.058, .044, .036)),
              nape=((0, .108, 1.380), (.134, .088, .092)), ridge=.034, cheek=((.110, -.128, 1.440), (.069, .060, .053)), eye=E, er=ER, lid=(.0150, -.14), low=.0160, bag=1.9,
              ear=1.18, ear_out=.012, folds=1.45, jowl=1.7, nose=NOSE, mouth=NS(z=1.334, w=.068, c=.95, skew=.020, open=.025, up=.0060, lo=.0115))
    CORNER = lid_corners(E, ER, .0150, -.14, .0160, .031, False)
    f0 = face(**KW)

    def more(P, q, d):
        d = CORNER(q, d)
        d = smin(d, ell(P, (0, -.030, 1.302), (.136, .118, .054)), .04)                                                                  # a soft double chin
        d = d + .0040 * bell(P[:, 2] - 1.300 - 1.6 * P[:, 0] ** 2, 0, .007) * step(-.02, -.08, P[:, 1])
        dm = np.hypot(q[:, 0] - .162, (P[:, 2] - 1.392))
        return d + .0040 * bell(dm, 0, .012) * (P[:, 1] < 0)                                                                             # dimples of a man who smiles
    f = face(**KW, extra=more)

    def head_more(c, r):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        col = r["col"]
        off = step(-.012, .006, NOSE(P, q) - F(.006))
        bagm = np.exp(-(((q[:, 0] - E[0]) / .036) ** 2 + ((z - E[2] + .040 - 3 * (q[:, 0] - E[0]) ** 2) / .012) ** 2)) * fr * off
        col = mix(col, hexc("#8A5A66"), bagm * .40)
        col = mix(col, SK * A(.62, .42, .42), bell(z - E[2] + .056 - 6 * (q[:, 0] - E[0]) ** 2, 0, .0030) * step(.046, .026, np.abs(q[:, 0] - E[0])) * fr * off * .50)
        col = mix(col, hexc("#D0604A"), bell(np.hypot(q[:, 0] - .118, (z - 1.436) * 1.15), 0, .046) * fr * off * .30)                     # red cheeks
        stub = step(1.458, 1.405, z + .12 * step(.13, .19, q[:, 0])) * step(.07, -.02, P[:, 1]) * step(1.225, 1.255, z) * off
        col = mix(col, hexc("#59504E"), stub * (.30 + .14 * fbm(P, 14, 2, 4)))
        hs = drawn_hairs(P[:, 0] + P[:, 1] * .8, z, .0056, .0050, .00066, 21, 0, .35)
        col = mix(col, mix(hexc("#2E2826"), hexc("#CFC6BC"), step(.45, .6, vnoise(P, 160, 6))), hs * stub * .50)
        # the hair at the temples thins out to single short ones instead of stopping at an edge
        ed = np.maximum(F(-.040) - P[:, 1], F(1.500) - z)
        on = step(.034, .004, ed + .010 * (vnoise(P, 90, 3) - .5)) * step(.045, .02, P[:, 1]) * step(.0045, .0015, f.base(P))      # not on the ears
        th = np.maximum(drawn_hairs(P[:, 1] + .35 * z, z, .0040, .0150, .00085, 31, .0, .10), drawn_hairs(P[:, 1] + .35 * z, z, .0056, .0190, .00095, 32, .0, .14))
        col = mix(col, HAIR * .95, on * .30)
        col = mix(col, HAIR * 1.05, np.clip(th * on * 1.5, 0, 1) * .92)
        col = mix(col, SK * .50, step(1.622, 1.655, z) * .45)                                                                            # shade of the cap
        return dict(col=col, rough=r["rough"])

    # ---- moustache: a thick brush that hangs over the upper lip
    MC = curve([tuple(p) for p in on_front(f.core, [(.006, 1.404), (.048, 1.399), (.092, 1.380), (.128, 1.352)], .020)] + [(.156, -.142, 1.322)], 4)
    MR = curve([(.029,), (.043,), (.042,), (.031,), (.010,)], 4)[:, 0]
    TM = Mane(tash(MC, MR, 17, ((.0, .66, 8), (.16, .66, 8), (.40, .58, 6)), droop=40, flare=.022), 1.15, 340, 4, .0010)
    moustache = lambda P: np.minimum(TM.sdf(P), chain(mx(P), MC, MR * F(.70), .010))

    # ---- thick wavy hair, combed back from under the cap, turning out in the neck
    HM = Mane(waves(f.base, ((both(84, 99, 114, 129, 144, 159, 174), 1.640, .125, .0290, .020, 26, .004), (both(92, 107, 122, 137, 152, 167), 1.585, .118, .0285, .022, 24, .006),
                             (both(100, 115, 130, 145, 160, 175), 1.525, .108, .0265, .018, 20, .014), (both(108, 124, 140, 156, 172), 1.465, .088, .0230, .012, 14, .022),
                             (both(80,), 1.560, .100, .0150, .004, 6, .0), (both(64, 74), 1.655, .062, .0190, .012, 30, .004)), 8), 1.55, 240, 6, .0016)
    # two that fall on his forehead
    FR_ = []
    for pts, r_ in (([(.018, 1.690), (.050, 1.672), (.080, 1.646), (.094, 1.618), (.084, 1.596)], .0170), ([(.052, 1.690), (.088, 1.668), (.116, 1.638), (.122, 1.608)], .0150), ([(-.034, 1.690), (-.066, 1.666), (-.090, 1.640), (-.088, 1.616)], .0150)):
        C_ = [front(f.base, x, z) for x, z in pts]
        FR_.append(([tuple(p + n * F(.006 + .012 * math.sin(math.pi * i / (len(C_) - 1)))) for i, (p, n) in enumerate(C_)], r_, (0, -1, .2)))
    HF = Mane(FR_, 1.4, 240, 9)

    def hair(P):
        under = stubble(f, P, .0085, 1.428, 1.500, -.040)
        return smax(np.minimum(np.minimum(HM.sdf(P), HF.sdf(P)), under), -f.base(P) - .006, .002)

    def hair_paint_(c):
        a, b_ = HM.paint(HAIR * 1.15, HAIR_LT, .60, .52, lambda P: .85 * step(1.56, 1.45, P[:, 2]) + .55 * step(.06, -.02, P[:, 1]))(c), HF.paint(HAIR * 1.15, HAIR_LT, .60, .45)(c)
        m = HF.sdf(c.P) < HM.sdf(c.P)
        return dict(col=np.where(m[:, None], b_["col"], a["col"]), rough=np.where(m, b_["rough"], a["rough"]).astype(F))
    hair_rel = lambda P: np.where(HF.sdf(P) < HM.sdf(P), HF.relief(P), HM.relief(P))

    # ---- the cook's cap: a folded side cap, worn a little to his right
    CR = rotm(9, -7, 6)
    cl = lambda P: (P - A(-.006, .022, 1.648)) @ CR
    CZ, CX_, CY_ = [-.03, .0, .045, .085, .112, .124], [.170, .170, .160, .118, .066, .040], [.204, .206, .206, .204, .196, .180]
    capv = lambda q, r=0.: loft(q, CZ, [v + r for v in CX_], [v + r for v in CY_], [.0] * 6)

    def cap_shell(q, r=0.):
        top = q[:, 2] - .118 - .016 * step(.10, .20, np.abs(q[:, 1])) + .0025 * vnoise(q, 20, 4) * 2
        d = smax(capv(q, r) - .0030 * rumple(q, (9, 9, 22), 5), top - F(r), .014)
        return smax(d, -cone(q, (0, -.30, .148), (0, .30, .148), .034, .034), .010)                                                     # the crease along the top
    FE = lambda q: .062 + .020 * np.cos(np.arctan2(q[:, 0], -q[:, 1]) * 2) * -1 + .006 * np.sin(q[:, 1] * 9)                              # upper edge of the turned-up flap
    cap = lambda P: (lambda q: np.maximum(smax(cap_shell(q), -.004 - q[:, 2], .005), -smax(capv(q, -.010), q[:, 2] - .035, .01)))(cl(P))

    def flap_c(P):
        q = cl(P)
        d = np.abs(cap_shell(q) - F(.0055) - .004 * step(.02, .07, q[:, 2])) - F(.0036)
        return smax(d, np.maximum(q[:, 2] - FE(q), -.010 - q[:, 2]), .003)
    fe_d = lambda q: np.maximum(q[:, 2] - FE(q), -.010 - q[:, 2]).astype(F)

    def cap_paint(fl):
        def g(c):
            q = cl(c.P)
            col = cloth(c, LINEN * A(1.0, .985, .95), LINEN_LT, LINEN_DK, 5, 1.3)
            col = col * (.97 + .03 * np.sin(q[:, 1] * 1400) * np.sin((q[:, 2] + q[:, 0]) * 1400))[:, None]
            al = np.arctan2(q[:, 0], -q[:, 1]) * F(.19)
            if fl:
                e = fe_d(q)
                col = mix(col, RED, step(.0052, .0040, np.abs(e + .0060)) * .88)                                                          # red piping
                col = mix(col, LINEN_DK, stitches(e + .0165, al, .0080, .0011) * .8)
                sw = bell(q[:, 2], -.004, .014) * step(.30, .60, fbm(c.P, 15, 3, 9))
                col = mix(col, hexc("#B99E62"), sw * .60)
            else:
                col = mix(col, LINEN_DK, step(.0040, .001, np.abs(q[:, 0])) * (q[:, 2] > .05) * .7)
                col = mix(col, LINEN_DK, stitches(np.abs(q[:, 0]) - .0060, q[:, 1], .0080, .0010) * (np.abs(q[:, 1]) > .16) * .8)
            sp = np.where(q[:, 0] > 0, blot(q[:, [1, 2]], -.060, .048, .017, 4, .5), blot(q[:, [1, 2]], .045, .070, .021, 8, .5))
            col = mix(col, hexc("#B08C50"), step(.002, -.004, sp) * .34 + bell(sp, 0, .0018) * .30)
            return dict(col=grime(col, c, np.full(len(c.P), .05, F), hexc("#7A6C54")), rough=.86)
        return g
    cap_d = lambda P: .0005 * cloth_weave(P, 1100) + .0012 * (fbm(P, 24, 3, 5) - .5) - .0012 * step(.0040, .001, np.abs(cl(P)[:, 0])) * (cl(P)[:, 2] > .05)
    flap_d = lambda P: .0005 * cloth_weave(P, 1100) + .0012 * (fbm(P, 24, 3, 5) - .5) + .0009 * step(.0056, .0040, np.abs(fe_d(cl(P)) + .0060)) + .0006 * stitches(fe_d(cl(P)) + .0165, np.arctan2(cl(P)[:, 0], -cl(P)[:, 1]) * F(.19), .0080)

    # ---- pencil behind his right ear
    PA, PZ_ = A(-.2045, -.128, 1.514), A(-.2060, .064, 1.556)
    pdv = (PZ_ - PA) / np.sqrt(((PZ_ - PA) ** 2).sum())
    PL = float(np.sqrt(((PZ_ - PA) ** 2).sum()))

    def pencil(P):
        q = P - PA
        s = q @ pdv
        r = q - s[:, None] * pdv
        a = np.arctan2(r[:, 2], r[:, 0])
        rr = norm(r) * (1 + .06 * np.cos(a * 6))                                                                                         # six sides
        return np.maximum(rr - np.interp(s, [0, .024, PL - .001, PL], [.0006, .0068, .0068, .0055]).astype(F), np.abs(s - PL / 2) - PL / 2) * F(.8)

    def pencil_paint(c):
        s = (c.P - PA) @ pdv
        col = mix(hexc("#D9921A"), hexc("#FFD064"), np.clip(c.edge, 0, 1) * .5)
        col = mix(col, hexc("#A86A3C"), step(.80, .92, vnoise(c.P, (300, 60, 300), 3)) * .5)                                              # chewed
        col = np.where((s < .026)[:, None], hexc("#E6C295"), col)
        col = np.where((s < .008)[:, None], hexc("#26242A"), col)
        col = np.where((s > PL - .024)[:, None], hexc("#B9B6B0") * (.8 + .2 * np.sin(s * 2600))[:, None], col)
        col = np.where((s > PL - .011)[:, None], hexc("#D8706E"), col)
        return dict(col=col, rough=.42, metal=((s > PL - .024) & (s < PL - .011)) * .8)

    # ================================================================ small things
    p_, n_ = front(lambda P: bpocket(P) if False else ap_top(P), -.066, 1.030)
    NB = basis(n_ * A(1, 1, .3))
    nq = lambda P: (P - p_) @ NB
    TL = rotm(0, -7, 0)
    pad = lambda P: box(nq(P), (.006, .0035, .026), (.027, .0044, .044), .002, TL)
    padp = lambda P: box(nq(P), (.006, .0035, .026), (.0255, .0030, .0455), .001, TL)
    wire = lambda P: (lambda q: beads(q, [(-.018 + .008 * i, .0035, .0) for i in range(7)], .0034))((nq(P) - A(.006, 0, .026)) @ TL - A(0, 0, .0445))
    pen = lambda P: (lambda q: np.minimum(cone(q, (-.029, .003, -.03), (-.034, .003, .058), .0050, .0050), box(q, (-.0332, .0098, .044), (.0020, .0014, .015), .001)))(nq(P))

    def pad_paint(c):
        q = (nq(c.P) - A(.006, 0, .026)) @ TL
        col = mix(hexc("#2E6A62"), hexc("#7FB3A4"), np.clip(c.edge, 0, 1) * .7 + .25 * vnoise(c.P, 60, 2))
        return dict(col=mix(col, CREAM, step(.0010, -.0010, np.maximum(np.abs(q[:, 0]) - .016, np.abs(q[:, 2] - .022) - .010)) * .9), rough=.6)
    pages = lambda c: dict(col=mix(hexc("#F2EBD6"), hexc("#A89F8C"), .5 + .5 * np.sin(nq(c.P)[:, 1] * 4200)), rough=.85)
    pen_p = lambda c: dict(col=np.where((nq(c.P)[:, 2] > .030)[:, None], hexc("#8E1F1C"), hexc("#DAD6CC")), rough=.3)

    # bottle opener on a string at his right side
    H0 = stick(ap_top, (-.212, -.100, .862), .004)
    HB = basis(grad(ap_top, H0[None], .02)[0] * A(1, 1, 0))
    oq = lambda P: (P - H0) @ HB

    def opener(P):
        q = oq(P) - A(0, .004, -.098)
        U = q[:, [0, 2]]
        hd = np.maximum(np.hypot(U[:, 0], (U[:, 1] + .052) * .82) - .0205, -(np.hypot(U[:, 0], (U[:, 1] + .054) * .85) - .0110))
        sh_ = np.maximum(np.abs(U[:, 0]) - .0072 - .0030 * bell(U[:, 1], .032, .016), np.abs(U[:, 1] - .002) - .046)
        d = np.minimum(hd, sh_)
        d = np.maximum(d, -(np.hypot(U[:, 0], U[:, 1] - .038) - .0042))
        return smax(d, np.abs(q[:, 1]) - .0030, .0012)
    string = lambda P: chain(oq(P), curve([(0, .002, .026), (.004, .004, .0), (-.002, .005, -.030), (0, .004, -.060)], 5), [.0019] * 16)
    sknot = lambda P: ell(oq(P), (.0, .004, .026), (.0060, .0050, .0052))

    # buttons: two on the bib where the straps are sewn, those of the shirt
    btn = []
    for s in (1, -1):
        p, n = front(ap_top, s * .092, 1.078)
        btn.append((lambda P, p=p, n=n: button(P, p + n * F(.003), n, .0110, .0044), metal))
    for x, z in ((.026, 1.128), (.050, 1.186)):                                                                                          # open: they sit on his left edge
        p = stick(colr, (x + .006, -.10, z), .0)
        n = grad(colr, p[None], .006)[0]
        btn.append((lambda P, p=p, n=n: sewn_button(P, p + n * F(.002), n, .0085), flat(hexc("#E8DDC4"), .30)))

    # ---- wrist watch, shaped by V3's own arm
    def watch_():
        x0 = .583
        co = ch.v3_co[(np.abs(ch.v3_co[:, 0] - x0) < .010) & (ch.v3_co[:, 2] > .9)]
        cy, cz = (co[:, 1].min() + co[:, 1].max()) / 2, (co[:, 2].min() + co[:, 2].max()) / 2
        ang, rad = np.arctan2(co[:, 2] - cz, co[:, 1] - cy), np.hypot(co[:, 1] - cy, co[:, 2] - cz)
        gr = np.linspace(-math.pi, math.pi, 25)
        pro = np.array([rad[np.abs((ang - g + math.pi) % TAU - math.pi) < .30].max(initial=0) for g in gr])
        pro = np.where(pro > 0, pro, np.median(rad)) + .0045
        ry = float(np.interp(math.pi / 2, gr, pro))
        ring = lambda P: smax(np.abs(np.hypot(P[:, 1] - cy, P[:, 2] - cz) - np.interp(np.arctan2(P[:, 2] - cz, P[:, 1] - cy), gr, pro).astype(F) - .001) - .0034, np.abs(P[:, 0] - x0) - .0105, .002)
        C0 = A(x0, cy, cz + ry + .006)
        case = lambda P: (lambda q: np.minimum(smax(np.hypot(q[:, 0], q[:, 1]) - .0215, np.abs(q[:, 2]) - .0060, .002), box(q, (0, -.0235, 0), (.0034, .0040, .0030), .001)))(P - C0)
        B = np.stack([A(0, -1, 0), A(0, 0, 1), A(-1, 0, 0)], 1).astype(F)
        return ring, case, dial(C0, B, .0215, (hexc("#B9B6AE"), hexc("#5C5852"), hexc("#F2EFE6")), hexc("#F4EDDA"), 1.1, 3.6, sub=True), C0
    W_R, W_C, W_P, W0 = watch_()

    # ---- the rag, crumpled under the palm of the right hand
    RC = A(-.786, .062, .9930)                                              # a little ahead of the palm: its edge shows round the fingers

    def rag(P):
        q = P - RC
        a = np.arctan2(q[:, 1], q[:, 0])
        R = 1 + .09 * np.sin(a * 3 + .7) + .06 * np.sin(a * 5 + 2.1) + .035 * np.sin(a * 9)
        r = np.hypot(q[:, 0] / .152, q[:, 1] / .162) / R
        w = .5 + .5 * np.sin(a * 8 + 5 * vnoise(q, 11, 3) + r * 3)
        top = .0150 + .0190 * step(.55, .86, r) * w * step(1.12, .88, r) + .0020 * step(.5, .9, r)                                         # pressed flat in the middle, folds round it
        d = smax((r - 1) * F(.145), np.maximum(q[:, 2] - top + .010, -q[:, 2] - .010), .010)
        return d * F(.8)

    def rag_paint(c):
        q = c.P - RC
        r = linen(c, q[:, 0] + .098 + .012 * np.sin(q[:, 1] * 26), .168 - np.abs(q[:, 1] + .012 * np.sin(q[:, 0] * 30)), 3, .14)           # its stripes run along the edges
        r["col"] = mix(r["col"] * A(.93, .92, .86), hexc("#8E7A58"), step(.42, .70, fbm(c.P, 17, 3, 8)) * .40)
        return r

    # ================================================================ weights
    def belly_w(V, W, ix):
        """The belly rides on the lowest spine bone alone: when he leans over the counter it stays behind it."""
        g = step(.02, -.10, V[:, 1]) * step(.60, .69, V[:, 2]) * step(1.00, .88, V[:, 2]) * step(.34, .26, np.abs(V[:, 0])) * F(.88)
        W = W * (1 - g)[:, None]
        W[:, ix["Spine"]] += g
        return W
    tmp = Part("tmp", None, None, None)

    def apron_w(V, W, ix):
        """Above the belly like the shirt; the skirt hangs from the hips and is pushed by both thighs, softly mixed, so it never tears between the legs."""
        W0_ = ch._weights(tmp, V, None)
        k, l = step(.70, .40, V[:, 2]) * F(.76), step(-.11, .11, V[:, 0])       # less of the thigh and his knee comes through when he walks, more and the hem sticks out
        S_ = np.zeros_like(W0_)
        S_[:, ix["Hips"]], S_[:, ix["LeftUpLeg"]], S_[:, ix["RightUpLeg"]] = 1 - k, k * l, k * (1 - l)
        t = step(.80, .66, V[:, 2])[:, None]
        return W0_ * (1 - t) + S_ * t
    AW = dict(carry=False, bone_mix=apron_w)

    # ================================================================ parts
    car = lambda P: smin(smin(b.torso(P), b.neck(P), .05), smin(b.legs(P), b.arms(P, BARE), .001), .05)
    ch.carrier(car, ((-.66, -.34, .10), (.66, .36, 1.38)), 9, bone_mix=belly_w)
    BW, BWP = brow_locks(f, [(.022, 1.583, .0135), (.056, 1.597, .0180), (.100, 1.593, .0168), (.146, 1.559, .0048)], .023, 3, .008, n=14)
    f.parts(ch, f.paint(SK, nred=.50, nc=(0, -.256, 1.446), blush=.45, shadow=0, lid_col=hexc("#B0705A"), lid_a=.50, extra=head_more), hexc("#5E3C20"),
            BW, BWP(HAIR * 1.10, HAIR_LT, .66, .55), (.03, -1, .02), veins=.7, pupil=11.0, teeth_p=f.teeth_paint(hexc("#E9DDBB")))
    ch.add(Part("moustache", moustache, ((-.21, -.33, 1.24), (.21, -.06, 1.46)), TM.paint(HAIR * 1.10, HAIR_LT, .60, .66, lambda P: .55 * bell(np.abs(P[:, 0]), .10, .05)), 2000, TM.relief, "Head", .0023, uv=1.35, shade=.7))
    ch.add(Part("hair", hair, ((-.30, -.24, 1.30), (.30, .30, 1.72)), hair_paint_, 3500, hair_rel, "Head", .0032, uv=1.15))
    ch.add(Part("cap", cap, ((-.22, -.23, 1.58), (.22, .27, 1.83)), cap_paint(False), 1300, cap_d, "Head", .0044, uv=1.05))
    ch.add(Part("capflap", flap_c, ((-.23, -.24, 1.57), (.23, .28, 1.80)), cap_paint(True), 1200, flap_d, "Head", .0034, uv=1.15, cast=False))
    ch.add(Part("pencil", pencil, (np.minimum(PA, PZ_) - .012, np.maximum(PA, PZ_) + .012), pencil_paint, 200, None, "Head", .0020, uv=1.3, shade=.5, cast=False, hide=False))
    ch.add(Part("chest", chest, ((-.18, -.20, 1.04), (.18, .29, 1.36)), chest_paint, 750, lambda P: .0004 * vnoise(P, 240, 1) + .0006 * (.5 + .5 * np.cos(P[:, 0] * F(TAU / .0052))) * (P[:, 2] < UNDER(P)), None, .0044, uv=1.0))
    ch.add(Part("forearms", lambda P: smax(b.arms(P, BARE), np.maximum(np.abs(P[:, 0]) - .535, .425 - np.abs(P[:, 0])), .003), ((-.545, -.0, .95), (.545, .20, 1.17)), arm_paint, 900, lambda P: .0003 * vnoise(P, 260, 1), None, .0046, smooth=4, uv=1.0))
    ch.add(Part("shirt", shirt, ((-.47, -.27, .72), (.47, .35, 1.30)), shirt_paint, 3400, shirt_d, None, .0050, smooth=4, uv=1.1))
    many(ch, "rolls", [(roll, roll_paint)], ((-.50, -.04, .90), (.50, .24, 1.20)), 1500, vox=.0040, cast=False, uv=1.05, detail=lambda P: .0005 * cloth_weave(P, 1300) + .0011 * rumple(P, (26, 9, 9), 33, 4))
    many(ch, "collar", [(colr, collar_paint)], ((-.22, -.24, 1.07), (.22, .26, 1.30)), 1200, None, .0036, cast=False, uv=1.1, detail=lambda P: .0004 * cloth_weave(P, 1300) + .0009 * stitches(cold(P) + .0068, P[:, 2] * .5 + np.abs(P[:, 0]) * .86, .0085))
    ch.add(Part("apron", apron, ((-.34, -.30, .31), (.34, .24, 1.12)), apron_paint, 3500, apron_d, None, .0046, uv=1.1, hide=False, **AW))
    many(ch, "pockets", [(pocket, pocket_paint(pk_reg)), (bpocket, pocket_paint(bp_reg))], ((-.17, -.30, .54), (.17, .0, 1.08)), 900, None, .0036, cast=False, uv=1.15, detail=lambda P: .0005 * cloth_weave(P, 1000) + .0008 * stitches(np.minimum(np.abs(pk_reg(P) + .0070), np.abs(bp_reg(P) + .0070)), au(P) + P[:, 2], .0088), **AW)
    many(ch, "tapes", [(strap2, tape_paint), (band_, tape_paint), (bow, tape_paint)], ((-.32, -.22, .73), (.32, .34, 1.24)), 1300, None, .0032, cast=False, hide=False, uv=.85, detail=lambda P: .0005 * cloth_weave(P, 1500))
    ch.add(Part("towel", towel, ((.05, -.27, .86), (.26, .32, 1.24)), towel_paint, 1500, towel_d, None, .0036, uv=1.15, hide=False))
    many(ch, "chestthings", [(pad, pad_paint), (padp, pages), (wire, lambda c: metal(c, **STEEL)), (pen, pen_p)], (p_ - A(.065, .05, .05), p_ + A(.065, .05, .11)), 620, "rigid", .0021, cast=False, hide=False, uv=1.35)
    many(ch, "opener", [(opener, lambda c: metal(c, **STEEL)), (string, flat(hexc("#C9B98E"), .9)), (sknot, flat(hexc("#C9B98E"), .9))], (H0 - A(.06, .06, .19), H0 + A(.06, .06, .045)), 480, None, .0021, cast=False, hide=False, uv=1.2, **AW)
    many(ch, "buttons", btn, ((-.12, -.26, 1.05), (.12, -.02, 1.22)), 360, None, .0020, cast=False, hide=False, uv=1.3)
    many(ch, "watch", [(W_R, lambda c: dict(col=mix(leather(c, hexc("#4A2E1C"), hexc("#A87848")), CREAM, stitches(np.abs(c.P[:, 0] - .583) - .0080, c.P[:, 1] + c.P[:, 2], .0070, .0008) * .6), rough=.5)), (W_C, W_P)], (W0 - A(.03, .10, .13), W0 + A(.03, .10, .02)), 460, "LeftForeArm", .0022, cast=False, hide=False, uv=1.4)
    ch.add(Part("trousers", trs, ((-.33, -.27, .10), (.33, .36, .82)), trs_p, 1900, trs_d, None, .0056, smooth=4, uv=.85))
    fine_shoes(ch, hexc("#4A3222"), hexc("#A98660"), lace=hexc("#8A7A5C"), wear=.9, mud=.30, thread=hexc("#C2A06C"), seed=8,
               extra=lambda P, q, col, on: mix(col, hexc("#D8CCB0"), on * step(.60, .78, fbm(P, 34, 3, 6)) * step(.11, .06, q[:, 2]) * .35))

    def hand_more(c, r):
        P, x = c.P, np.abs(c.P[:, 0])
        m = np.maximum(step(.66, .60, x), .60 * step(.745, .725, x) * step(.665, .685, x)) * step(-.35, .25, c.S[:, 2])
        for s in ("Left", "Right"):
            for n in FINGERS:
                m = np.maximum(m, .8 * step(.011, .006, norm(P - (J[s + "Hand" + n + "1"] + J[s + "Hand" + n + "2"]) * F(.5) - A(0, 0, .010))) * (c.S[:, 2] > .3))
        r["col"] = mix(r["col"], hexc("#3A2A20"), arm_hairs(P) * m * .72)
        return r
    hands(ch, SK, extra=hand_more, puff=.0032, tris=3000, root=.465, red=.36)
    ch.arms["sdf"] = lambda P: b.arms(P, BARE)
    # the ends of V3's right middle and ring finger hang on no finger bone, so hands() finds their tips too far back and paints the nails on the
    # second joint. The right hand is the left one mirrored, 65 mm further out
    cell = lambda fn, k: dict(zip(fn.__code__.co_freevars, fn.__closure__))[k].cell_contents
    tip = cell(ch.arms["paint"], "tip")
    for n in ("Middle", "Ring"):
        cell(tip, "tips")["Right", n] = tip("Left", n) * A(-1, 1, 1) - A(.065, 0, 0)
    ch.add(Part("rag", rag, (RC - A(.190, .200, .025), RC + A(.190, .200, .045)), rag_paint, 520, lambda P: .0008 * np.sin(P[:, 0] * F(TAU / .0044)) * np.sin(P[:, 1] * F(TAU / .0044)) + .0014 * rumple(P, (16, 16, 16), 4, 3), "RightHand", .0034, uv=.80, cast=False, hide=False))
    even(ch)
    return ch


# ================================================================================================ mesh files
def close_webs(ob):
    """V3's index and middle finger have grown together at the tips and leave a pinhole behind them, black in the light: a bit of skin in it."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv, dv = bm.loops.layers.uv.verify(), bm.verts.layers.deform.verify()
    tree = BVHTree.FromBMesh(bm)
    for c in (Vector((.8435 + CX, .0172, 1.0300)), Vector((-.8990 + CX, .0185, 1.0340))):
        bm.faces.ensure_lookup_table()
        near = [bm.faces[tree.find_nearest(c + Vector((0, d, .008)))[2]] for d in (-.006, .006)]
        w = {}
        for f in near:                                                       # half the one finger's, half the other's
            for v in f.verts:
                for g, x in v[dv].items():
                    w[g] = w.get(g, 0) + x / 6
        w = dict(sorted(w.items(), key=lambda q: -q[1])[:4])
        at_ = sum((l[uv].uv for l in near[0].loops), Vector((0, 0))) / 3
        assert w, "the hands have no weights"
        mat, new = near[0].material_index, bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
        for v in new:
            v.co = c + Vector((v.co.x * .0115, v.co.y * .0060, v.co.z * .0060))
            for g, x in w.items():
                v[dv][g] = x / sum(w.values())
        for f in {f for v in new for f in v.link_faces}:
            f.smooth, f.material_index = True, mat
            for l in f.loops:                                                # the colour of the skin beside it
                l[uv].uv = at_ + Vector((l.vert.co.x - c.x, l.vert.co.y - c.y)) * .02
    bm.to_mesh(ob.data)
    bm.free()


def export(ch, clay):
    """The body without the rag, and the rag alone. Same settings as Character.build()."""
    ob, me = ch.ob, ch.ob.data
    k = next(i for i, g in enumerate(ch.geo) if g[3].name == "rag")
    n0 = ch.rag_faces
    # the kit keeps the parts in order, the arms last
    sel = np.zeros(len(me.polygons), bool)
    sel[n0[0]:n0[1]] = True
    tw = bpy.data.objects.new("SM_%s_Rag" % NAME, me.copy())
    bpy.context.scene.collection.objects.link(tw)
    for o, kill in ((ob, sel), (tw, ~sel)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.where(kill)[0]], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    close_webs(ob)
    out = PREV if clay else OUT
    os.makedirs(out, exist_ok=True)
    ch.fbx = os.path.join(out, "SK_%s.fbx" % NAME)
    kw = dict(use_selection=True, use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")
    bpy.ops.object.select_all(action="DESELECT")
    ch.arm.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ch.arm
    bpy.ops.export_scene.fbx(filepath=ch.fbx, object_types={"ARMATURE", "MESH"}, **kw)
    # the rag's own middle becomes its origin
    tw.data.transform(Matrix.Translation(-RAG0))
    tw.modifiers.clear()
    tw.vertex_groups.clear()
    bpy.ops.object.select_all(action="DESELECT")
    tw.select_set(True)
    bpy.context.view_layer.objects.active = tw
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, "SM_%s_Rag.fbx" % NAME), object_types={"MESH"}, **kw)
    print("[KEEPER] body %d tris, rag %d tris" % (len(ob.data.polygons), len(tw.data.polygons)), flush=True)
    return tw, k


def build(ch, tex, clay, reuse):
    """Character.build() without its export, remembering which faces are the rag."""
    parts = [p.name for p in ch.parts]
    seen = {}
    old = ch._weights

    def w(p, V, T_):
        if p.name in parts and T_ is not None:
            seen[p.name] = len(T_)
        return old(p, V, T_)
    ch._weights = w
    cache = os.path.join(PREV, "_%s_faces.json" % NAME)
    ch.build(tex=tex, clay=clay, export=False, reuse=reuse)
    if seen:
        n = 0
        for p in parts:
            if p == "rag":
                ch.rag_faces = (n, n + seen[p])
            n += seen[p]
        os.makedirs(PREV, exist_ok=True)
        json.dump(ch.rag_faces, open(cache, "w"))
    else:
        ch.rag_faces = tuple(json.load(open(cache)))
    return export(ch, clay)


# ================================================================================================ clips
# Everything below is in sculpt space: he faces -Y, x > 0 is his left, his middle is 0, the counter's inner edge lies at y = -EDGE.
EDGE, TOP = .30, .92                                                       # counter: inner edge in front of his middle, top above his feet
CHAIN = (-.16, -.34)                                                       # the shutter's chain
V_CHAIN = .26                                                              # metres a second


def stance(arm, p):
    """One frame. p: hips (x, y, z), then hip/spine/mid/chest/head as (pitch, yaw, roll), clav (left up, right up, left forward, right forward),
    arms {side: dict(w wrist, e elbow hint, pt fingers, pm palm, g finger curls)}, all in the world: a hand on the counter stays there while he breathes."""
    reset(arm)
    move_hips(arm, p["hips"])
    for n, v in (("Hips", p["hip"]), ("Spine", p["spine"]), ("Spine1", p["mid"]), ("Spine2", p["chest"]), ("Neck", tuple(.35 * v for v in p["head"])), ("Head", tuple(.65 * v for v in p["head"]))):
        pb = bone(arm, n)
        set_world_rot(arm, pb, turn(*v) @ pb.matrix.to_3x3().normalized())
    up, fw = p["clav"][:2], p["clav"][2:]
    for i, (n, sd) in enumerate((("LeftShoulder", 1), ("RightShoulder", -1))):
        pb = bone(arm, n)
        set_world_rot(arm, pb, turn(0, -sd * fw[i], -sd * up[i]) @ pb.matrix.to_3x3().normalized())
    plant_feet(arm, *p.get("feet", ((.012, 0, 0), (-.012, 0, 0))))
    for side in ("Left", "Right"):
        a = p["arms"][side]
        g = dict(a["g"])
        R = turn(*p["hip"]) if a.get("body") else Matrix.Identity(3)
        reach(arm, side, a["w"], R @ Vector(a["e"]), Vector(a["pt"]).normalized(), Vector(a["pm"]).normalized(), thumb=g.pop("thumb"), spread=g.pop("spread"), **g)
        want = Vector(a["w"]) + Vector((CX, 0, 0))
        gap = (bone(arm, side + "Hand").head - want).length
        stance.side[side] = max(stance.side[side], gap)
        stance.miss = max(stance.miss, gap)


stance.miss, stance.side = 0., dict(Left=0., Right=0.)                      # how far a hand stayed behind its target


def at(w, e, pt, pm, g):
    return dict(w=tuple(w), e=tuple(e), pt=tuple(pt), pm=tuple(pm), g=g)


def pose_(**kw):
    d = dict(hips=(0, .004, -.022), hip=(0, 0, 0), spine=(0, 0, 0), mid=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0), clav=(0, 0, 0, 0))
    d.update(kw)
    return d


FLAT = grip((0, 0, 4), (0, -6, 0), (0, -4, 0), (-6, -8, -4), (-13, 0), 8)   # lying on the counter
SOFT = grip((14, 18, 14), (18, 22, 16), (22, 26, 18), (26, 30, 20), (12, 10))
FIST = grip((50, 72, 44), (52, 72, 44), (54, 74, 44), (58, 74, 44), (58, 22))
WIDE = grip((8, 10, 8), (8, 12, 8), (12, 14, 10), (16, 16, 12), (-6, -4), 8)
PALM = grip((8, 10, 8), (8, 12, 8), (12, 14, 10), (16, 16, 12), (8, 6), 7)     # open, the thumb not out to the side
PICK = grip((14, 20, 14), (16, 20, 14), (18, 22, 14), (20, 22, 14), (24, 10))
HELD = grip((32, 36, 20), (28, 34, 20), (4, 8, 4), (-12, -8, -4), (30, 26))      # a thing between the thumb and two fingers, the other two out of the way
LAID = grip((14, 20, 12), (12, 18, 12), (-2, 4, 2), (-16, -8, -4), (-4, 4), 5)   # just let go of it


def rest_left(dz=0.):
    """His left hand on the counter's edge."""
    return at((.290, -.240, TOP + .084 + dz), (.85, .55, -.15), (-.16, -.98, -.15), (.0, -.15, -.98), FLAT)


def rest_right(pat=0., dx=0.):
    """The other one lies on his belly; pat lifts it off."""
    return at((-.268 + dx - .014 * pat, -.170 - .014 * pat, .985 + .036 * pat), (-.90, .28, -.50), (.86, -.411, -.211), (.39, .84, -.636), grip((20, 8, -6), (20, 8, -6), (21, 9, -6), (22, 9, -6), (-18, 0), 3))      # searched: the fingers touch, none sinks in


def idle(t):
    """7 s: breathes, puts his weight from one leg on the other, looks along the yard to his left and right, sighs, pats his belly twice."""
    br = math.sin(TAU * 2 * t)                                              # two breaths
    lf, rt = bump(t, .10, .36, .085), bump(t, .47, .72, .085)
    sigh = bump(t, .755, .90, .07)
    w = .024 * (lf - rt)
    up = bump(t, .79, .835, .022) + bump(t, .865, .910, .022)
    p = pose_(hips=(w, .004 + .004 * abs(lf - rt), -.022 - .004 * abs(lf - rt) - .005 * sigh), hip=(0, 2 * (lf - rt), -28 * w), spine=(.8 * br, 1 * (lf - rt), 40 * w), mid=(-1.4 * br - 1.5 * sigh, 1.5 * (lf - rt), 34 * w),
              chest=(3 - 1.6 * br - 2.5 * sigh + 1.5 * (lf + rt), 3 * lf - 8 * rt, 20 * w), head=(-9 + 1.2 * br + 9 * sigh + 5 * (lf + rt), 37 * lf - 36 * rt, 4 * lf - 5 * rt + 2 * sigh),
              clav=(2 + 2.2 * br + 4 * sigh, 1 + 2.2 * br + 4 * sigh, 13 + 7 * lf, 0))
    p["arms"] = dict(Left=rest_left(), Right=rest_right(up))
    b = p["arms"]["Right"]
    b["w"] = (b["w"][0] + w * .8, b["w"][1] - .003 * br - .004 * abs(lf - rt), b["w"][2] + .003 * br)
    return p


def over(p, q, w):
    """p, with w of q on it."""
    return blend([(1 - w, p), (w, q)])


def path(keys, t):
    """Poses at times, run through softly. keys: [(t, value)]."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if t <= b:
            return over(x, y, s01((t - a) / (b - a)))
    return keys[-1][1]


def spline(keys, t):
    """Through every key without stopping at it (Hermite, slopes from the neighbours), still at both ends. keys: [(t, tuple)]."""
    T_, V = [k[0] for k in keys], [np.array(k[1], np.float64) for k in keys]
    if t <= T_[0]:
        return tuple(V[0])
    if t >= T_[-1]:
        return tuple(V[-1])
    i = next(i for i in range(len(T_) - 1) if t <= T_[i + 1])
    m = lambda j: V[0] * 0 if j in (0, len(V) - 1) else (V[j + 1] - V[j - 1]) / (T_[j + 1] - T_[j - 1])
    h = T_[i + 1] - T_[i]
    u = (t - T_[i]) / h
    return tuple(V[i] * (2 * u ** 3 - 3 * u * u + 1) + m(i) * h * (u ** 3 - 2 * u * u + u) + V[i + 1] * (3 * u * u - 2 * u ** 3) + m(i + 1) * h * (u ** 3 - u * u))


LEAN = dict(hips=(-.012, .012, -.036), hip=(9, 8, 0), spine=(2, 2, 0), mid=(13, 9, 0), chest=(14, 13, 0), clav=(2, 4, 4, 24))      # over the counter with the right shoulder first


def wipe(t):
    """4 s: three rounds with the rag, wandering along the counter, the left hand holds him up. Looks up once."""
    a = TAU * t
    c, d = math.cos(3 * a), math.sin(3 * a)
    x, y = -.208 + .083 * c - .055 * math.sin(a), -.350 - .046 * d
    up = bump(t, .60, .86, .10)
    p = pose_(hips=(.004 - .010 * c, .016, -.032), hip=(7, 3 + 1 * c, 1.5 * c), spine=(3 - 1 * d, 1, 0), mid=(9 + 1.6 * d, 3 + 1 * c, 0), chest=(11 + 2.2 * d, 4 + 1.5 * c, 0),
              head=(-7 - 25 * up, -5 + 4 * c * (1 - up) - 12 * math.sin(a) * (1 - up) + 8 * up, 3 - 3 * up), clav=(3, 4 + 2 * d, 20, 20 + 4 * d))
    pt = (.10 + .16 * c, -.985, 0)
    p["arms"] = dict(Left=rest_left(), Right=at((x, y, TOP + RAG_Z), (-.95, .25, .10), pt, (0, 0, -1), FLAT))
    return p


RAG_DROP = .0085                                                           # the rag hangs this much lower than it was modelled, so the ball of the thumb stays out of the counter
RAG_Z = 1.046 - .9830 + RAG_DROP                                           # wrist above the counter when the rag's under side lies on it


def serve(t):
    """1.4 s: down to his side of the counter, up, over and in front of the customer, back on his belly."""
    s = t * 1.4
    i = idle(0)
    down = pose_(hips=(-.020, .022, -.050), hip=(7, -6, 2), spine=(3, -3, 0), mid=(7, -5, 2), chest=(8, -7, 5), head=(1, -16, 3), clav=(2, -4, 9, 4))
    far_ = pose_(**LEAN)
    far_["head"] = (-33, -24, -2)
    body_ = path([(0, {k: v for k, v in i.items() if k != "arms"}), (.32, down), (.44, down), (.86, far_), (.98, far_), (1.4, {k: v for k, v in i.items() if k != "arms"})], s)
    r0 = i["arms"]["Right"]
    g = path([(.02, dict(g=r0["g"])), (.18, dict(g=PICK)), (.30, dict(g=PICK)), (.40, dict(g=HELD)), (.89, dict(g=HELD)), (.98, dict(g=LAID)), (1.10, dict(g=LAID)), (1.34, dict(g=r0["g"]))], s)["g"]
    W = [(0, r0["w"]), (.09, (-.335, -.160, 1.000)), (.18, (-.410, -.095, .980)), (.36, (-.395, -.060, .860)), (.42, (-.395, -.060, .860)), (.55, (-.385, -.085, 1.010)), (.66, (-.300, -.200, 1.120)), (.86, SERVE_W), (.93, SERVE_W),
         (1.02, (-.115, -.410, 1.095)), (1.14, (-.245, -.265, 1.115)), (1.27, (-.312, -.150, 1.082)), (1.4, r0["w"])]
    low, top_ = dict(pt=(.14, -.42, -.90), pm=(.93, .30, .05), e=(-.8, .75, -.1)), dict(pt=(.24, -.97, -.02), pm=SERVE_PM, e=(-1, .15, .10))
    end = dict(pt=r0["pt"], pm=r0["pm"], e=r0["e"])
    D = path([(0, end), (.19, low), (.46, low), (.78, top_), (1.00, top_), (1.24, end), (1.4, end)], s)
    p = dict(body_, arms=dict(Left=i["arms"]["Left"], Right=at(spline(W, s), D["e"], D["pt"], D["pm"], g)))
    return p


SERVE_W, SERVE_PM = (-.085, -.452, 1.050), (.74, .16, -.66)                 # wrist and palm at the furthest: over the thing, from his right


def greet(t):
    """1.2 s: hand up beside his head, a short nod."""
    s = t * 1.2
    i = idle(0)
    w = bump(s, .05, 1.10, .34)
    nod = math.exp(-((s - .60) / .11) ** 2)
    wave = math.sin((s - .36) * TAU * 1.9) * bump(s, .34, .92, .14)
    r0 = i["arms"]["Right"]
    hi = pose_(hips=(.006, .008, -.022 - .006 * nod), hip=(0, 0, 0), spine=(1 * nod, 0, 0), mid=(-2 + 2 * nod, -2, 0), chest=(-1 + 4 * nod, -5, -2), head=(-13 + 22 * nod, -3, -5), clav=(4, 13, 9, 4))
    body_ = over({k: v for k, v in i.items() if k != "arms"}, hi, w)
    W = [(0, r0["w"]), (.20, (-.388, -.185, 1.085)), (.42, (-.442, -.150, 1.215)), (.60, (-.446, -.150, 1.225)), (.80, (-.442, -.150, 1.215)), (1.00, (-.390, -.150, 1.090)), (1.10, (-.322, -.140, 1.055)), (1.2, r0["w"])]
    D = path([(0, dict(pt=r0["pt"], pm=r0["pm"], e=r0["e"], g=r0["g"])), (.36, dict(pt=(-.12, -.10, .98), pm=(.18, -.98, .0), e=(-.75, .45, -.75), g=WIDE)), (.84, dict(pt=(-.12, -.10, .98), pm=(.18, -.98, .0), e=(-.75, .45, -.75), g=WIDE)),
              (1.2, dict(pt=r0["pt"], pm=r0["pm"], e=r0["e"], g=r0["g"]))], s)
    pt = (D["pt"][0] + .20 * wave, D["pt"][1], D["pt"][2])
    return dict(body_, arms=dict(Left=i["arms"]["Left"], Right=at(spline(W, s), D["e"], pt, D["pm"], D["g"])))


def shrug(t):
    """1.2 s: both palms up, shoulders up, head to one side: that is not enough."""
    s = t * 1.2
    i = idle(0)
    w = bump(s, .04, 1.14, .32)
    k = bump(s, .24, .92, .20)
    q = pose_(hips=(.0, .012, -.020 + .006 * k), hip=(0, 0, 0), spine=(-1, 0, 0), mid=(-2, 0, 0), chest=(1, 0, 0), head=(-6, 5, 13), clav=(21, 21, 6, 6))
    body_ = over({k_: v for k_, v in i.items() if k_ != "arms"}, q, w)
    A_ = {}
    for side, sg in (("Left", 1), ("Right", -1)):
        a = i["arms"][side]
        end = (sg * .232, -.262, 1.120 + .025 * k)                          # between the two stands for the goods: they begin 45 cm beside him
        mid = (sg * .300, -.250, 1.090) if side == "Left" else (-.318, -.190, 1.112)
        pal = at((0, 0, 0), (sg * .80, .62, -.75), (sg * .20, -.90, .36), (sg * .16, .30, .93), PALM)
        D = path([(0, {n: a[n] for n in ("e", "pt", "pm", "g")}), (.14, dict(e=a["e"], pt=(-sg * .05, -.95, .20) if side == "Left" else (.35, -.90, .1), pm=(-sg * .85, .1, -.4), g=SOFT)), (.36, {n: pal[n] for n in ("e", "pt", "pm", "g")}),
                  (.84, {n: pal[n] for n in ("e", "pt", "pm", "g")}), (1.05, dict(e=a["e"], pt=(-sg * .05, -.95, .20) if side == "Left" else (.35, -.90, .1), pm=(-sg * .85, .1, -.4), g=SOFT)), (1.2, {n: a[n] for n in ("e", "pt", "pm", "g")})], s)
        up = (a["w"][0] - .012 * (side == "Right"), a["w"][1] + .012, a["w"][2] + .046)                          # off the counter before the hand turns
        A_[side] = at(spline([(0, a["w"]), (.065, up), (.17, mid), (.38, end), (.60, (end[0], end[1], end[2] + .006)), (.82, end), (1.03, mid), (1.135, up), (1.2, a["w"])], s), D["e"], D["pt"], D["pm"], D["g"])
    return dict(body_, arms=A_)


# ---- the chain: every hand holds it for PULL of the loop and runs down with it at an even speed, then lets go, goes up beside it and takes it again
PULL, CZ0 = .52, 1.322
CHAIN_E, CHAIN_Y = ((.80, .41, -.67), (.85, .35, -.65)), .018              # where the left elbow goes: hand low (behind the stand with the drinks), hand high; how far he keeps from the counter
GRIP_AT = dict(Left=(.752, .072, 1.003), Right=(-.752, .072, 1.003))        # what the closed hand holds, hand at rest


def hand_on_chain(u):
    """u: 0..1 from closing. -> height of the grip, distance from the chain, how far closed."""
    u = u % 1
    d = V_CHAIN * 1.2 * PULL
    if u < PULL:
        return CZ0 - V_CHAIN * 1.2 * u, 0., 1.
    v = (u - PULL) / (1 - PULL)
    m = V_CHAIN * 1.2 * (1 - PULL)                                         # leaves and takes the chain at its own speed
    h = v ** 3 - 2 * v * v + v, v ** 3 - v * v
    return CZ0 - d + d * (3 * v * v - 2 * v ** 3) - m * (h[0] + h[1]), math.sin(math.pi * v) ** .8, 1 - s01(v / .22) * s01((1 - v) / .22)


def chain_(t):
    p = pose_(hips=(.026, CHAIN_Y, -.010))                                     # turned to the chain, but he looks up past it, to his left, where the shutter moves
    A_ = {}
    for side, sg, ph in (("Left", 1, .5), ("Right", -1, 0.)):
        z, off, cl = hand_on_chain(t + ph)
        k = (z - (CZ0 - V_CHAIN * 1.2 * PULL)) / (V_CHAIN * 1.2 * PULL)      # 1 top, 0 bottom
        a = (Vector((CHAIN[0], CHAIN[1], z)) + Vector((sg * .062, .052, 0)) * off)
        h = max(0., min(1., k)) if sg > 0 else 1.
        e = tuple(q * (1 - h) + w_ * h for q, w_ in zip(*CHAIN_E))
        e = (sg * e[0],) + e[1:]
        A_[side] = dict(at_=tuple(a), top=(0, -.25 * (1 - k), 1), pt=(-sg * .34, -.90, .18 * k), e=e, g=blend([(cl, FIST), (1 - cl, SOFT)]))
        i = 0 if sg > 0 else 1
        c = list(p["clav"])
        c[i], c[2 + i] = 8 + 15 * k, 24
        p["clav"] = tuple(c)
    w = math.cos(TAU * t)                                                   # + : the right hand is high
    p["hips"] = (p["hips"][0], p["hips"][1], p["hips"][2] - .008 * math.sin(TAU * 2 * t))
    d = math.sin(TAU * 2 * t)
    p.update(hip=(3, -14, 0), spine=(3, -4, 0), mid=(6, -4 + 2 * w, 0), chest=(6 + 1.5 * d, -3 + 4 * w, 2 * w), head=(-29 - 1.5 * d, 58 - 5 * w, 3))
    p["chain"] = A_
    return p


def chain_frame(arm, p):
    """The hands go where the closed fist's middle is, not where the wrist is."""
    q = dict(p, arms={s: at((sg * .3, -.2, 1.1), (sg, 0, -1), (0, -1, 0), (-sg, 0, 0), SOFT) for s, sg in (("Left", 1), ("Right", -1))})
    miss = stance.miss
    stance(arm, q)
    stance.miss = miss
    for side in ("Left", "Right"):
        a = p["chain"][side]
        g = dict(a["g"])
        grasp(arm, side, a["at_"], GRIP_AT[side], a["pt"], top=a["top"], elbow=a["e"], thumb=g.pop("thumb"), spread=g.pop("spread"), **g)
        stance.miss = max(stance.miss, (Vector(carried(arm, side + "Hand", GRIP_AT[side])) - Vector(a["at_"])).length)


CLIPS = dict(Idle=(idle, 210, True), Wipe=(wipe, 120, True), Serve=(serve, 42, False), Greet=(greet, 36, False), Chain=(chain_, 36, True), Shrug=(shrug, 36, False))


def make(name):
    f_, last, loop_ = CLIPS[name]
    arm = load_armature()
    snaps = []
    stance.miss = 0.
    for f in range(last if loop_ else last + 1):
        p = f_(f / last)
        (chain_frame if "chain" in p else stance)(arm, p)
        snaps.append(snapshot(arm))
        if name == "Serve" and f in (12, 26, 27, 28):
            print("[KEEPER] Serve frame %d: middle of the hand" % f, tuple(round(v, 3) for v in carried(arm, "RightHand", GRIP_AT["Right"])), flush=True)
    reset(arm)
    for f, sn_ in enumerate(snaps + (snaps[:1] if loop_ else [])):
        key_pose(arm, sn_, f)
    base.RIG_DIR = OUT
    base.export(arm, "Anim_%s_%s" % (NAME, name), last)
    print("[KEEPER] clip %s: %d frames, a hand misses its target by up to %.4f m" % (name, last, stance.miss), flush=True)


# ================================================================================================ pictures and numbers of the clips
class Stage:
    """The finished body (and the rag) with a clip on it, behind a stand-in counter."""
    def __init__(s, clip, clay=False, counter=EDGE, rag=False, path=None):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s.sc = sc = bpy.context.scene
        bpy.ops.import_scene.fbx(filepath=os.path.join(PREV if clay else OUT, "SK_%s.fbx" % NAME))
        s.arm = next(o for o in sc.objects if o.type == "ARMATURE")
        s.ob = next(o for o in sc.objects if o.type == "MESH")
        tex = None if clay else {k: os.path.join(TEX, "T_%s_%s.png" % (NAME, k)) for k in ("BC", "N", "ORM")}
        textured(s.ob.data.materials[0], tex)
        old = set(sc.objects)
        bpy.ops.import_scene.fbx(filepath=path or os.path.join(OUT, "Anim_%s_%s.fbx" % (NAME, clip)))
        s.src = next(o for o in sc.objects if o not in old and o.type == "ARMATURE")
        for o in set(sc.objects) - old:
            o.hide_render = True
        sc.render.fps = 30
        s.f0, s.f1 = s.src.animation_data.action.frame_range
        for pb in s.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        s.rag = None
        if rag:
            old = set(sc.objects)
            bpy.ops.import_scene.fbx(filepath=os.path.join(PREV if clay else OUT, "SM_%s_Rag.fbx" % NAME))
            s.rag = next(o for o in sc.objects if o not in old and o.type == "MESH")
            s.rag.data.materials.clear()
            s.rag.data.materials.append(s.ob.data.materials[0])
        s.edge = counter

    def props(s, chain=False, counter=True):
        def box_(lo, hi, col):
            me = bpy.data.meshes.new("b")
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1)
            for v in bm.verts:
                v.co = Vector([(a + b) / 2 + c * (b - a) for a, b, c in zip(lo, hi, v.co)])
            bm.to_mesh(me)
            o = bpy.data.objects.new("b", me)
            m = bpy.data.materials.new("b")
            m.use_nodes = True
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = col
            b.inputs["Roughness"].default_value = .7
            me.materials.append(m)
            s.sc.collection.objects.link(o)
        if counter:
            box_((-.9 + CX, -s.edge - .62, .0), (.9 + CX, -s.edge, TOP), (.20, .13, .08, 1))
        if chain:
            box_((CHAIN[0] - .006 + CX, CHAIN[1] - .006, 1.02), (CHAIN[0] + .006 + CX, CHAIN[1] + .006, 2.0), (.5, .5, .52, 1))

    def at(s, f):
        s.sc.frame_set(int(round(s.f0 + f)))
        bpy.context.view_layer.update()
        want = {pb.name: s.src.matrix_world @ pb.matrix for pb in s.src.pose.bones}
        for pb in s.arm.pose.bones:
            pb.matrix = want[pb.name]
            bpy.context.view_layer.update()
        if s.rag:
            pb = s.arm.pose.bones[PRE + "RightHand"]
            s.rag.matrix_world = s.arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ Matrix.Translation(RAG0 - Vector((0, 0, RAG_DROP)))
        return want

    def verts(s):
        me = s.ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", co)
        return co.reshape(-1, 3) - A(CX, 0, 0), me


RAG0 = Vector((-.768 + CX, .062, .9830))                                   # the rag mesh's own middle, on its under side, in the rest pose


def check(name, step_=1, clay=False):
    """Loop gap, feet, floor, what is inside the counter, hands inside the clothes, how even the chain runs."""
    from mathutils.bvhtree import BVHTree
    st = Stage(name, clay)
    n = int(st.f1 - st.f0)
    a, z = st.at(0), st.at(n)
    i0 = Stage.idle0 if getattr(Stage, "idle0", None) else None
    if name == "Idle":
        Stage.idle0 = {k: v.copy() for k, v in a.items()}
    gap = lambda p, q: max((p[k].translation - q[k].translation).length for k in p)
    ob = st.ob
    gi = {g.index: g.name for g in ob.vertex_groups}
    dom = np.array([max(((g.weight, gi[g.group]) for g in v.groups), default=(0, ""))[1] for v in ob.data.vertices])
    hand = {s: np.array([(PRE + s + "Hand") in d for d in dom]) for s in ("Left", "Right")}
    arm_ = np.array(["Arm" in d or "Hand" in d for d in dom])
    st.at(0)
    feet0, res = None, dict(low=9., feet=0., box=0, deep=0., front=9., hands={"Left": (0, 0., 0), "Right": (0, 0., 0)})
    ti = np.array([t.vertices[:] for t in ob.data.polygons], np.int64)
    bt = ti[~arm_[ti].any(1)]
    for f in range(0, n + (0 if CLIPS.get(name, (0, 0, True))[2] else 1), step_):
        w = st.at(f)
        V, _ = st.verts()
        res["low"] = min(res["low"], float(V[:, 2].min()))
        ft = np.array([w[PRE + s + b][k][3] for s in ("Left", "Right") for b in ("Foot", "ToeBase") for k in range(3)])
        feet0 = ft if feet0 is None else feet0
        res["feet"] = max(res["feet"], float(np.abs(ft - feet0).max()))
        low = V[:, 2] < TOP - .001
        res["front"] = min(res["front"], float(V[low, 1].min()))
        m = low & (V[:, 1] < -st.edge) & (V[:, 1] > -st.edge - .62)
        if m.any():
            dp = np.minimum(TOP - V[m, 2], -st.edge - V[m, 1])
            if dp.max() > res["deep"]:
                res["deep"], res["at"] = float(dp.max()), (f, tuple(np.round(V[m][dp.argmax()], 3)), dom[m][dp.argmax()])
            res["box"] = max(res["box"], int(m.sum()))
        tree = BVHTree.FromPolygons([tuple(map(float, v)) for v in V], bt.tolist())
        for s in ("Left", "Right"):
            dd = []
            for v in V[hand[s]][::3]:
                p, nr, _, d = tree.find_nearest(Vector(map(float, v)))
                dd.append(d if (Vector(map(float, v)) - p).dot(nr) < 0 and d < .06 else 0.)
            dd = np.array(dd)
            if dd.max() > res["hands"][s][1]:
                res["hands"][s] = (int((dd > .003).sum()) * 3, float(dd.max()), f)
    print("[CHECK] %-6s %3d frames | first to last %.4f m%s | feet move %.4f | lowest %.4f | furthest forward below the counter top %.3f | in the counter %d verts, %.4f m deep %s | hand in clothes L %s R %s" % (
        name, n, gap(a, z), " | first to Idle 0 %.4f" % gap(a, i0) if i0 else "", res["feet"], res["low"], res["front"], res["box"], res["deep"], res.get("at", ""), res["hands"]["Left"], res["hands"]["Right"]), flush=True)
    if name == "Chain":
        zs = {s: [] for s in ("Left", "Right")}
        for f in range(n):
            st.at(f)
            for s in zs:
                zs[s].append(carried(st.arm, s + "Hand", GRIP_AT[s]))
        for s in zs:
            print("[CHECK] chain", s, " ".join("%d:%.3f" % (i, v.z) for i, v in enumerate(zs[s])), "| off the chain while holding up to %.4f m" % max(math.hypot(v.x - CHAIN[0], v.y - CHAIN[1]) for i, v in enumerate(zs[s]) if hand_on_chain(i / n + (.5 if s == "Left" else 0))[2] > .99), flush=True)


def strip(name, frames, out, tile=300, cols=8, view=(.45, -1, .20), h=1.9, tg=(0, -.05, .98), samples=12, clay=False, counter=True, edge=EDGE, lens=70):
    st = Stage(name, clay, rag=name == "Wipe", counter=edge, path=None)
    sc = st.sc
    studio(sc)
    st.props(name == "Chain", counter)
    sc.cycles.samples = samples
    sc.render.resolution_x = sc.render.resolution_y = tile
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens = cam, lens
    d = Vector(view).normalized()
    cam.location = Vector(tg) + Vector((CX, 0, 0)) + d * h * lens / 36
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    im = []
    with heavy():
        for f in frames:
            st.at(f)
            sc.render.filepath = os.path.join(PREV, "_keeper_f.png")
            bpy.ops.render.render(write_still=True)
            im.append(load_png(sc.render.filepath))
    os.remove(sc.render.filepath)
    while len(im) % cols:
        im.append(np.zeros_like(im[0]))
    save_png(np.concatenate([np.concatenate(im[i:i + cols], 1) for i in range(0, len(im), cols)][::-1], 0), os.path.join(PREV, out))
    print("[KEEPER] picture", out, flush=True)


VIEWS = [((.0, -1, .06), (0, 0, .90), 1.95), ((-1, -.12, .06), (0, 0, .90), 1.95), ((.25, 1, .15), (0, 0, .90), 1.95),
         ((.16, -1, .03), (0, -.05, 1.50), .62), ((.85, -.8, .10), (0, -.05, 1.50), .62), ((.30, -1, .18), (0, -.10, 1.00), .72)]


def main():
    opt = {a.split("=")[0]: a.split("=")[1] for a in ARGS if "=" in a}
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    tex = {k: os.path.join(TEX, "T_%s_%s.png" % (NAME, k)) for k in ("BC", "N", "ORM")}
    clay = "clay" in ARGS
    if clay or "mesh" in ARGS or "paint" in ARGS:
        build(keeper(), int(opt.get("tex", 4096)), clay, "paint" in ARGS)
    if clay or "sheet" in ARGS:
        shots(NAME, tex, int(opt.get("tile", 620)), clay, VIEWS, opt.get("out", "keeper_clay.png" if clay else "keeper_sheet.png"))
    who = [k for k in CLIPS if k.lower() in ARGS] or list(CLIPS)
    if "anim" in ARGS:
        for k in who:
            make(k)
    if "check" in ARGS:
        for k in who:
            check(k, 4 if k in ("Idle", "Wipe") else 2, "grey" in ARGS)
    if "strip" in ARGS:
        view = dict(front=(.45, -1, .20), side=(-1, -.10, .06), left=(1, -.10, .06), cust=(0, -1, .12), over=(-.6, .55, .75))[opt.get("view", "front")]
        for k in who:
            n = int(opt.get("n", 8))
            strip(k, np.linspace(0, CLIPS[k][1], n, endpoint=not CLIPS[k][2]).round() if "f" not in opt else [int(v) for v in opt["f"].split(",")], "strip_%s_%s.png" % (k, opt.get("view", "front")), int(opt.get("tile", 300)), int(opt.get("cols", 4)), view,
                  float(opt.get("h", 1.9)), tuple(float(v) for v in opt.get("tg", "0,-.05,.98").split(",")), edge=float(opt.get("edge", EDGE)), clay="grey" in ARGS)


if __name__ == "__main__":
    main()
