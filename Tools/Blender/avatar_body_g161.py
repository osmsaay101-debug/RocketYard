"""
G-161: the shared body: head with a calm face, eyes, neck, upper chest, arms and hands. Everything else is worn over it. Kit: avatar_kit_g161.py.
  blender -b --factory-startup -P Tools/Blender/avatar_body_g161.py -- Body [clay] [paint] [tex=1024] [check]
Also writes SK_Av_FPArms (the owner's own arms, same sheets). T_Av_Body_Marks: R stubble, G scar, B freckles (the material mixes them in by weight).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_kit_g161 import *  # noqa: E402,F403

FOLD = [(.078, 1.372), (.098, 1.335), (.104, 1.296), (.100, 1.274)]                                 # nose to mouth
SCAR = [(-.112, 1.556), (-.121, 1.520), (-.117, 1.478), (-.128, 1.400), (-.123, 1.362)]             # over his right eye


def body_():
    av = Avatar("Body", 4096)
    av.masks = ("M", "Marks")
    mx_ = np.linspace(-MW, MW, 13)
    ML_ = on_front(base.skull, [(float(x), float(MZ(x))) for x in mx_])

    def ear(q):
        p = (q - A(*ES)) @ ER_
        d = ell(p, (0, 0, .004), (.0165, .0470, .0640))
        d = smin(d, ell(p, (.001, -.014, -.046), (.0150, .0230, .0220)), .014)                      # lobe
        d = smax(smin(d, torus(p, (.007, .002, .004), .0445, .0095, rotm(0, 90, 0), (1.32, .98)), .010), -ell(p, (.022, -.004, .002), (.0190, .0265, .0400)), .010)
        d = smin(d, ell(p, (.004, .010, .010), (.0085, .0075, .0270)), .010)                        # inner fold
        return smin(d, ell(p, (.007, -.028, -.004), (.0100, .0085, .0130)), .008)

    def lids(q):
        p = q - A(*E)
        t = p[:, 0]
        o = np.maximum(p[:, 2] - .0315 + 4.5 * t * t, -.0405 + 3.4 * t * t - p[:, 2])               # calm: half a finger more open than Zargana, no slant
        return np.maximum(np.maximum(sphere(q, E, ER + .0072), -sphere(q, E, ER - .002)), -np.maximum(o, p[:, 1] + .002 + 24 * (p[:, 2] - .008) ** 2))

    def nose(P):
        d = smin(ell(P, NC, NR), chain(P, [(0, -.166, 1.512), (0, -.184, 1.472), (0, -.200, 1.435)], (.012, .017, .026), .02), .016)
        d = smin(d, ell(mx(P), (.036, -.196, 1.374), (.024, .028, .021)), .012)                     # wings
        return smax(d, -ell(mx(P), (.0235, -.212, 1.3425), (.0112, .0150, .0085)), .007)

    def head(P):
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        d = smax(base.skull(P), -ell(q, (E[0], E[1] - .048, E[2] + .002), (.069, .040, .050)), .020)
        d = smin(d, lids(q), .009)
        d = smin(d, chain(q, [(.062, -.180, 1.394), (.086, -.183, 1.381), (.118, -.176, 1.380), (.150, -.150, 1.398)], (.002, .0055, .0055, .002), .02), .022)      # light bags
        d = smin(d, ell(q, (.120, -.112, 1.345), (.070, .040, .044)), .060)                         # cheek
        d = smin(d, nose(P), .014)
        d = smin(d, ear(q), .014)
        lo, up = ML_.copy(), ML_.copy()
        t = np.sqrt(np.clip(1 - (mx_ / (MW * 1.05)) ** 2, 0, 1))
        lo[:, 2] -= .0112
        lo[:, 1] += .0036
        up[:, 2] += .0082
        up[:, 1] += .0042
        d = smin(d, chain(P, lo, .0066 * (.25 + .75 * t), .004), .017)
        d = smin(d, chain(P, up, .0046 * (.25 + .75 * t), .004), .015)
        z = P[:, 2] - MZ(P[:, 0])
        x = np.abs(P[:, 0])
        d = d + (.0062 * bell(z, 0, .0026) * step(MW, MW * .85, x) + .0036 * bell(np.hypot(x - MW, z), 0, .009)) * fr
        d = d + .0036 * bell(P[:, 2] - 1.257 + 1.6 * x * x, 0, .0065) * step(.060, .035, x) * fr    # under the lip
        f, _ = polyline(q[:, [0, 2]], FOLD)
        d = d + .0024 * bell(f, 0, .0065) * fr
        w = P[:, 2] - q[:, 0] ** 2
        return d + .0014 * (bell(w, 1.556, .0042) + bell(w, 1.578, .0040)) * step(.12, .07, q[:, 0]) * fr

    def scar(P):
        U = np.stack([P[:, 0] + .0016 * np.sin(P[:, 2] * 260), P[:, 2]], 1)
        d, al = polyline(U, SCAR)
        return d * step(.0, -.02, P[:, 1]) + 9 * (P[:, 1] > -.01), al

    def head_det(P):
        q = mx(P)
        h = .00045 * vnoise(P, 240, 1)
        a = np.degrees(np.arctan2(P[:, 2] - 1.437, q[:, 0] - .150))
        r = np.hypot(P[:, 2] - 1.437, q[:, 0] - .150)
        h = h - .0008 * (.5 + .5 * np.cos(a * math.pi / 14)) ** 6 * step(.010, .02, r) * step(.045, .028, r) * (np.abs(a) < 45) * (P[:, 1] < 0)
        n = step(.066, .056, norm((P - A(*NC)) / A(1, 1, .88)))
        lp = bell(P[:, 2], MZ(P[:, 0]) - .001, .017) * step(MW, MW * .8, X(P)) * (P[:, 1] < -.1)
        return h - .0007 * n * step(.70, .88, vnoise(P, 330, 14)) - .0005 * lp * step(.55, .9, ridged(P, (190, 60, 30), 9))

    def head_paint(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        ns = step(.074, .056, norm((P - A(*NC)) / A(1, 1, .88)))
        er = step(.012, -.004, ear(q))
        bl = ns * .30 + bell(np.hypot(q[:, 0] - .135, z - 1.352), 0, .040) * fr * .26 + er * .28
        col = T.skin(c, SK, 7, bl, hexc("#C0523A"))
        v = step(.86, .95, ridged(P + .01 * (vnoise(P, 50, 5)[:, None] - .5), (80, 80, 80), 18)) * ns
        col = mix(col, hexc("#A8463A"), v * .16)
        e = np.hypot((q[:, 0] - E[0]) / 1.3, z - E[2])
        col = mix(col, hexc("#9A604E"), step(.074, .036, e) * fr * .34)
        f, _ = polyline(q[:, [0, 2]], FOLD)
        dark = SK * A(.52, .34, .28)
        col = mix(col, dark, bell(f, 0, .0050) * fr * .26)
        x, m = np.abs(P[:, 0]), z - MZ(P[:, 0])
        lip = np.maximum(bell(m, -.0110, .0085), bell(m, .0078, .0055)) * step(MW, MW * .7, x) * fr
        col = mix(col, SK * A(.86, .58, .51), lip * .70)
        col = mix(col, SK * A(.36, .19, .16), bell(m, 0, .0024) * step(MW * 1.03, MW * .9, x) * fr * .85)
        p = (q - A(*ES)) @ ER_
        col = mix(col, SK * A(.58, .36, .30), step(.004, -.004, ell(p, (.022, -.004, .002), (.020, .0275, .041))) * .50)
        # marks: mixed in by the material, each player as much as he likes
        jaw = np.maximum(step(1.385, 1.325, z + .16 * step(.10, .20, q[:, 0])), step(1.352, 1.340, z) * step(.09, .05, x)) * step(.11, .0, P[:, 1]) * step(1.17, 1.20, z)
        jaw = jaw * (1 - .75 * lip) * (1 - .6 * ns)
        stub = jaw * (.35 + .65 * step(.30, .72, vnoise(P, 430, 3)))
        sd, al = scar(P)
        sc = step(.0046, .0014, sd - .0011 * np.sin(al * 900)) * step(0, .006, al) * step(.200, .190, al)
        fk = step(.72, .84, vnoise(P, 170, 41)) * np.maximum(bell(np.hypot((q[:, 0] - .118) / 1.5, z - 1.372), 0, .036), .9 * ns) * fr
        return dict(col=T.grime(col, c, np.full(len(P), .02, F), SK * .6, 31), rough=np.clip(.50 - .12 * ns - .08 * lip, .2, 1), Marks=np.stack([stub, sc, fk], 1))

    def eyes(c):
        r = T.paint_eye(hexc("#C9C4BC"), E, ER, (-.03, -1, .03), veins=.22, pupil=11)(c)            # a light grey iris: TintC colours it
        d = (mx(c.P) - A(*E)) / F(ER)
        L = A(-.03, -1, .03) / math.sqrt(1.0018)
        a = np.degrees(np.arccos(np.clip(d / norm(d)[:, None] @ L, -1, 1)))
        glint = step(.90, .99, r["col"].min(1)) * (a < 24)
        return dict(r, M=np.stack([0 * a, 0 * a, step(25.2, 23.8, a) * (1 - glint)], 1))

    def worn(P):
        """The weights the clothes take. Chest and arms are two skins: only with the very same weights do they stay one shoulder when the arm comes down."""
        return av._weights(Part("near", None, None, None), P, None)

    def chest(P):                                                                                   # neck, chest and shoulders; the arms' skin overlaps it by 4 mm on the very same surface
        return smin(base.skin(P), np.where(X(P) > .06, base.arm(P), 9).astype(F), .030)
    b_arm = lambda P: smin(base.arm(P), base.skin(P), .030)

    av.add(Part("head", head, ((-.33, -.33, 1.15), (.33, .30, 1.76)), head_paint, 6200, head_det, "Head", .0040, uv=1.35, shade=.85))
    av.add(Part("eyes", lambda P: sphere(mx(P), E, ER), ((-.17, -.21, 1.37), (.17, -.07, 1.51)), eyes, 700, None, "Head", .0044, uv=1.9, shade=.35, brush=.2, cast=False))
    av.add(Part("chest", lambda P: np.maximum(np.maximum(chest(P), X(P) - .231), np.maximum(mix(F(.945), F(.90), step(.17, .20, X(P))) - P[:, 2], P[:, 2] - 1.315)), ((-.24, -.16, .89), (.24, .27, 1.33)),
                lambda c: dict(col=T.skin(c, SK, 3), rough=.52), 1700, None, None, .0050, smooth=8, shade=.45, hide=False, carry=False,
                bone_mix=lambda P, W, ix: mix(W, worn(P), step(.09, .17, X(P))[:, None])))
    real_arms(av, NS(arms=base.tubes), SK, None, lambda c: dict(col=np.zeros((len(c.P), 3), F), rough=F(.8), metal=F(0)), lambda c, r: r, lambda P: 0 * P[:, 0], lambda P: 0 * P[:, 0], lambda P: 0 * P[:, 0],
              xc=-1., x0=-2., shape=b_arm, dx=(.133, .078), hairy=.10, tris=5200, vox=.0024)
    for p in av.parts:
        if p.name in ("armL", "armR"):
            p.bone_mix = lambda P, W, ix, own=p.bone_mix: mix(own(P, W, ix), worn(P), step(.56, .50, X(P))[:, None])
    return av


if __name__ == "__main__":
    a = T.ARGS
    opt = {k.split("=")[0]: k.split("=")[1] for k in a if "=" in k}
    av = body_()
    if "check" in a:
        check_warps()
    if "Body" in a:
        av.arms_only = "arms" in a
        av.build(clay="clay" in a, reuse="paint" in a, tex=int(opt["tex"]) if "tex" in opt else None)
        if "clay" not in a and "arms" not in a:
            av.export_arms("Av_FPArms")
